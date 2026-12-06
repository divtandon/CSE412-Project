# Games Tracker - Phase 03

CSE 412, Group 40. Due December 6, 2026 on Canvas.

Flask web app on the Phase 02 PostgreSQL database.

- `app/` - app.py, templates, requirements.txt, test_app.py
- `database/` - gamestracker_dump.sql (whole database) and phase3.sql (changes on top of Phase 02)
- `report/` - Group40.docx and Group40.pdf (application manual), screenshots

## Run it

Needs PostgreSQL 18 and Python 3. In PowerShell, from this folder:

```powershell
$bin = "C:\Program Files\PostgreSQL\18\bin"
$env:PGCLIENTENCODING = "UTF8"
$env:PGPASSWORD = "your_postgres_password"
```

New database:

```powershell
& "$bin\createdb.exe" -U postgres -h 127.0.0.1 gamestracker_team
& "$bin\psql.exe" -U postgres -h 127.0.0.1 -d gamestracker_team -v ON_ERROR_STOP=1 -f database\gamestracker_dump.sql
```

Or, if you already built gamestracker_team in Phase 02, run only the changes:

```powershell
& "$bin\psql.exe" -U postgres -h 127.0.0.1 -d gamestracker_team -v ON_ERROR_STOP=1 -f database\phase3.sql
```

Then start the app and open http://127.0.0.1:5000:

```powershell
cd app
python -m venv venv
.\venv\Scripts\python -m pip install -r requirements.txt
.\venv\Scripts\python app.py
```

`python test_app.py` runs a quick check (it adds a temporary game and user and removes them).

## Logins for testing

| Role | Email | Password |
|---|---|---|
| Admin | shivraj@example.com | demo-pass-1 |
| Admin | divyanshu@example.com | demo-pass-2 |
| User | ava.chen@example.com | demo-pass-8 |
| User | noah.brooks@example.com | demo-pass-9 |

## To do before submitting

- Fill in student IDs, roles, percentages and the video link in the report.
- Record the video (10 min max, everyone talks) and upload it to YouTube.
- Make the repo public.
- Export the report as Group40.pdf and commit it.
- Zip it: `git archive -o ..\Group40.zip HEAD:Phase-03`

## Video outline

1. Purpose, ER diagrams, tables in pgAdmin
2. Search, filters, game page, insights
3. Admin: add a game, edit it, try a critic score of 150
4. User: watchlist with target price, review, edit the review
5. Deletes: try deleting the game first (blocked), then remove the watchlist entry, review, price and announcement, then the game

## Limits

- Runs on Flask's development server, no login rate limiting.
- Connects as the postgres user.
- Admins cannot edit a game's genres or companies.
- Catalog price columns use USD only.
