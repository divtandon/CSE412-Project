# CSE 412 Phase 02: Games Tracker (Group 40), Summary and Handoff

Everything we did for Project Phase 02 in one file: what exists, where it is, how to rebuild the database, what is still open, and the full scripts. Read sections 1 and 10 first if you are short on time.

## 1. Status at a glance

| Item | State |
|---|---|
| Report (Word) | Built, about 19 pages. Three blanks left: YouTube link, video segments, and Dikshant's section |
| Slides (6) | Built as .pptx and as an online deck. Slide 5 is a placeholder for Dikshant's part |
| Database `gamestracker_team` | Built and populated. All 10 tables have data |
| SQL scripts (DDL + DML) | Done, tested, and pasted in the report |
| Screenshots | All taken and placed in the report |
| Video (10 minutes max, everyone speaks) | **Not recorded yet** |
| Final single PDF + YouTube link | **Not done yet** |

## 2. What the assignment asked for

Phase 02 (35 points):

1. **ER-to-relational schema (5 points):** create all tables from the Phase 1 ER diagram with PostgreSQL data types, primary and foreign keys, and constraints. Screenshots of the DDL and of the schema.
2. **Data population (10 points):** meaningful data (synthetic data, CSV with COPY, or an open dataset). Screenshots of populated tables using SELECT, and examples of INSERT or COPY.
3. **SQL queries and CRUD (20 points):** two SELECT queries that retrieve data in different ways, one INSERT, one UPDATE, one DELETE, each with a screenshot and a short explanation.
4. **Deliverables:** one PDF report with screenshots, short explanations, and all SQL scripts, plus a narrated screen-capture video of 10 minutes or less (every member contributes) with its YouTube link inside the PDF.

## 3. Who did what

| Member | Part | Report section | Slide |
|---|---|---|---|
| Shivansh Goyal | Schema (DDL, relational schema write-up, schema proofs) | 1 | 2 |
| Divyanshu Tandon | Data population (CSV conversion, COPY, synthetic data, row-count proofs) | 2 | 3 |
| Shivraj Jadeja | SQL queries and CRUD (2 SELECT, INSERT, UPDATE, DELETE) | 3 | 4 |
| Dikshant Sharma | **To be filled in** | **To be filled in** | 5 (placeholder) |

Slide 1 introduces the project and slide 6 lists the references.

Proposed video order (not decided yet, change it freely): intro, Shivansh (schema), Divyanshu (data), Shivraj (queries), Dikshant, closing. About 10 minutes in total.

## 4. Files and where they are

Everything is in the `Phase-02` folder:

```text
Phase-02/
  CSE412_Phase-2_Group-40_report.docx        the full report (Word)
  Games_Tracker_Phase02_Presentation.pptx   the 6 slides
  Data_Population.docx                      Section 2 on its own (older, standalone copy)
  team_sql/                                 USE THESE SCRIPTS
    01_schema.sql                           DDL for all 10 tables (Shivansh's schema)
    02_load_steam.sql                       \copy of the six Steam tables
    03_synthetic.sql                        INSERTs for users, watchlists, reviews, announcements
    04_check.sql                            row counts and sample rows
  scripts/make_csv.py                       Steam JSON -> CSV files
  data/raw/games.json.gz                    the Steam sample (downloaded, 14 MB)
  data/csv_team/                            CSV files used by 02_load_steam.sql
  screenshots/                              every screenshot used in the report and slides
  sql/ and data/csv/                        EARLIER version with a different schema. Ignore them
```

The online slide deck is at https://claude.ai/artifact/7qcqpp4Ym6ZCiQ2MmxTz7f. It is private to its owner, so send the `.pptx` file instead, or share the deck from its Share menu.

## 5. The database

- **PostgreSQL 18**, database name **`gamestracker_team`**, schema `public`, queried with pgAdmin 4 and psql.
- **Ten tables** (Shivansh's schema, from the Phase 1 ER design): `Game`, `Company`, `Genre`, `"User"`, `GameCompany`, `GameGenre`, `WatchlistEntry`, `Review`, `PriceSnapshot`, `GameUpdate`. `User` needs double quotes because `user` is a reserved word.
- **One rule for the whole team:** the report, the slides, and the video all use this one database, built from `team_sql/`. Do not mix in scripts from other versions (see section 9).

Row counts after loading:

| Table | Rows | Source | Method |
|---|---:|---|---|
| Game | 5,000 | Steam Dataset 2025 | COPY |
| Company | 5,542 | Steam developers and publishers | COPY |
| Genre | 27 | Steam | COPY |
| GameCompany | 10,058 | Steam | COPY |
| GameGenre | 13,783 | Steam | COPY |
| PriceSnapshot | 2,999 | Steam prices | COPY |
| User | 10 | Synthetic (2 admins, 8 users) | INSERT |
| WatchlistEntry | 48 | Synthetic | INSERT ... SELECT |
| Review | 96 | Synthetic | INSERT ... SELECT |
| GameUpdate | 20 | Synthetic, titled "[Demo]" | INSERT ... SELECT |

Data handling rules we followed from the Phase 1 report:

- Release dates that are not a full date ("2025", "To be announced") are NULL: 1,168 of the 5,000 games.
- A game with no price in the Steam data gets no PriceSnapshot row. Prices were converted from cents to dollars.
- Developers and publishers are merged into one `Company` table by exact name, with one `GameCompany` row per role.
- `Game` and `PriceSnapshot` rows carry an `imported_at` time that the script adds, because those columns are `NOT NULL` with no default.
- The synthetic announcements start with "[Demo]" so nobody mistakes them for real Steam news.

## 6. Rebuild the database from scratch

Prerequisites: PostgreSQL 18 with `psql`, Python 3, and the Steam sample file. Work from the `Phase-02` folder, because the `\copy` paths are relative. Enter your own postgres password when psql asks.

**Step 1: get the data** (skip if `data/raw/games.json.gz` exists, about 14 MB):

```powershell
curl.exe -L -o data/raw/games.json.gz "https://github.com/VintageDon/steam-dataset-2025/raw/main/data/01_raw/steam_2025_5k-dataset-games_20250831.json.gz"
```

**Step 2: convert it to CSV** (the `--stamp` flag adds the `imported_at` column):

```powershell
python -I scripts/make_csv.py data/raw/games.json.gz data/csv_team --stamp
```

**Step 3: create the database and run the four scripts:**

```powershell
$psql = "C:\Program Files\PostgreSQL\18\bin\psql.exe"
$env:PGCLIENTENCODING = "UTF8"
& $psql -U postgres -c "CREATE DATABASE gamestracker_team"
& $psql -U postgres -d gamestracker_team -v ON_ERROR_STOP=1 -f team_sql/01_schema.sql
& $psql -U postgres -d gamestracker_team -v ON_ERROR_STOP=1 -f team_sql/02_load_steam.sql
& $psql -U postgres -d gamestracker_team -v ON_ERROR_STOP=1 -f team_sql/03_synthetic.sql
& $psql -U postgres -d gamestracker_team -f team_sql/04_check.sql
```

Expected: the row counts above (`04_check.sql` prints them).

**Things that go wrong:**

- `password authentication failed` on localhost: add `-h 127.0.0.1` to the psql command (the default can try IPv6 first).
- `character with byte sequence ... in encoding WIN1252`: set `PGCLIENTENCODING=UTF8` first, as in step 3, and rebuild.
- `03_synthetic.sql` runs **once**. A second run fails on the duplicate emails and would change the random picks anyway.
- To start over, drop the tables, then repeat from the schema step:

```sql
DROP TABLE IF EXISTS GameUpdate, PriceSnapshot, Review, WatchlistEntry,
    GameGenre, GameCompany, "User", Genre, Company, Game CASCADE;
```

## 7. The Section 3 queries

Run them in this order. INSERT, UPDATE, and DELETE all work on the same demonstration user (`phase2.demo@example.com`), and the INSERT returns `user_id` 11 on a fresh database.

```sql
-- 3.1 SELECT: ten most recently released games (filter, sort, limit)
SELECT steam_appid, title, release_date
FROM Game
WHERE release_date IS NOT NULL
  AND release_date <= CURRENT_DATE
ORDER BY release_date DESC
LIMIT 10;

-- 3.2 SELECT: games saved in watchlists (three-table JOIN)
SELECT u.name AS username,
       g.title AS game_title,
       w.target_price,
       w.target_currency
FROM WatchlistEntry w
JOIN "User" u ON w.user_id = u.user_id
JOIN Game g ON w.steam_appid = g.steam_appid
ORDER BY u.name, g.title
LIMIT 10;

-- 3.3 INSERT: register a new user
INSERT INTO "User"
(name, email, password_hash, account_role, created_at)
VALUES
('Demo Student', 'phase2.demo@example.com',
 md5('demo-password'), 'user', NOW())
RETURNING user_id, name, email, account_role;

-- 3.4 UPDATE: rename that user
UPDATE "User"
SET name = 'Demo Student Updated'
WHERE email = 'phase2.demo@example.com'
RETURNING user_id, name, email;

-- 3.5 DELETE: remove that user
DELETE FROM "User"
WHERE email = 'phase2.demo@example.com'
RETURNING user_id, name, email;
```

If you run 3.3 to 3.5 more than once, the next INSERT returns 12, 13, and so on, because PostgreSQL does not reuse ids. To get 11 again: `SELECT setval(pg_get_serial_sequence('"User"', 'user_id'), 10, true);`

## 8. Screenshots

All are in `screenshots/`. Which one goes where:

| Report proof | File | Taken by |
|---|---|---|
| Proof 1 (ten tables) | `team_tree_tables.png` | Divyanshu, `gamestracker_team` |
| Proofs 2 to 6 (DDL, Game and GameCompany properties, column check) | only inside the Word report | Shivansh, database `shivansh` |
| Proof 7 (COPY example) | `team_copy_genre_demo.png` | Divyanshu |
| Proof 8 (row counts) | `team_select_row_counts.png` | Divyanshu |
| Proof 9 (Game rows) | `team_select_game.png` | Divyanshu |
| Proof 10 (GameUpdate rows) | `team_select_gameupdate.png` | Divyanshu |
| Proof 11 (SELECT 1) | `team_q1_select_recent_games.png` | Shivraj |
| Proof 12 (SELECT 2) | `team_select2_watchlist.png` | Divyanshu (retaken, see section 9) |
| Proofs 13 to 15 (INSERT, UPDATE, DELETE) | `team_q3_insert.png`, `team_q4_update.png`, `team_q5_delete.png` | Shivraj |

I checked that Shivraj's SELECT 1, INSERT, UPDATE, and DELETE results match what `gamestracker_team` returns (same ten games, same `user_id` 11).

## 9. Problems we found and how they were settled

1. **Two databases, two sets of synthetic data.** Shivraj built his own local database with his own import and synthetic scripts (users named "Demo User One" and so on). His SELECT 2 screenshot showed "Demo User" names, which are not in the data our report describes. We settled on one database, `gamestracker_team`, built from `team_sql/`, and SELECT 2 was retaken on it (users such as Ava Chen and Dikshant Sharma). Shivraj's own scripts are not used anywhere in the report, so please do not paste them in.
2. **Schema.** Shivansh's DDL is the schema of record, and `team_sql/01_schema.sql` is that DDL. The four tables whose DDL was not shown at first (`WatchlistEntry`, `Review`, `PriceSnapshot`, `GameUpdate`) now appear in the report as text.
3. **Proof 1 showed 18 tables** because the A2 TPC-H tables lived in the same database. It was replaced with a screenshot of `gamestracker_team`, which has exactly ten.
4. **Different import counts.** Shivraj's local import gave different numbers for some tables (for example 32 genres in one try). The report uses the numbers in section 5, from the script in `scripts/make_csv.py`.

## 10. Still to do before submission

- [ ] **Dikshant:** tell the team what your part is. The report (Section 4 table) and slide 5 are waiting on it.
- [ ] **Video segments:** agree who speaks when, then fill the table in Section 4 of the report.
- [ ] **Record the video** (10 minutes or less, every member speaks): show the schema in pgAdmin and with `\d`, run the five queries live, show the `\copy` commands and the INSERT script, and explain the data types and constraints.
- [ ] **Upload to YouTube** and put the link at the top of the report.
- [ ] **Shivansh:** confirm the DDL in the report (section 1.4) matches the tables in your `shivansh` database. If any column or constraint differs, send the correction.
- [ ] **Everyone:** proofread your own section once.
- [ ] **Export the report as one PDF** (the assignment asks for a single PDF) and submit it.

## 11. Known limits (deviations from the Phase 1 design)

These are accurate to the current database. Mention them if asked.

- Email uniqueness is **case-sensitive** (`email VARCHAR UNIQUE`). Phase 1 says it should be unique regardless of case. A fix would be a unique index on `lower(email)`.
- Currency is `CHAR(3)` (length 3) with no check that it is letters. Phase 1 said three-letter codes.
- `password_hash` values are demo-only `md5` hashes. A real application must use a salted hash.
- Each game has at most one `PriceSnapshot` in our data, so there is no real price history yet.
- The synthetic data is random. It is clearly labeled, but it is not real user behavior.
- Companies are merged by exact name only, so two different companies with the same name would be merged.

## 12. Slide outline

1. Introduction: the Games Tracker project and what Phase 02 covers.
2. Schema (Shivansh): ten tables, data types, keys, constraints, with the pgAdmin tree.
3. Data population (Divyanshu): Steam dataset, COPY and INSERT, with the row-count and COPY screenshots.
4. Queries and CRUD (Shivraj): the five queries with their result screenshots.
5. Dikshant's part (placeholder).
6. References: Steam Dataset 2025 and SteamFullMarket, the Kaggle dataset page, PostgreSQL documentation, the Phase 1 report, the course materials.

## 13. Appendix: the scripts

These are the exact files from `team_sql/` and `scripts/`.

### `team_sql/01_schema.sql`

```sql
CREATE TABLE Game (
    steam_appid INTEGER PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    release_date DATE,
    is_free_to_play BOOLEAN NOT NULL,
    critic_score INTEGER,
    imported_at TIMESTAMP NOT NULL,
    CHECK (
        critic_score IS NULL
        OR (critic_score >= 0 AND critic_score <= 100)
    )
);

CREATE TABLE Company (
    company_id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL
);

CREATE TABLE Genre (
    genre_id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE "User" (
    user_id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    account_role VARCHAR(10) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    CHECK (account_role IN ('user', 'admin'))
);

CREATE TABLE GameCompany (
    steam_appid INTEGER NOT NULL,
    company_id INTEGER NOT NULL,
    company_role VARCHAR(20) NOT NULL,

    PRIMARY KEY (steam_appid, company_id, company_role),

    FOREIGN KEY (steam_appid)
        REFERENCES Game(steam_appid),

    FOREIGN KEY (company_id)
        REFERENCES Company(company_id),

    CHECK (company_role IN ('developer', 'publisher'))
);

CREATE TABLE GameGenre (
    steam_appid INTEGER NOT NULL,
    genre_id INTEGER NOT NULL,

    PRIMARY KEY (steam_appid, genre_id),

    FOREIGN KEY (steam_appid)
        REFERENCES Game(steam_appid),

    FOREIGN KEY (genre_id)
        REFERENCES Genre(genre_id)
);

CREATE TABLE WatchlistEntry (
    user_id INTEGER NOT NULL,
    steam_appid INTEGER NOT NULL,
    added_at TIMESTAMP NOT NULL,
    notes TEXT,
    target_price DECIMAL(10,2),
    target_currency CHAR(3),

    PRIMARY KEY (user_id, steam_appid),

    FOREIGN KEY (user_id)
        REFERENCES "User"(user_id)
        ON DELETE CASCADE,

    FOREIGN KEY (steam_appid)
        REFERENCES Game(steam_appid),

    CHECK (target_price IS NULL OR target_price >= 0),

    CHECK (
        (target_price IS NULL AND target_currency IS NULL)
        OR
        (target_price IS NOT NULL AND target_currency IS NOT NULL)
    )
);

CREATE TABLE Review (
    review_id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    steam_appid INTEGER NOT NULL,
    rating INTEGER NOT NULL,
    review_text TEXT,
    created_at TIMESTAMP NOT NULL,
    edited_at TIMESTAMP,

    FOREIGN KEY (user_id)
        REFERENCES "User"(user_id)
        ON DELETE CASCADE,

    FOREIGN KEY (steam_appid)
        REFERENCES Game(steam_appid),

    UNIQUE (user_id, steam_appid),

    CHECK (rating >= 1 AND rating <= 5),

    CHECK (
        edited_at IS NULL
        OR edited_at >= created_at
    )
);

CREATE TABLE PriceSnapshot (
    price_id SERIAL PRIMARY KEY,
    steam_appid INTEGER NOT NULL,
    currency CHAR(3) NOT NULL,
    list_price DECIMAL(10,2) NOT NULL,
    sale_price DECIMAL(10,2) NOT NULL,
    source VARCHAR(255) NOT NULL,
    imported_at TIMESTAMP NOT NULL,
    observed_at TIMESTAMP,

    FOREIGN KEY (steam_appid)
        REFERENCES Game(steam_appid),

    CHECK (list_price >= 0),
    CHECK (sale_price >= 0),
    CHECK (sale_price <= list_price)
);

CREATE TABLE GameUpdate (
    update_id SERIAL PRIMARY KEY,
    steam_appid INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    title VARCHAR(255) NOT NULL,
    summary TEXT,
    published_at TIMESTAMP,
    source_url TEXT,

    FOREIGN KEY (steam_appid)
        REFERENCES Game(steam_appid),

    FOREIGN KEY (user_id)
        REFERENCES "User"(user_id)
);
```

### `team_sql/02_load_steam.sql`

```sql
\copy Game (steam_appid, title, release_date, is_free_to_play, critic_score, imported_at) FROM 'data/csv_team/game.csv' WITH (FORMAT csv, HEADER)
\copy Company (company_id, name) FROM 'data/csv_team/company.csv' WITH (FORMAT csv, HEADER)
\copy Genre (genre_id, name) FROM 'data/csv_team/genre.csv' WITH (FORMAT csv, HEADER)
\copy GameCompany FROM 'data/csv_team/game_company.csv' WITH (FORMAT csv, HEADER)
\copy GameGenre FROM 'data/csv_team/game_genre.csv' WITH (FORMAT csv, HEADER)
\copy PriceSnapshot (steam_appid, currency, list_price, sale_price, source, observed_at, imported_at) FROM 'data/csv_team/price_snapshot.csv' WITH (FORMAT csv, HEADER)

SELECT setval(pg_get_serial_sequence('company', 'company_id'), (SELECT max(company_id) FROM Company));
SELECT setval(pg_get_serial_sequence('genre', 'genre_id'), (SELECT max(genre_id) FROM Genre));
```

### `team_sql/03_synthetic.sql`

```sql
INSERT INTO "User" (name, email, password_hash, account_role, created_at) VALUES
('Shivraj Jadeja',   'shivraj@example.com',     md5('demo-pass-1'),  'admin', now()),
('Divyanshu Tandon', 'divyanshu@example.com',   md5('demo-pass-2'),  'admin', now()),
('Shivansh Goyal',   'shivansh@example.com',    md5('demo-pass-3'),  'user',  now()),
('Dikshant Sharma',  'dikshant@example.com',    md5('demo-pass-4'),  'user',  now()),
('Maya Patel',       'maya.patel@example.com',  md5('demo-pass-5'),  'user',  now()),
('Jordan Lee',       'jordan.lee@example.com',  md5('demo-pass-6'),  'user',  now()),
('Sam Rivera',       'sam.rivera@example.com',  md5('demo-pass-7'),  'user',  now()),
('Ava Chen',         'ava.chen@example.com',    md5('demo-pass-8'),  'user',  now()),
('Noah Brooks',      'noah.brooks@example.com', md5('demo-pass-9'),  'user',  now()),
('Priya Nair',       'priya.nair@example.com',  md5('demo-pass-10'), 'user',  now());

INSERT INTO WatchlistEntry (user_id, steam_appid, added_at, target_price, target_currency)
SELECT user_id, steam_appid, now(), round((sale_price * (0.8 + random() * 0.4))::numeric, 2), currency
FROM (SELECT u.user_id, p.steam_appid, p.sale_price, p.currency,
             row_number() OVER (PARTITION BY u.user_id ORDER BY random()) AS rn
      FROM "User" u CROSS JOIN PriceSnapshot p
      WHERE u.account_role = 'user') t
WHERE rn <= 6;

INSERT INTO Review (user_id, steam_appid, rating, review_text, created_at)
SELECT user_id, steam_appid, 1 + rn % 5,
       (ARRAY['Not worth it.', 'Rough around the edges.', 'Decent for the price.',
              'Fun and polished.', 'One of my favorites.'])[1 + rn % 5],
       now()
FROM (SELECT u.user_id, g.steam_appid,
             row_number() OVER (PARTITION BY u.user_id ORDER BY random()) AS rn
      FROM "User" u CROSS JOIN Game g
      WHERE u.account_role = 'user') t
WHERE rn <= 12;

INSERT INTO GameUpdate (steam_appid, user_id, title, summary, published_at, source_url)
SELECT steam_appid, 1 + floor(random() * 2)::int, '[Demo] Update announcement',
       'Demonstration record entered by an administrator. Not an official Steam announcement.',
       timestamp '2025-06-01' + floor(random() * 400)::int * interval '1 day',
       'https://store.steampowered.com/app/' || steam_appid
FROM (SELECT steam_appid FROM Game ORDER BY random() LIMIT 20) g;
```

### `team_sql/04_check.sql`

```sql
SELECT 'game' AS table_name, count(*) AS rows FROM Game
UNION ALL SELECT 'company', count(*) FROM Company
UNION ALL SELECT 'genre', count(*) FROM Genre
UNION ALL SELECT 'gamecompany', count(*) FROM GameCompany
UNION ALL SELECT 'gamegenre', count(*) FROM GameGenre
UNION ALL SELECT 'pricesnapshot', count(*) FROM PriceSnapshot
UNION ALL SELECT 'User', count(*) FROM "User"
UNION ALL SELECT 'watchlistentry', count(*) FROM WatchlistEntry
UNION ALL SELECT 'review', count(*) FROM Review
UNION ALL SELECT 'gameupdate', count(*) FROM GameUpdate;

SELECT * FROM Game ORDER BY steam_appid LIMIT 5;
SELECT * FROM GameUpdate ORDER BY update_id LIMIT 6;
```

### `scripts/make_csv.py`

```python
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
```
