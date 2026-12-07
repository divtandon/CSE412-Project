# Phase 03: Games Tracker Application

A Flask web application that uses the PostgreSQL database from Phase 02. The catalog has 24,177 Steam games: the 5,000 sampled in Phase 02 plus every popular game (one with Steam recommendations) in the full Steam Dataset 2025.

![Home page with featured rows and the catalog](images/home.jpg)

**Demo video:** https://youtu.be/SutHpF84i04 · **Manual:** [report/Group40.pdf](report/Group40.pdf)

## Screenshots

| | |
|---|---|
| ![Search suggestions while typing](images/search.jpg) **Search** suggests games while you type and forgives punctuation, accents and typos. | ![Game page with prices at every store](images/game.jpg) **Game pages** show the best price, where to buy it and the game's details. |
| ![Steam reviews on a game page](images/steam_reviews.jpg) **Steam reviews**: the share of recent reviews that recommend the game, with the most helpful ones. | ![Watchlist with target prices](images/watchlist.jpg) **Watchlist**: target prices compared with the best current price at any store. |
| ![Insights charts](images/insights.jpg) **Insights**: charts calculated by PostgreSQL, each with a table view. | ![Coming soon page](images/upcoming.jpg) **Coming soon**: upcoming games by release date. |
| ![SQL shown after an insert](images/admin_sql.jpg) **Administrators** add, edit and delete records and can show the SQL behind each change. | ![Game page on a phone](images/game_phone.jpg) **Phones**: every page works on a small screen. |

## Features

- Search the catalog by title, genre, company, release year and release status (released or coming soon); sort by best match, popularity, date, upcoming release, title, critic score, price or discount
- Forgiving title search: punctuation, accents, spacing and word order do not matter ("repo" finds R.E.P.O., "gate baldur" finds Baldur's Gate 3), abbreviations work ("gta", "cs2", "rdr"), typos get "Did you mean" suggestions, and the header search box suggests games while you type
- Adult-only games are hidden unless the visitor chooses to include them
- Games taken off the Steam store and replaced by a new version (GTA V Legacy → GTA V Enhanced) are hidden when browsing, marked "No longer sold" and point to the version sold now, which ranks with the old version's popularity; administrators can record this in the game form
- Game pages with cover art, description, genres, companies, price history, Steam reviews, community reviews and update announcements
- Steam player reviews: the share of recent Steam reviews that recommend a game, in Steam's wording, with its most helpful reviews; catalog cards show the percentage
- Price comparison across stores: for 545 of the most popular paid games, current prices from 13 PC game stores (Steam, GOG, Fanatical, Green Man Gaming and others). Each game page lists where to buy with the best price marked, and catalog cards show the cheapest store
- Register, log in and delete your own account
- Watchlist with notes and target prices; shows which games have reached the target at any store, and where
- One review per user per game, with an average rating
- Administrators can add, edit and delete games, add price observations and announcements, and remove reviews
- Administrators can switch on an SQL panel (the **SQL** switch in the header) that shows the query behind each list and the statement sent for each change; it is off by default
- Insights page with interactive charts calculated by PostgreSQL (best store, savings compared with Steam, discounts, release status, year, genre, company, most recommended, rating); each chart has a table view

## Structure

```text
app/        app.py, templates/, static/ (CSS and JS), requirements.txt, test_app.py
database/   gamestracker_dump.sql (full database), phase3.sql (changes on top of Phase 02),
            expand_catalog.sql and expansion/ (the larger catalog),
            add_stores.sql and stores/ (prices from other stores),
            add_steam_reviews.sql and steam_reviews/ (Steam player reviews)
scripts/    expand_catalog.py (builds database/expansion/ from Steam Dataset 2025),
            fetch_store_prices.py (builds database/stores/ from the CheapShark API),
            steam_reviews.py (builds database/steam_reviews/ from Steam Dataset 2025)
report/     Application manual (Group40.pdf and .docx), demo slides and the manual's screenshots
images/     Screenshots used in this README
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

If you already built `gamestracker_team` in Phase 02, run `database\phase3.sql`, `database\expand_catalog.sql`, `database\add_stores.sql` and then `database\add_steam_reviews.sql` on it (from the `Phase-03` folder) instead of importing the dump.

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
- `Store` table and `PriceSnapshot.store_id` (every Phase 02 price is a Steam price) and `PriceSnapshot.store_url`
- Views `v_store_price` (each store's current price), `v_latest_price` (the best current price: the cheapest store) and `v_game_rating`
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
- `Game.delisted` and `Game.replaced_by` (a foreign key to `Game` itself) for games no longer sold; a `CHECK` makes sure only a delisted game has a replacement and never itself. Set for GTA V Legacy (→ GTA V Enhanced) and Episodes from Liberty City (→ GTA IV: The Complete Edition)

The script is only needed to rebuild `database/expansion/`; the dump already contains the result. The full dataset is not stored in the repository because of its size.

## Store prices (add_stores.sql)

Steam Dataset 2025 only has Steam prices. `scripts/fetch_store_prices.py` asks the free [CheapShark API](https://apidocs.cheapshark.com/) for the current US-dollar price of the most popular paid games at every store it tracks (545 games it lists, 2,441 prices), and writes `database/stores/`. `add_stores.sql` adds the stores to `Store` and the prices to `PriceSnapshot`, with links to each store (through CheapShark). Steam's current price is fetched too, so every store is compared on the same day. `v_store_price` leaves out a store's price when it is more than 30 days older than the game's newest price, so a 2025 snapshot is never compared with a December 2026 price.

## Steam reviews (add_steam_reviews.sql)

Steam Dataset 2025 also has about one million Steam player reviews: up to 100 recent reviews for each game, collected in September 2025. `scripts/steam_reviews.py` reads them for the games in the catalog and writes `database/steam_reviews/`. `add_steam_reviews.sql` loads two tables:

- `SteamReviewSummary`: for 21,929 games, how many reviews were sampled and how many recommend the game.
- `SteamReview`: up to three of the most helpful English reviews for the 6,868 games with at least 10 sampled reviews (two that recommend the game and one that does not, when there are). Reviews with slurs or explicit words are skipped.

`v_steam_score` turns the summary into a percentage and Steam's wording (Very Positive, Mixed and so on). Like Steam, it shows no score below 10 reviews and uses "Very" only from 50. Game pages show the score and the reviews; cards show the percentage. Because it is a recent sample, the score can differ from Steam's all-time score. Steam's live review API blocks automated requests, so the dataset is used instead.
