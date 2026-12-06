# Phase 2 Summary

Group 40: Shivraj Jadeja, Divyanshu Tandon, Shivansh Goyal, Dikshant Sharma

Phase 2 turns the Phase 1 ER design into a PostgreSQL database, loads data, and runs SQL queries.

## Folder

- `CSE412_Phase-2_Group-40_report.docx` - the Phase 2 report
- `Games_Tracker_Phase02_Presentation.pptx` - slides
- `team_sql/` - the SQL scripts we use
  - `01_schema.sql` - creates the 10 tables
  - `02_load_steam.sql` - loads the Steam data with `\copy`
  - `03_synthetic.sql` - inserts demo users, watchlists, reviews and announcements
  - `04_check.sql` - row counts
- `scripts/make_csv.py` - converts the Steam JSON to CSV files
- `data/raw/games.json.gz` - Steam Dataset 2025 sample
- `data/csv_team/` - the CSV files made by `make_csv.py`
- `screenshots/` - screenshots used in the report

## Database

PostgreSQL 18, database `gamestracker_team`, 10 tables:
Game, Company, Genre, User, GameCompany, GameGenre, WatchlistEntry, Review, PriceSnapshot, GameUpdate.
(`User` needs double quotes because `user` is a reserved word.)

| Table | Rows | How it was filled |
|---|---|---|
| Game | 5,000 | COPY |
| Company | 5,542 | COPY |
| Genre | 27 | COPY |
| GameCompany | 10,058 | COPY |
| GameGenre | 13,783 | COPY |
| PriceSnapshot | 2,999 | COPY |
| User | 10 | INSERT (demo) |
| WatchlistEntry | 48 | INSERT ... SELECT (demo) |
| Review | 96 | INSERT ... SELECT (demo) |
| GameUpdate | 20 | INSERT ... SELECT (demo) |

Notes on the data:
- A release date that is not a full date (like "2025") is stored as NULL.
- A game with no price has no PriceSnapshot row. Prices were converted from cents to dollars.
- Developers and publishers are merged into one Company table by name.
- Demo announcements start with "[Demo]".

## Rebuild the database

Run from the `Phase-02` folder in PowerShell (the `\copy` paths are relative):

```powershell
$psql = "C:\Program Files\PostgreSQL\18\bin\psql.exe"
$env:PGCLIENTENCODING = "UTF8"
& $psql -U postgres -h 127.0.0.1 -c "CREATE DATABASE gamestracker_team"
& $psql -U postgres -h 127.0.0.1 -d gamestracker_team -v ON_ERROR_STOP=1 -f team_sql/01_schema.sql
& $psql -U postgres -h 127.0.0.1 -d gamestracker_team -v ON_ERROR_STOP=1 -f team_sql/02_load_steam.sql
& $psql -U postgres -h 127.0.0.1 -d gamestracker_team -v ON_ERROR_STOP=1 -f team_sql/03_synthetic.sql
& $psql -U postgres -h 127.0.0.1 -d gamestracker_team -f team_sql/04_check.sql
```

`03_synthetic.sql` can only be run once (the emails must be unique).

To make the CSV files again from the raw data:

```powershell
python -I scripts/make_csv.py data/raw/games.json.gz data/csv_team --stamp
```

## Queries used in the report

1. SELECT: 10 most recent games (filter, sort, limit)
2. SELECT: watchlist entries joined with User and Game
3. INSERT: add a new user
4. UPDATE: rename that user
5. DELETE: remove that user

## Known limits

- Email uniqueness is case-sensitive in Phase 2. Phase 3 fixes this with an index on `lower(email)`.
- Passwords are demo `md5` hashes in Phase 2. Phase 3 replaces them with salted hashes.
- Each game has at most one price, so there is no real price history.
- The demo data is random.
