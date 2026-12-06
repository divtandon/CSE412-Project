"""Summarize the Steam reviews in Steam Dataset 2025 for the games in our catalog.

Usage (from the Phase-03 folder):
  python -I scripts/steam_reviews.py <steam_dataset_2025_csv_package.zip or reviews.csv> database/steam_reviews

Reads the catalog's app ids from Phase 02 (../Phase-02/data/csv_team/game.csv) and the expansion
(database/expansion/new_game.csv) and writes:
  review_summary.csv  steam_appid, sampled, positive        (every review the dataset has, up to 100 a game)
  review_quote.csv    review_id, steam_appid, voted_up, review_text, playtime_hours, votes_up, posted_on
                      (up to three helpful English reviews a game with at least 10 sampled: two positive, one negative)

Review texts are Steam users' words. Steam's formatting tags are removed, long reviews are shortened,
and reviews with slurs or explicit words are skipped so the quotes suit a class demo.
"""
import csv
import io
import os
import re
import sys
import zipfile
from datetime import datetime, timezone

MAX_CHARS = 600
MIN_CHARS = 80
MIN_SAMPLED = 10   # quotes only for games whose sample is big enough to show a score
BLOCKED = re.compile(r"nigg|fag|retard|cunt|porn|hentai|whore|slut|puss(y|ies)|fuck|f\*ck|shit|sh\*t|bitch|"
                     r"\b(rap(e|ed|es|ist)|cock\w*|dick\w*|nazi\w*|sex\w*|nude\w*|naked|ass|asshole\w*|damn\w*|"
                     r"hell|crap\w*|piss\w*|wtf|stfu|kys|kill yourself)\b", re.I)
TAGS = re.compile(r"\[/?[a-z0-9*]+(=[^\]]*)?\]", re.I)  # Steam's BBCode: [b], [h1], [url=...], [spoiler]


def catalog_ids():
    ids = set()
    for path in ("../Phase-02/data/csv_team/game.csv", "database/expansion/new_game.csv"):
        with open(path, encoding="utf-8", newline="") as f:
            ids.update(row[0] for row in csv.reader(f) if row and row[0].isdigit())
    return ids


def open_reviews(source):
    if source.endswith(".zip"):
        z = zipfile.ZipFile(source)
        name = next(n for n in z.namelist() if n.endswith("/reviews.csv") or n == "reviews.csv")
        return io.TextIOWrapper(z.open(name), encoding="utf-8", newline="")
    return open(source, encoding="utf-8", newline="")


def clean(text):
    text = TAGS.sub("", text or "").replace("\r", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS].rsplit(" ", 1)[0].rstrip(",.;:-") + "…"
    return text


def main(source, out_dir):
    csv.field_size_limit(10**9)
    ours = catalog_ids()
    summary, candidates = {}, {}
    with open_reviews(source) as f:
        for row in csv.DictReader(f):
            appid = row["appid"]
            if appid not in ours:
                continue
            up = row["voted_up"] == "True"
            s = summary.setdefault(appid, [0, 0])
            s[0] += 1
            s[1] += up
            if row["language"] != "english" or row["received_for_free"] == "True":
                continue
            text = clean(row["review_text"])
            if len(text) < MIN_CHARS or BLOCKED.search(text):
                continue
            # most "helpful" votes first, then Steam's own helpfulness score; longer texts break ties
            score = (int(row["votes_up"] or 0), float(row["weighted_vote_score"] or 0), min(len(text), 300))
            candidates.setdefault(appid, []).append((score, up, text, row))

    quotes = []
    for appid, found in candidates.items():
        if summary[appid][0] < MIN_SAMPLED:
            continue
        found.sort(key=lambda c: c[0], reverse=True)
        pos = [c for c in found if c[1]][:2]
        neg = [c for c in found if not c[1]][:1]
        picked = pos + neg
        picked += [c for c in found if c not in picked][:3 - len(picked)]
        for score, up, text, row in picked:
            minutes = float(row["author_playtime_at_review"] or row["author_playtime_forever"] or 0)
            posted = datetime.fromtimestamp(int(row["timestamp_created"]), timezone.utc).date().isoformat()
            quotes.append((row["recommendationid"], appid, up, text, round(minutes / 60, 1),
                           int(row["votes_up"] or 0), posted))

    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "review_summary.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["steam_appid", "sampled", "positive"])
        w.writerows(sorted(((int(a), n, p) for a, (n, p) in summary.items())))
    with open(os.path.join(out_dir, "review_quote.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["review_id", "steam_appid", "voted_up", "review_text", "playtime_hours", "votes_up", "posted_on"])
        w.writerows(sorted(quotes, key=lambda q: (int(q[1]), not q[2], -q[5])))
    print(f"{len(summary)} games with a review summary, {len(quotes)} quotes for "
          f"{len({q[1] for q in quotes})} games")


if __name__ == "__main__":
    main(*sys.argv[1:3])
