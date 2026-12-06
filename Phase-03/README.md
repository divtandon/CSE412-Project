# Phase 03: Games Tracker Application

A Flask web application that uses the PostgreSQL database from Phase 02. The catalog has 24,177 Steam games: the 5,000 sampled in Phase 02 plus every popular game (one with Steam recommendations) in the full Steam Dataset 2025.

## Features

- Search the catalog by title, genre, company, release year and release status (released or coming soon); sort by best match, popularity, date, upcoming release, title, critic score, price or discount
- Forgiving title search: punctuation, accents, spacing and word order do not matter ("repo" finds R.E.P.O., "gate baldur" finds Baldur's Gate 3), abbreviations work ("gta", "cs2", "rdr"), typos get "Did you mean" suggestions, and the header search box suggests games while you type
- Adult-only games are hidden unless the visitor chooses to include them
- Game pages with cover art, description, genres, companies, price history (August and September 2025), reviews and update announcements
- Register, log in and delete your own account
- Watchlist with notes and target prices; shows which games have reached the target
- One review per user per game, with an average rating
- Administrators can add, edit and delete games, add price observations and announcements, and remove reviews
- Administrators can switch on an SQL panel (the **SQL** switch in the header) that shows the query behind each list and the statement sent for each change; it is off by default
- Insights page with summary queries (release status, most recommended, genre, company, year, discount, rating)

## Structure

```text
app/        app.py, templates/, static/ (CSS and JS), requirements.txt, test_app.py
database/   gamestracker_dump.sql (full database), phase3.sql (changes on top of Phase 02),
            expand_catalog.sql and expansion/ (the larger catalog)
scripts/    expand_catalog.py (builds database/expansion/ from Steam Dataset 2025)
report/     Application manual (Group40.pdf) and screenshots
```

## Setup

Requires PostgreSQL 18, Python 3 and Git. Commands are for Windows PowerShell, run from the `Phase-03` folder.

1. Create the database and import the dump:

```powershell
$bin = "C:\Program Files\PostgreSQL\18\bin"
$env:PGCLIENTENCODING = "UTF8"
$env:PGPASSWORD = "your_postgres_password"
& "$bin\createdb.exe" -U postgres -h 127.0.0.1 gamestracker_team
& "$bin\psql.exe" -U postgres -h 127.0.0.1 -d gamestracker_team -v ON_ERROR_STOP=1 -f database\gamestracker_dump.sql
```

If you already built `gamestracker_team` in Phase 02, run `database\phase3.sql` and then `database\expand_catalog.sql` on it (from the `Phase-03` folder) instead of importing the dump.

2. Install and run the app:

```powershell
cd app
python -m venv venv
.\venv\Scripts\python -m pip install -r requirements.txt
.\venv\Scripts\python app.py
```

3. Open http://127.0.0.1:5000

Database settings can be changed with the environment variables `PGDATABASE`, `PGUSER`, `PGPASSWORD`, `PGHOST` and `PGPORT`.

## Test logins

| Role | Email | Password |
|---|---|---|
| Administrator | shivraj@example.com | demo-pass-1 |
| Administrator | divyanshu@example.com | demo-pass-2 |
| User | ava.chen@example.com | demo-pass-8 |
| User | noah.brooks@example.com | demo-pass-9 |

## Tests

`python test_app.py` (inside `app`, with the database running) checks the main insert, update, delete, permission and constraint cases. It creates a temporary game and user and removes them afterwards.

## Database changes in phase3.sql

- Salted password hashes for the sample users
- Unique index on `lower(email)` and three-letter currency checks
- Views `v_latest_price` and `v_game_rating`
- Indexes on columns used for joins and filters
- `Game.coming_soon`, Steam's flag for games that were not released when the data was collected (1,203 of the 5,000 Phase 02 games). Their dates are planned dates, so the app shows them as "Coming soon" instead of as release dates. It also fills in two release dates that Phase 02 could not read.
- Search: the `pg_trgm` and `unaccent` extensions, functions `search_key`, `search_words` and `search_initials`, and generated columns `Game.title_key`, `title_words` and `title_initials` (PostgreSQL keeps them up to date when a title changes) with trigram indexes, so substring, abbreviation and similarity ("did you mean") searches take milliseconds

## Larger catalog (expand_catalog.sql)

Phase 02 loaded a random sample of 5,000 games, so most well-known games were missing. `scripts/expand_catalog.py` reads the CSV package of the full [Steam Dataset 2025](https://doi.org/10.5281/zenodo.17266922) (239,664 apps, CC BY 4.0) and writes the small CSV files in `database/expansion/`. `expand_catalog.sql` loads them into the same tables, so the schema keeps its Phase 02 design:

- 19,177 new games: every game with a Steam recommendation count that was not already in the catalog
- New `Game` columns: `header_image`, `short_description`, `recommendations` (popularity) and `is_adult` (Steam's adult content descriptors, or the "Sexual Content" and "Nudity" genres)
- Developers and publishers are merged into `Company` by name, as in Phase 02; localized genre names are translated to the existing English `Genre` rows
- A second `PriceSnapshot` observation from September 2025, so games in both snapshots have price history
- Indexes for the popularity sort and the adult filter

The script is only needed to rebuild `database/expansion/`; the dump already contains the result. The full dataset is not stored in the repository because of its size.
