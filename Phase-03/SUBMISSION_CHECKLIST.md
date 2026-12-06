# Phase 03 submission checklist

Use the [setup guide](README.md) to run Games Tracker. The [Flask app](app/) includes its templates, dependencies, and self-check. For a fresh database, restore the [full dump](database/gamestracker_dump.sql). If you already have the Phase 02 database, follow the setup guide to apply the [Phase 03 changes](database/phase3.sql).

## What’s ready

| Item | What we checked |
|---|---|
| App and database | The dump restored in PostgreSQL 18 with 24,177 games, 21,684 latest-price rows, 2,441 store prices from 13 stores, and Steam review scores for 21,929 games with 19,364 review quotes. The full `test_app.py` self-check passed with the pinned Flask and psycopg2 versions. It covers query, insert, update, delete, and how the app handles permissions and invalid input. |
| Public repository | The complete source and database files are in this repository. Section 8 of the manual gives the GitHub URL. |
| [Project manual](report/Group40.pdf) | Sections 1–6 cover the app, ER diagrams (including one for the Phase 3 additions) and database tables, technology stack, setup, features, and labeled screenshots. Section 4 has test logins. The cover lists all four team members, shared implementation and testing, and 25% per person. |
| PDF format | `Group40.pdf` is 17 pages, within the 20-page limit. It uses 12-point Arial, 1.15 spacing, and justified body text. |
| [Demo slides](report/Group40-Video-Presentation.pptx) | The slides and speaker notes outline a nine-minute live walkthrough with a speaking part for each team member. The team still needs to record it. |
| Canvas ZIP | The draft ZIP passed its integrity check and contains the manual, source, and database files. Replace the draft manual before uploading. |

## How the phases fit together

- [Phase 1](../Phase-1) proposed the catalog, prices, reviews, and watchlist, with separate permissions for visitors, users, and administrators. Phase 03 uses the planned Flask, psycopg2, and PostgreSQL stack.
- [Phase 02](../Phase-02) built ten tables from the Phase 1 design, including `GameGenre` to connect games and genres. Phase 03 keeps those tables and the 5,000 Phase 02 games, and adds 19,177 popular games from the same dataset. Users can now perform the database operations from the web app.
- Phase 03 adds case-insensitive email uniqueness, salted hashes for the ten demo accounts, currency checks, and views for the latest prices and average game ratings. It also adds a `Store` table so prices from other stores (CheapShark) can be compared with Steam, and `SteamReviewSummary` and `SteamReview` with Steam player reviews from the dataset.

## Before submitting to Canvas

1. Enter the four student IDs in the private copy of [the Word manual](report/Group40.docx).
2. Record the Phase 03 demo in 10 minutes or less. Have all four members speak and show the live app querying, adding, updating, and deleting records.
3. Upload the recording to YouTube as public or unlisted. Put the link in Section 7 of the manual.
4. Export the updated manual as `Group40.pdf` and check that the YouTube and GitHub URLs open.
5. Put the final PDF and the complete `app/` and `database/` folders in one ZIP for Canvas.
