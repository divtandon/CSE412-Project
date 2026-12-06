# Games Tracker

CSE 412 Database Management, Fall 2026, Arizona State University. Group 40.

Team: Shivraj Jadeja, Divyanshu Tandon, Shivansh Goyal, Dikshant Sharma

Games Tracker is a web application backed by a PostgreSQL database. Users can search a catalog of 24,177 Steam games, compare prices across stores, read Steam player reviews, write their own reviews, and keep a private watchlist with target prices. Administrators manage games, prices and announcements.

## Project phases

| Folder | Contents |
|---|---|
| [Phase-1](Phase-1) | Proposal and ER design |
| [Phase-02](Phase-02) | Relational schema, data loading and SQL queries |
| [Phase-03](Phase-03) | Web application, database dump and application manual |

## Quick start

See [Phase-03/README.md](Phase-03/README.md) for the full steps. In short: restore `Phase-03/database/gamestracker_dump.sql` into a PostgreSQL 18 database named `gamestracker_team`, then run `Phase-03/app/app.py`.

## Technology

Python 3, Flask, psycopg2, PostgreSQL 18, HTML/CSS (Jinja2 templates).

## Data

Game data comes from [Steam Dataset 2025](https://github.com/VintageDon/steam-dataset-2025) (CC BY 4.0). Phase 02 used a random sample of 5,000 games; Phase 03 adds every popular game from the full dataset. The data are historical snapshots (August and September 2025), so prices are not current. Steam player reviews (up to 100 recent ones a game, September 2025) also come from the dataset. Users, watchlists, Games Tracker reviews and announcements are made-up sample data.
