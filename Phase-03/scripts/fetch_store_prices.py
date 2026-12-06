"""Fetch current prices from several PC game stores (CheapShark API) for a list of Steam games.

Usage: python -I scripts/fetch_store_prices.py <appids.txt> database/stores [cache.json]

<appids.txt> has one Steam app id per line (the games to look up). The script writes:
  store.csv        store_id, name                      (CheapShark store ids; Steam is 1)
  store_price.csv  steam_appid, store_id, list_price, sale_price, store_url, observed_at

CheapShark (https://www.cheapshark.com) tracks US-dollar prices on Steam, GOG, Fanatical,
Green Man Gaming, Humble and other stores. It rate-limits clients, so the script waits between
requests, saves every answer in the cache file (default: cache.json next to the output), and
stops when told to wait a long time; run it again later to continue where it stopped.
"""
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

API = "https://www.cheapshark.com/api/1.0/"
HEADERS = {"User-Agent": "GamesTracker-CSE412-student-project"}
PAUSE = 3  # seconds between requests


class RateLimited(Exception):
    pass


def get(path, params):
    url = API + path + "?" + urllib.parse.urlencode(params)
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30) as r:
                data = json.load(r)
            time.sleep(PAUSE)
            return data
        except urllib.error.HTTPError as e:
            if e.code == 404:  # CheapShark does not list this game
                time.sleep(PAUSE)
                return []
            if e.code != 429 and e.code < 500:
                raise
            if e.code == 429 and not e.headers.get("Retry-After"):
                raise RateLimited("CheapShark is rate-limiting this address")
            wait = int(e.headers.get("Retry-After") or 0) or 30 * (attempt + 1)
        except (urllib.error.URLError, TimeoutError):
            wait = 30 * (attempt + 1)
        if wait > 300:
            raise RateLimited(f"CheapShark asks to wait {wait // 60} minutes")
        print(f"  waiting {wait}s", flush=True)
        time.sleep(wait)
    raise RuntimeError(f"giving up on {url}")


def main(appid_file, out_dir, cache_file=None):
    appids = [line.strip() for line in open(appid_file, encoding="utf-8") if line.strip().isdigit()]
    os.makedirs(out_dir, exist_ok=True)
    cache_file = cache_file or os.path.join(out_dir, "cache.json")
    cache = json.load(open(cache_file, encoding="utf-8")) if os.path.exists(cache_file) else {}
    lookups, deals = cache.setdefault("lookups", {}), cache.setdefault("deals", {})

    def save():
        with open(cache_file + ".tmp", "w", encoding="utf-8") as f:
            json.dump(cache, f)
        os.replace(cache_file + ".tmp", cache_file)

    try:
        if "stores" not in cache:
            cache["stores"] = {s["storeID"]: s["storeName"] for s in get("stores", {})}
            save()
        # 1. CheapShark's own game id for each Steam app id (None when it does not list the game)
        for i, appid in enumerate(appids, 1):
            if appid not in lookups:
                match = [g for g in get("games", {"steamAppID": appid}) if g.get("steamAppID") == appid]
                lookups[appid] = match[0]["gameID"] if match else None
                save()
            if i % 50 == 0:
                print(f"looked up {i}/{len(appids)} games", flush=True)
        # 2. every store's current price, 25 games per request
        todo = [lookups[a] for a in appids if lookups[a] and lookups[a] not in deals]
        for start in range(0, len(todo), 25):
            batch = get("games", {"ids": ",".join(todo[start:start + 25])})
            fetched = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
            for game_id, info in batch.items():
                deals[game_id] = {"fetched": fetched, "deals": info.get("deals", [])}
            save()
    except RateLimited as e:
        save()
        sys.exit(f"{e}. Progress is saved; run the script again later.")

    stores, rows, used = cache["stores"], [], {"1"}
    for appid in appids:
        found = deals.get(lookups.get(appid) or "")
        for deal in found["deals"] if found else []:
            list_price, sale_price = float(deal["retailPrice"]), float(deal["price"])
            if deal["storeID"] not in stores or sale_price > list_price:
                continue
            used.add(deal["storeID"])
            rows.append((appid, deal["storeID"], f"{list_price:.2f}", f"{sale_price:.2f}",
                         "https://www.cheapshark.com/redirect?dealID=" + deal["dealID"], found["fetched"]))

    with open(os.path.join(out_dir, "store.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["store_id", "name"])
        w.writerows(sorted(((int(s), stores[s]) for s in used)))
    with open(os.path.join(out_dir, "store_price.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["steam_appid", "store_id", "list_price", "sale_price", "store_url", "observed_at"])
        w.writerows(sorted(rows, key=lambda r: (int(r[0]), int(r[1]))))
    print(f"{len(rows)} prices for {len({r[0] for r in rows})} games from {len(used)} stores")


if __name__ == "__main__":
    main(*sys.argv[1:4])
