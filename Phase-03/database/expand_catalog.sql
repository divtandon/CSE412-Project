-- Expands the catalog from 5,000 sampled games to every popular game in Steam Dataset 2025.
-- Run after phase3.sql, from the Phase-03 folder (the \copy paths are relative):
--   psql -d gamestracker_team -v ON_ERROR_STOP=1 -f database/expand_catalog.sql
-- The CSV files come from scripts/expand_catalog.py. Safe to run more than once.

SET client_encoding = 'UTF8';
BEGIN;

-- 1. New Game columns: cover art, description, popularity, adult-content flag.
ALTER TABLE Game ADD COLUMN IF NOT EXISTS header_image TEXT;
ALTER TABLE Game ADD COLUMN IF NOT EXISTS short_description TEXT;
ALTER TABLE Game ADD COLUMN IF NOT EXISTS recommendations INTEGER;
ALTER TABLE Game ADD COLUMN IF NOT EXISTS is_adult BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE Game DROP CONSTRAINT IF EXISTS game_recommendations_check;
ALTER TABLE Game ADD CONSTRAINT game_recommendations_check CHECK (recommendations IS NULL OR recommendations >= 0);
ALTER TABLE Game DROP CONSTRAINT IF EXISTS game_header_image_check;
ALTER TABLE Game ADD CONSTRAINT game_header_image_check CHECK (header_image IS NULL OR header_image LIKE 'https://%');

-- 2. Staging tables, dropped at COMMIT.
CREATE TEMP TABLE stage_game (steam_appid INTEGER, title TEXT, release_date DATE, is_free_to_play BOOLEAN,
                              critic_score INTEGER, coming_soon BOOLEAN) ON COMMIT DROP;
CREATE TEMP TABLE stage_extra (steam_appid INTEGER, header_image TEXT, short_description TEXT,
                               recommendations INTEGER, is_adult BOOLEAN) ON COMMIT DROP;
CREATE TEMP TABLE stage_genre (steam_appid INTEGER, genre_name TEXT) ON COMMIT DROP;
CREATE TEMP TABLE stage_credit (steam_appid INTEGER, company_name TEXT, company_role TEXT DEFAULT 'developer') ON COMMIT DROP;
CREATE TEMP TABLE stage_price (steam_appid INTEGER, currency TEXT, list_price NUMERIC(10,2),
                               sale_price NUMERIC(10,2), observed_at TIMESTAMPTZ) ON COMMIT DROP;

\copy stage_game FROM 'database/expansion/new_game.csv' WITH (FORMAT csv, HEADER)
\copy stage_extra FROM 'database/expansion/game_extra.csv' WITH (FORMAT csv, HEADER)
\copy stage_genre FROM 'database/expansion/new_game_genre.csv' WITH (FORMAT csv, HEADER)
\copy stage_credit (steam_appid, company_name) FROM 'database/expansion/new_game_developer.csv' WITH (FORMAT csv, HEADER)
CREATE TEMP TABLE stage_publisher (steam_appid INTEGER, company_name TEXT) ON COMMIT DROP;
\copy stage_publisher FROM 'database/expansion/new_game_publisher.csv' WITH (FORMAT csv, HEADER)
INSERT INTO stage_credit SELECT steam_appid, company_name, 'publisher' FROM stage_publisher;
\copy stage_price FROM 'database/expansion/price_sep2025.csv' WITH (FORMAT csv, HEADER)

-- 3. Games that are not in the catalog yet.
INSERT INTO Game (steam_appid, title, release_date, is_free_to_play, critic_score, coming_soon, imported_at)
SELECT steam_appid, title, release_date, is_free_to_play, critic_score, coming_soon, now()
FROM stage_game
ON CONFLICT (steam_appid) DO NOTHING;

-- 4. Cover art, description, popularity and adult flag for new and existing games.
UPDATE Game g
SET header_image = NULLIF(e.header_image, ''), short_description = NULLIF(e.short_description, ''),
    recommendations = e.recommendations, is_adult = e.is_adult
FROM stage_extra e
WHERE g.steam_appid = e.steam_appid;

-- 5. Companies are merged by name, as in Phase 02; then the credits are linked.
INSERT INTO Company (name)
SELECT DISTINCT s.company_name FROM stage_credit s
WHERE NOT EXISTS (SELECT 1 FROM Company c WHERE c.name = s.company_name);

INSERT INTO GameCompany (steam_appid, company_id, company_role)
SELECT DISTINCT s.steam_appid, c.company_id, s.company_role
FROM stage_credit s
JOIN (SELECT DISTINCT ON (name) company_id, name FROM Company ORDER BY name, company_id) c
     ON c.name = s.company_name
JOIN Game g ON g.steam_appid = s.steam_appid
ON CONFLICT DO NOTHING;

-- 6. Genres, matched to the existing Genre table by English name.
INSERT INTO GameGenre (steam_appid, genre_id)
SELECT DISTINCT s.steam_appid, ge.genre_id
FROM stage_genre s
JOIN Genre ge ON ge.name = s.genre_name
JOIN Game g ON g.steam_appid = s.steam_appid
ON CONFLICT DO NOTHING;

-- 7. September 2025 prices: a second observation for the original games, the first for new ones.
INSERT INTO PriceSnapshot (steam_appid, currency, list_price, sale_price, source, imported_at, observed_at)
SELECT s.steam_appid, s.currency, s.list_price, s.sale_price,
       'Steam Dataset 2025 full release (September 2025)', now(), s.observed_at AT TIME ZONE 'UTC'
FROM stage_price s
JOIN Game g ON g.steam_appid = s.steam_appid
WHERE NOT EXISTS (SELECT 1 FROM PriceSnapshot p
                  WHERE p.steam_appid = s.steam_appid AND p.currency = s.currency
                    AND p.observed_at = s.observed_at AT TIME ZONE 'UTC');

-- 8. Indexes for the new default sort (most popular) and the adult filter.
CREATE INDEX IF NOT EXISTS idx_game_popularity ON Game (recommendations DESC NULLS LAST);
CREATE INDEX IF NOT EXISTS idx_game_adult ON Game (is_adult);

-- 9. Demo data. Phase 02 filled watchlists and reviews with randomly chosen games, and some of
-- those are now flagged adult-only. Move them to well-known games (priced in USD, released, not
-- adult, not already used in that table). Watchlist targets keep the same ratio to the latest
-- price, so "target met" stays the same; ratings and review texts are unchanged.
WITH bad AS (
    SELECT w.user_id, w.steam_appid, w.target_price / NULLIF(old.sale_price, 0) AS ratio,
           row_number() OVER (ORDER BY w.user_id, w.steam_appid) AS n
    FROM WatchlistEntry w
    JOIN Game g ON g.steam_appid = w.steam_appid
    LEFT JOIN v_latest_price old ON old.steam_appid = w.steam_appid
         AND old.currency = COALESCE(w.target_currency, 'USD')
    WHERE g.is_adult),
pick AS (
    SELECT p.steam_appid, p.sale_price,
           row_number() OVER (ORDER BY g.recommendations DESC, g.steam_appid) AS n
    FROM v_latest_price p
    JOIN Game g ON g.steam_appid = p.steam_appid
    WHERE p.currency = 'USD' AND p.sale_price > 0 AND g.recommendations IS NOT NULL
      AND NOT g.is_adult AND NOT g.coming_soon
      AND NOT EXISTS (SELECT 1 FROM WatchlistEntry x WHERE x.steam_appid = p.steam_appid))
UPDATE WatchlistEntry w
SET steam_appid = pick.steam_appid,
    target_currency = CASE WHEN w.target_price IS NULL THEN NULL ELSE 'USD' END,
    target_price = CASE WHEN w.target_price IS NULL THEN NULL
                        ELSE round(pick.sale_price * COALESCE(bad.ratio, 0.9), 2) END
FROM bad JOIN pick ON pick.n = bad.n * 5
WHERE w.user_id = bad.user_id AND w.steam_appid = bad.steam_appid;

WITH bad AS (
    SELECT r.review_id, row_number() OVER (ORDER BY r.review_id) AS n
    FROM Review r JOIN Game g ON g.steam_appid = r.steam_appid
    WHERE g.is_adult),
pick AS (
    SELECT g.steam_appid, row_number() OVER (ORDER BY g.recommendations DESC, g.steam_appid) AS n
    FROM Game g
    WHERE g.recommendations IS NOT NULL AND NOT g.is_adult AND NOT g.coming_soon
      AND NOT EXISTS (SELECT 1 FROM Review x WHERE x.steam_appid = g.steam_appid))
UPDATE Review r
SET steam_appid = pick.steam_appid
FROM bad JOIN pick ON pick.n = bad.n * 5 + 2
WHERE r.review_id = bad.review_id;

-- 10. Games no longer sold. A publisher can take a game off the Steam store and sell a new version
-- instead: owners keep the old one, but nobody can buy it. replaced_by points to the version sold
-- now (a foreign key to Game itself), so the app can hide the old game when browsing, rank the new
-- one with the old one's popularity, and send visitors to it.
ALTER TABLE Game ADD COLUMN IF NOT EXISTS delisted BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE Game ADD COLUMN IF NOT EXISTS replaced_by INTEGER;
ALTER TABLE Game DROP CONSTRAINT IF EXISTS game_replaced_by_fkey;
ALTER TABLE Game ADD CONSTRAINT game_replaced_by_fkey
    FOREIGN KEY (replaced_by) REFERENCES Game (steam_appid) ON DELETE SET NULL;
ALTER TABLE Game DROP CONSTRAINT IF EXISTS game_replaced_by_check;
ALTER TABLE Game ADD CONSTRAINT game_replaced_by_check
    CHECK (replaced_by IS NULL OR (delisted AND replaced_by <> steam_appid));
CREATE INDEX IF NOT EXISTS idx_game_replaced_by ON Game (replaced_by) WHERE replaced_by IS NOT NULL;

-- Unlisted by Rockstar: GTA V Legacy (2025, for GTA V Enhanced) and Episodes from Liberty City
-- (2020, now part of GTA IV: The Complete Edition).
UPDATE Game SET delisted = true, replaced_by = 3240220
WHERE steam_appid = 271590 AND EXISTS (SELECT 1 FROM Game WHERE steam_appid = 3240220);
UPDATE Game SET delisted = true, replaced_by = 12210
WHERE steam_appid = 12220 AND EXISTS (SELECT 1 FROM Game WHERE steam_appid = 12210);

COMMIT;

ANALYZE;
