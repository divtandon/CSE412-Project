"""Turn the Steam Dataset 2025 games JSON into CSVs that match our tables.

Usage: python -I scripts/make_csv.py data/raw/games.json.gz data/csv [--stamp]
--stamp adds an imported_at column (for schemas where it has no default).
"""
import csv, gzip, json, os, sys
from datetime import datetime, timezone

src, out = sys.argv[1], sys.argv[2]
stamp = "--stamp" in sys.argv
now = datetime.now(timezone.utc).isoformat(timespec="seconds")
os.makedirs(out, exist_ok=True)
records = json.load(gzip.open(src, "rt", encoding="utf-8"))["games"]


def parse_date(s):
    # only full dates count; "2025", "To be announced", "Q3 2025" stay NULL
    for fmt in ("%b %d, %Y", "%d %b, %Y", "%B %d, %Y", "%d %B, %Y"):
        try:
            return datetime.strptime(s.strip(), fmt).date().isoformat()
        except ValueError:
            pass
    return ""


def writer(name, header):
    f = open(os.path.join(out, name), "w", newline="", encoding="utf-8")
    w = csv.writer(f)
    w.writerow(header)
    return w


extra = ["imported_at"] if stamp else []
games = writer("game.csv", ["steam_appid", "title", "release_date", "is_free_to_play", "critic_score"] + extra)
prices = writer("price_snapshot.csv", ["steam_appid", "currency", "list_price", "sale_price", "source", "observed_at"] + extra)
companies, genres = {}, {}
credits, game_genres = set(), set()

for r in records:
    d = r["app_details"].get("data")
    if not d or d.get("type") != "game":
        continue
    appid = d["steam_appid"]
    title = (d.get("name") or r["name_from_applist"]).strip()
    mc = (d.get("metacritic") or {}).get("score", "")
    games.writerow([appid, title, parse_date(d["release_date"].get("date", "")),
                    "t" if d.get("is_free") else "f", mc] + ([now] if stamp else []))

    po = d.get("price_overview")
    if po:  # no price row when Steam has no price data
        prices.writerow([appid, po["currency"], f"{po['initial'] / 100:.2f}", f"{po['final'] / 100:.2f}",
                         "Steam appdetails API (Steam Dataset 2025)", r["app_details"]["fetched_at"]]
                        + ([now] if stamp else []))

    for role in ("developer", "publisher"):
        for name in d.get(role + "s", []):
            name = name.strip()
            if name:
                cid = companies.setdefault(name, len(companies) + 1)
                credits.add((appid, cid, role))

    for g in d.get("genres", []):
        genres[int(g["id"])] = g["description"]
        game_genres.add((appid, int(g["id"])))

w = writer("company.csv", ["company_id", "name"])
w.writerows((cid, n) for n, cid in companies.items())
w = writer("genre.csv", ["genre_id", "name"])
w.writerows(sorted(genres.items()))
w = writer("game_company.csv", ["steam_appid", "company_id", "company_role"])
w.writerows(sorted(credits))
w = writer("game_genre.csv", ["steam_appid", "genre_id"])
w.writerows(sorted(game_genres))
print("companies", len(companies), "genres", len(genres), "credits", len(credits), "game_genres", len(game_genres))
