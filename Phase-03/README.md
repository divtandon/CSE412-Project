# Phase 03: Games Tracker Application

A Flask web application that uses the PostgreSQL database from Phase 02.

## Features

- Search the catalog by title, genre, company, release year and release status (released or coming soon); sort by date, upcoming release, title, critic score, price or discount
- Game pages with genres, companies, price history, reviews and update announcements
- Register, log in and delete your own account
- Watchlist with notes and target prices; shows which games have reached the target
- One review per user per game, with an average rating
- Administrators can add, edit and delete games, add price observations and announcements, and remove reviews
- Insights page with summary queries (genre, company, year, discount, rating)

## Structure

```text
app/        app.py, templates/, static/ (CSS and JS), requirements.txt, test_app.py
database/   gamestracker_dump.sql (full database), phase3.sql (changes on top of Phase 02)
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

If you already built `gamestracker_team` in Phase 02, run `database\phase3.sql` on it instead of importing the dump.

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
- `Game.coming_soon`, Steam's flag for games that were not released when the data was collected (1,203 of the 5,000). Their dates are planned dates, so the app shows them as "Coming soon" instead of as release dates. It also fills in two release dates that Phase 02 could not read.
