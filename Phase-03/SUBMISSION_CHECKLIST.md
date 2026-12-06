# Phase 03 Requirements Audit

This audit does not change the existing application, database, report, screenshots or README files.

## Requirement cross-check

| Requirement | Status | Evidence or remaining action |
|---|---|---|
| Fully functional database application | Evidence present | Flask application, templates, PostgreSQL scripts, database dump and end-to-end self-check are present. The Python source passes a syntax check; rerun `test_app.py` with the database password before submission. |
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
| Team roles, responsibilities and contribution percentages | Needs team input | The four contribution rows are blank; percentages should total 100%. |
| Video demonstration, 10 minutes maximum | Needs team action | Record the application workflow and database query, insert, update and delete operations. Every member must narrate a portion. |
| YouTube link in the manual | Needs team input | Section 7 still says `YouTube: ________`. Upload the Phase 03 video as public or unlisted and add its URL. |
| PDF format and filename | Ready | `report/Group40.pdf` is a 10-page PDF, within the 20-page limit. |
| Report formatting | Ready | Arial 12 pt, 1.15 spacing, justified body text and left-aligned headings match the assignment guidance. |
| Canvas ZIP | Needs final packaging | Create one ZIP containing the final PDF, complete source code and database files. |

## Final actions before submission

1. Add the four student IDs to `report/Group40.docx`.
2. Add each member's responsibility and contribution percentage.
3. Record and upload the Phase 03 demonstration video.
4. Replace the blank YouTube entry in the Word manual.
5. Export the updated manual as `report/Group40.pdf` and verify both links.
6. Create and inspect the Canvas ZIP before uploading it.

The existing `test_app.py` self-check requires a running `gamestracker_team` database and its PostgreSQL password. It should be rerun on the submission computer after the final database restore.
