-- Adds current prices from other PC game stores (and Steam's own current price) for popular games.
-- Run after phase3.sql and expand_catalog.sql, from the Phase-03 folder (the \copy paths are relative):
--   psql -d gamestracker_team -v ON_ERROR_STOP=1 -f database/add_stores.sql
-- The CSV files come from scripts/fetch_store_prices.py (CheapShark API). Safe to run more than once.

SET client_encoding = 'UTF8';
BEGIN;

CREATE TEMP TABLE stage_store (store_id INTEGER, name TEXT) ON COMMIT DROP;
\copy stage_store FROM 'database/stores/store.csv' WITH (FORMAT csv, HEADER)

CREATE TEMP TABLE stage_store_price (steam_appid INTEGER, store_id INTEGER, list_price NUMERIC(10,2),
    sale_price NUMERIC(10,2), store_url TEXT, observed_at TIMESTAMPTZ) ON COMMIT DROP;
\copy stage_store_price FROM 'database/stores/store_price.csv' WITH (FORMAT csv, HEADER)

-- 1. Stores that have at least one price.
INSERT INTO Store (store_id, name)
SELECT store_id, name FROM stage_store
ON CONFLICT (store_id) DO UPDATE SET name = EXCLUDED.name;

-- 2. One US-dollar price per game and store, observed when the script ran.
INSERT INTO PriceSnapshot (steam_appid, currency, list_price, sale_price, source, imported_at, observed_at,
                           store_id, store_url)
SELECT s.steam_appid, 'USD', s.list_price, s.sale_price,
       'CheapShark store prices (' || to_char(s.observed_at AT TIME ZONE 'UTC', 'FMMonth YYYY') || ')',
       now(), s.observed_at AT TIME ZONE 'UTC', s.store_id, s.store_url
FROM stage_store_price s
JOIN Game g ON g.steam_appid = s.steam_appid
WHERE NOT EXISTS (SELECT 1 FROM PriceSnapshot p
                  WHERE p.steam_appid = s.steam_appid AND p.store_id = s.store_id AND p.currency = 'USD'
                    AND p.observed_at = s.observed_at AT TIME ZONE 'UTC');

COMMIT;

ANALYZE Store;
ANALYZE PriceSnapshot;
