# Phase 03: Games Tracker application (DRAFT for team review)

CSE 412, Group 40. **Deadline: December 6, 2026, on Canvas. No late submissions.**

A Flask + psycopg2 web application on the Phase 02 PostgreSQL database.

```text
Phase-03/
  app/                      app.py, templates/, requirements.txt, test_app.py
  database/                 gamestracker_dump.sql (full database), phase3.sql (changes on top of Phase 02)
  report/                   Group40.docx (edit this), Group40.pdf (draft export), screenshots/
```

## Run it (Windows PowerShell, from `Phase-03`)

Needs PostgreSQL 18 and Python 3.

```powershell
$bin = "C:\Program Files\PostgreSQL\18\bin"
$env:PGCLIENTENCODING = "UTF8"
$env:PGPASSWORD = "your_postgres_password"
```

Then pick **one**:

```powershell
# A. You do not have a gamestracker_team database yet
& "$bin\createdb.exe" -U postgres -h 127.0.0.1 gamestracker_team
& "$bin\psql.exe" -U postgres -h 127.0.0.1 -d gamestracker_team -v ON_ERROR_STOP=1 -f database\gamestracker_dump.sql

# B. You already built it in Phase 02
& "$bin\psql.exe" -U postgres -h 127.0.0.1 -d gamestracker_team -v ON_ERROR_STOP=1 -f database\phase3.sql
```

Start the app:

```powershell
cd app
python -m venv venv
.\venv\Scripts\python -m pip install -r requirements.txt
.\venv\Scripts\python app.py
```

Open http://127.0.0.1:5000. Self-check (adds a temporary game and user, then removes them):

```powershell
.\venv\Scripts\python test_app.py
```

## Test logins (demo only)

| Role | Email | Password |
|---|---|---|
| Admin | shivraj@example.com | demo-pass-1 |
| Admin | divyanshu@example.com | demo-pass-2 |
| User | ava.chen@example.com | demo-pass-8 |
| User | noah.brooks@example.com | demo-pass-9 |

The other demo users follow the same pattern (`demo-pass-3` to `demo-pass-10`, in the order of `Phase-02/team_sql/03_synthetic.sql`).

## What the team still has to do

- [ ] Everyone: pull, run the app, click through every feature, and read `app/app.py` (the syllabus requires that you can explain what the group submits).
- [ ] Everyone: check the AI-use rule in the syllabus and confirm with the instructor what is allowed and what must be disclosed.
- [ ] Fill the blanks in `report/Group40.docx`: student IDs, roles, % contributions, video link. Contributions must reflect what each person really did.
- [ ] Proofread the report. If the app changes, retake the affected screenshots.
- [ ] Record the video (10 minutes or less, **every member narrates**), upload to YouTube (public or unlisted).
- [ ] Make the GitHub repository **public** (Settings, then Danger Zone). It is private now and the assignment requires public.
- [ ] Export the report as `Group40.pdf`, commit it, and build the ZIP.

## Suggested video plan (about 10 minutes, assign speakers)

| Time | Speaker | Show |
|---|---|---|
| 0:00 | ________ | Purpose, users, ER diagrams, tables in pgAdmin |
| 2:00 | ________ | Catalog search, filters, sorting, game page, Insights (queries) |
| 4:30 | ________ | Admin: add a game (INSERT), edit it (UPDATE), try score 150 (constraint) |
| 6:30 | ________ | User: watchlist, target price, review, then edit the review |
| 8:00 | ________ | Deletes: blocked game delete, remove watchlist entry, review, price, announcement, then the game |

To delete the demo game, first remove everything that refers to it: the user removes the watchlist entry, then the admin deletes the review, price, and announcement.

## Build the submission ZIP

After the final report is committed, from the repository root:

```powershell
git archive -o ..\Group40.zip HEAD:Phase-03
```

It holds the PDF, the source code, and the database files.

## Known limits

- Runs locally on Flask's development server. There is no login rate limiting.
- The app connects as the `postgres` user; a restricted database role would be safer.
- Administrators cannot edit a game's genres or companies, and users cannot change their name or password.
- Catalog price and discount columns use USD records only. The game page and watchlist handle other currencies.
- Catalog data is imported by the Phase 02 scripts, not from inside the app.

## Working together

```powershell
git pull
git switch -c yourname/change
# edit, test
git add -A
git commit -m "Describe the change"
git push -u origin yourname/change
```

Then open a pull request into `main`. Word and PDF files cannot be merged, so only one person edits the report at a time.
