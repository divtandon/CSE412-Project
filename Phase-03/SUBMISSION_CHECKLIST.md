# Phase 03 Requirements Audit

Start with the [setup guide](README.md). The [database dump](database/gamestracker_dump.sql) contains the complete Phase 03 database. The [application](app/) contains the Flask source, templates, dependencies, and self-check. The [report folder](report/) contains the editable manual, PDF, screenshots, and video presentation.

## Requirement cross-check

| Requirement | Status | Evidence or remaining action |
|---|---|---|
| Fully functional database application | Partially verified | The full dump restored into a fresh PostgreSQL 18 database with 5,000 games and 2,999 latest-price rows. Both Python files pass syntax checks. Run the Flask self-check with the dependencies installed and the restored database configured. |
| Query, insert, update and delete operations | Ready | Implemented in the app and shown in the report screenshots. |
| Public GitHub repository | Ready | `https://github.com/divtandon/CSE412-Project` is public. |
| Complete source code and database | Ready | `app/`, `database/gamestracker_dump.sql` and `database/phase3.sql` are present. |
| Repository link in the manual | Ready | The GitHub link appears in Section 8 of `report/Group40.pdf`. |
| Application overview and purpose | Ready | Section 1 of the manual. |
| Database design summary and ER diagrams | Ready | Section 2 contains three ER diagrams, the ten-table summary, keys and constraints. |
| Technology stack | Ready | Section 3 lists the front end, back end, database, libraries and data source. |
| Setup instructions | Ready | Section 4 covers prerequisites, database restore, dependency installation and app startup. |
| Feature list | Ready | Section 5 covers search, add, update, delete, watchlist, reviews and insights. |
| Labeled screenshots | Ready | Section 6 shows query, insert, update, constraint, watchlist, delete and insight workflows. |
| Authentication details | Ready | Section 4 includes administrator and user test logins. |
| Team member names | Ready | All four names appear on page 1. |
| Student IDs from the supplied template | Needs team input | All four student ID fields are blank. |
| Team roles, responsibilities and contribution percentages | Ready | The manual lists shared implementation and testing, with 25% for each of the four members. |
| Video demonstration, 10 minutes maximum | Needs recording | Use the [PowerPoint speaker notes](report/Group40-Video-Presentation.pptx) for a nine-minute walkthrough with a speaking segment for each team member. Show the live application workflow and database query, insert, update, and delete operations. |
| YouTube link in the manual | Needs video URL | Upload the Phase 03 video as public or unlisted and insert its URL in Section 7. |
| PDF format and filename | Ready | `report/Group40.pdf` is a 10-page PDF, within the 20-page limit. |
| Report formatting | Ready | Arial 12 pt, 1.15 spacing, justified body text and left-aligned headings match the assignment guidance. |
| Canvas ZIP | Draft assembled | Replace the draft PDF with the final `Group40.pdf` after filling the student IDs and YouTube link. The ZIP also needs the full `app/` and `database/` folders. |

## Phase 1 and Phase 2 reference check

| Reference | Cross-check result |
|---|---|
| Application scope | Phase 1 defines the same Games Tracker scope used in Phase 3: catalog search, prices, reviews, personal watchlists, and visitor, user and administrator roles. |
| Technology plan | Phase 1 specifies Flask, psycopg2 and PostgreSQL. Phase 3 uses that same stack. |
| ER design | Phase 1 describes three ER diagrams and nine entity types. Phase 2 implements ten tables because `GameGenre` is the many-to-many bridge; the Phase 3 manual explains the same mapping. |
| Schema continuity | The Phase 3 dump contains all ten Phase 2 tables: `Game`, `Company`, `Genre`, `User`, `GameCompany`, `GameGenre`, `WatchlistEntry`, `Review`, `PriceSnapshot` and `GameUpdate`. |
| Data continuity | Phase 2 records 5,000 games and the same Steam Dataset 2025 source used by the Phase 3 app and manual. |
| CRUD continuity | Phase 2 demonstrates SELECT, INSERT, UPDATE and DELETE in SQL. Phase 3 exposes the same operations through the web application and screenshots. |
| Phase 2 limits resolved | The Phase 3 scripts and database dump contain the case-insensitive email index, salted hashes for all ten demo accounts, three-letter currency checks, and the `v_latest_price` and `v_game_rating` views. |
| Earlier video link | The Phase 1 YouTube link documents the Phase 1 presentation only. It does not satisfy the separate Phase 3 application demonstration requirement. |
| Contribution reference | The Phase 2 report associates Shivansh Goyal with schema work, Divyanshu Tandon with data population, and Shivraj Jadeja with queries and CRUD. Dikshant Sharma's Phase 2 row is blank. This is useful context, but the team must confirm the Phase 3 roles and percentages. |

No scope, schema, technology, or data-source contradiction was found between the three phases.

## Final actions before submission

1. Add the four student IDs to `report/Group40.docx`.
2. Record and upload the Phase 03 demonstration video.
3. Add the YouTube URL in Section 7 of the Word manual.
4. Export the submission copy as `Group40.pdf` and verify both links.
5. Update the Canvas ZIP with the submission PDF and check the archive before uploading it.

The existing `test_app.py` self-check requires a running `gamestracker_team` database and its PostgreSQL password. It should be rerun on the submission computer after the final database restore.
