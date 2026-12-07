# Games Tracker

CSE 412 Database Management, Fall 2026, Arizona State University. Group 40.

Team: Shivraj Jadeja, Divyanshu Tandon, Shivansh Goyal, Dikshant Sharma

Games Tracker is a web application backed by a PostgreSQL database. Users can search a catalog of 24,177 Steam games, compare prices across 13 PC game stores, read Steam player reviews, write their own reviews, and keep a private watchlist with target prices. Administrators manage games, prices and announcements.

![Games Tracker home page](Phase-03/images/home.jpg)

## Progress by phase

### Phase 1: Proposal and ER design ([Phase-1](Phase-1))

- Defined the application, its users (visitor, registered user, administrator) and what each can do
- Designed the database in three ER diagrams (game catalog, users and tracking, prices and updates) with nine entity types
- Chose the data source (Steam Dataset 2025) and the stack (Flask, psycopg2, PostgreSQL)
- Deliverables: [proposal report](Phase-1/CSE412_Phase-1_Group40.pdf) and a [recorded presentation](https://youtu.be/xDyLHhVNcDk)

### Phase 2: Database implementation ([Phase-02](Phase-02))

- Turned the ER design into ten PostgreSQL tables with keys, foreign keys and `CHECK` constraints
- Converted a 5,000-game sample of Steam Dataset 2025 to CSV files and loaded them with `\copy`
- Added demo users, watchlists, reviews and announcements, and ran SELECT, INSERT, UPDATE and DELETE queries
- Deliverables: [report](Phase-02/CSE412_Phase-2_Group-40_report.docx), [slides](Phase-02/Games_Tracker_Phase02_Presentation.pptx), [SQL scripts](Phase-02/team_sql) and a [summary](Phase-02/Phase-2-Summary.md)

### Phase 3: Web application ([Phase-03](Phase-03))

- Flask web app on the Phase 2 database: search, game pages, watchlist, reviews, insights, and administrator tools for adding, editing and deleting records
- Catalog grown to 24,177 games: every popular game in the full dataset, with cover art, descriptions and release status
- Prices from 13 stores (CheapShark API) for the most popular games, with the best price and a link to each store
- Steam player reviews: the share of recent reviews that recommend each game, with the most helpful reviews
- Forgiving search (case, accents, punctuation and small typos do not matter) with suggestions while you type
- Database additions: `Store`, `SteamReviewSummary` and `SteamReview` tables, a self-referencing foreign key for replaced games, four views, the `pg_trgm` and `unaccent` extensions, and stricter constraints
- Deliverables: [application manual](Phase-03/report/Group40.pdf), [database dump](Phase-03/database/gamestracker_dump.sql), [demo slides](Phase-03/report/Group40-Video-Presentation.pptx) and a [demo video](https://youtu.be/SutHpF84i04)

## Quick start

See [Phase-03/README.md](Phase-03/README.md) for the full steps and screenshots. In short: restore `Phase-03/database/gamestracker_dump.sql` into a PostgreSQL 18 database named `gamestracker_team`, then run `Phase-03/app/app.py` and open http://127.0.0.1:5000.

## Technology

Python 3, Flask, psycopg2, PostgreSQL 18 (with `pg_trgm` and `unaccent`), HTML, CSS and a little JavaScript (Jinja2 templates).

## Data

Game data comes from [Steam Dataset 2025](https://github.com/VintageDon/steam-dataset-2025) (CC BY 4.0). Phase 02 used a random sample of 5,000 games; Phase 03 adds every popular game from the full dataset. The data are historical snapshots (August and September 2025), so Steam prices are not current. Steam player reviews (up to 100 recent ones a game, September 2025) also come from the dataset. Prices at other stores come from the [CheapShark API](https://apidocs.cheapshark.com/) (December 2026). Users, watchlists, Games Tracker reviews and announcements are made-up sample data.
