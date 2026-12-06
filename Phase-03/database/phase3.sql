-- Phase 03 changes on top of the Phase 02 database (Phase-02/team_sql).
-- Safe to run more than once.

BEGIN;

-- 1. Replace the demo md5 hashes with salted scrypt hashes (same demo passwords).
UPDATE "User" SET password_hash = 'scrypt:32768:8:1$b672cDi54ERANz1u$a9622710cf6e7d8a11141c2eda7b4fb8fb659eae7a798632fcb4b397dcc9e5ed5573e3aed38e805fa6f35a77099c9e29cfb40469a38f52186310db7fc85e3fbe'
WHERE email = 'shivraj@example.com' AND password_hash = md5('demo-pass-1');
UPDATE "User" SET password_hash = 'scrypt:32768:8:1$5UZtv7MieFMUUnjd$f820098371eea7eb61dd11d5ac4bbc3045b58b2e312bef7666d7078062b62ec47f008fa8cc7a2308ae4c245fc343029644af2620becfd63bf7d1b37a898b82b9'
WHERE email = 'divyanshu@example.com' AND password_hash = md5('demo-pass-2');
UPDATE "User" SET password_hash = 'scrypt:32768:8:1$5S5WMlYxgFoax6mC$d06bd07c49d09fda0a12e5ef99245fb193a4967ecaf6e5d8c5aae58fe536bf9f204a7744b48a5ba187133215b9b3b299db767cb34de07f5e24a290358cc8896c'
WHERE email = 'shivansh@example.com' AND password_hash = md5('demo-pass-3');
UPDATE "User" SET password_hash = 'scrypt:32768:8:1$XTKBLv6hEGO873kk$18ec971b5293aa0ee1b90e0bc1fa86a2ef067dc283fb33815f422d47b8ef611c90aabd0bf6849ad2dacf2da4a47b270ba09fa348d80ceee8ff1f01453f3e23a3'
WHERE email = 'dikshant@example.com' AND password_hash = md5('demo-pass-4');
UPDATE "User" SET password_hash = 'scrypt:32768:8:1$K1xoOEzD0i9uaBcL$12cbb6fa15612200cd54bc196e3da10923c3cf351deaf373c12ce673201f3033cf1182400fa6eeed5bc8effc8a01d790c52079ec6c887ab03349e085c363317e'
WHERE email = 'maya.patel@example.com' AND password_hash = md5('demo-pass-5');
UPDATE "User" SET password_hash = 'scrypt:32768:8:1$C8tr4VBNMTCABHLh$40bced1586e89d9b9500c58e487f21e3b1f4bde5db6e13edb7742e6ed90f4403cf6e1219934ffa529bc6244961ce54f23815a9defb86a2d4863a3719c65bd918'
WHERE email = 'jordan.lee@example.com' AND password_hash = md5('demo-pass-6');
UPDATE "User" SET password_hash = 'scrypt:32768:8:1$pTGEBw8b6gO75YID$a7e2ce8b0fd4aff488faf3c620d96fc0988a3eb397c091c6051cc170f18f5e7f7cac504a0291b73ac76c5dbdaf25c87d961c5df1f44a016afba09cef70665dbf'
WHERE email = 'sam.rivera@example.com' AND password_hash = md5('demo-pass-7');
UPDATE "User" SET password_hash = 'scrypt:32768:8:1$8mDtUNDgdRdt8vsK$b8eae3b9061f48db20009cac7c4c665127ed5ae2ffedeca4bfcf642b21d99fdbfb8adcf2a1044af0a9bcb8780e87c4ae86df87749e9bea58ea3bafb401f66cf0'
WHERE email = 'ava.chen@example.com' AND password_hash = md5('demo-pass-8');
UPDATE "User" SET password_hash = 'scrypt:32768:8:1$spxxwgPePU8vzjbz$1c28e2943e7ea96f9c12d53ccecf1519ed61e9610f95265aac573aeef13943284e0794b50556b32ca4bdcf4b7df65338b54b2978a1b6c6abeb55075fbbb696a8'
WHERE email = 'noah.brooks@example.com' AND password_hash = md5('demo-pass-9');
UPDATE "User" SET password_hash = 'scrypt:32768:8:1$zKCh7ACJKb58L9GP$f506157e06ea4d970eae1b5b421adbbbb6477253a11976b3b8d9424e646b4e9d902c77db7145ad31048567ad6d2599db228efdc16cb9aaf5410070ee350a9443'
WHERE email = 'priya.nair@example.com' AND password_hash = md5('demo-pass-10');

-- 2. Phase 1 rules that Phase 2 did not enforce yet.
-- Emails are unique regardless of case.
CREATE UNIQUE INDEX IF NOT EXISTS user_email_lower_idx ON "User" (lower(email));

-- Currencies are three-letter codes.
ALTER TABLE PriceSnapshot DROP CONSTRAINT IF EXISTS pricesnapshot_currency_code;
ALTER TABLE PriceSnapshot ADD CONSTRAINT pricesnapshot_currency_code
    CHECK (currency ~ '^[A-Z]{3}$');
ALTER TABLE WatchlistEntry DROP CONSTRAINT IF EXISTS watchlistentry_currency_code;
ALTER TABLE WatchlistEntry ADD CONSTRAINT watchlistentry_currency_code
    CHECK (target_currency ~ '^[A-Z]{3}$');

-- 3. B-tree indexes for the application's joins and filters.
-- (Primary keys already cover lookups that start with their first column.)
CREATE INDEX IF NOT EXISTS idx_game_release_date ON Game (release_date);
CREATE INDEX IF NOT EXISTS idx_gamegenre_genre ON GameGenre (genre_id);
CREATE INDEX IF NOT EXISTS idx_gamecompany_company ON GameCompany (company_id);
CREATE INDEX IF NOT EXISTS idx_pricesnapshot_game ON PriceSnapshot (steam_appid, currency, observed_at);
CREATE INDEX IF NOT EXISTS idx_review_game ON Review (steam_appid);
CREATE INDEX IF NOT EXISTS idx_watchlist_game ON WatchlistEntry (steam_appid);
CREATE INDEX IF NOT EXISTS idx_gameupdate_game ON GameUpdate (steam_appid);
CREATE INDEX IF NOT EXISTS idx_gameupdate_user ON GameUpdate (user_id);

-- 4. Stores. Phase 02 recorded Steam prices only. A price now says which store it was seen at, so the
-- app can compare stores. Store ids follow CheapShark's numbering (Steam is 1); every earlier price
-- is a Steam price, which the default fills in.
CREATE TABLE IF NOT EXISTS Store (
    store_id INTEGER PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE
);
INSERT INTO Store (store_id, name) VALUES (1, 'Steam') ON CONFLICT (store_id) DO NOTHING;
ALTER TABLE PriceSnapshot ADD COLUMN IF NOT EXISTS store_id INTEGER NOT NULL DEFAULT 1 REFERENCES Store (store_id);
ALTER TABLE PriceSnapshot ADD COLUMN IF NOT EXISTS store_url TEXT CHECK (store_url LIKE 'https://%');
CREATE INDEX IF NOT EXISTS idx_pricesnapshot_store ON PriceSnapshot (store_id);

-- 5. Views: derived values are calculated, never stored.
-- Current price at each store: the store's latest observation per game and currency, leaving out
-- stores last seen more than 30 days before the game's newest observation (an old Steam price is
-- not compared with this week's GOG price). Undated observations rank after dated ones.
CREATE OR REPLACE VIEW v_store_price AS
SELECT price_id, steam_appid, currency, list_price, sale_price, discount_pct,
       source, observed_at, imported_at, store_id, store_url
FROM (SELECT DISTINCT ON (steam_appid, currency, store_id)
             *, CASE WHEN list_price > 0
                     THEN round(100 * (list_price - sale_price) / list_price)
                     ELSE 0 END AS discount_pct,
             max(observed_at) OVER (PARTITION BY steam_appid, currency) AS newest
      FROM PriceSnapshot
      ORDER BY steam_appid, currency, store_id, observed_at DESC NULLS LAST, imported_at DESC, price_id DESC) s
WHERE newest IS NULL OR observed_at >= newest - interval '30 days';

-- Best current price per game and currency: the cheapest store (Steam first on a tie).
CREATE OR REPLACE VIEW v_latest_price AS
SELECT DISTINCT ON (steam_appid, currency)
       price_id, steam_appid, currency, list_price, sale_price, discount_pct,
       source, observed_at, imported_at, store_id, store_url
FROM v_store_price
ORDER BY steam_appid, currency, sale_price, store_id;

CREATE OR REPLACE VIEW v_game_rating AS
SELECT steam_appid, round(avg(rating), 2) AS avg_rating, count(*) AS review_count
FROM Review
GROUP BY steam_appid;

-- 6. Release status. Steam's appdetails marks unreleased games with coming_soon, but
-- Phase 02 did not keep that flag, so planned dates (some as late as 2034) looked like
-- release dates. In the Steam Dataset 2025 snapshot (collected 2025-08-31) the coming-soon
-- games are exactly those with no full date or a date after the snapshot, except nine
-- released games whose date was missing or written in an unusual format.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_schema = current_schema() AND table_name = 'game'
                     AND column_name = 'coming_soon') THEN
        ALTER TABLE Game ADD COLUMN coming_soon BOOLEAN NOT NULL DEFAULT false;
        UPDATE Game SET coming_soon = true
        WHERE (release_date IS NULL OR release_date > date '2025-08-31')
          AND steam_appid NOT IN (1269260, 1695795, 600130, 48900, 210550,
                                  3640060, 352280, 252950, 3528880);
        -- the two of those nine whose dates Phase 02 could not parse
        UPDATE Game SET release_date = date '2019-10-10'
        WHERE steam_appid = 600130 AND release_date IS NULL;  -- '10 окт. 2019 г.'
        UPDATE Game SET release_date = date '2015-07-06'
        WHERE steam_appid = 252950 AND release_date IS NULL;  -- '6 JUL 2015'
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_game_status_date ON Game (coming_soon, release_date);

-- 7. Search. Titles are compared by a search key: lower case, accents removed, and everything
-- that is not a letter or digit dropped, so "repo" finds "R.E.P.O." and "pokemon" finds "Pokémon".
-- The keys are generated columns: PostgreSQL computes them whenever a title changes, so searches
-- read them instead of recomputing them for every row. Trigram indexes make substring and
-- "did you mean" (similarity) searches fast.
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS unaccent;
-- Schema-qualified so it also works while a dump is restored (empty search_path).
CREATE OR REPLACE FUNCTION search_key(t text) RETURNS text
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
AS $$ SELECT pg_catalog.regexp_replace(pg_catalog.lower(public.unaccent('public.unaccent'::regdictionary, t)),
                                       '[^[:alnum:]]+', '', 'g') $$;
-- The same, but keeping word boundaries as single spaces (" the witcher 3 "), to rank matches at
-- the start of a word above matches inside one.
CREATE OR REPLACE FUNCTION search_words(t text) RETURNS text
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
AS $$ SELECT ' ' || pg_catalog.regexp_replace(pg_catalog.lower(public.unaccent('public.unaccent'::regdictionary, t)),
                                             '[^[:alnum:]]+', ' ', 'g') || ' ' $$;
-- First letters of the words ("Grand Theft Auto V" -> "gtav"), so abbreviations like "gta" work.
CREATE OR REPLACE FUNCTION search_initials(t text) RETURNS text
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
AS $$ SELECT pg_catalog.replace(pg_catalog.regexp_replace(public.search_words(t), ' (\S)\S*', '\1', 'g'), ' ', '') $$;
ALTER TABLE Game ADD COLUMN IF NOT EXISTS title_key TEXT GENERATED ALWAYS AS (search_key(title)) STORED;
ALTER TABLE Game ADD COLUMN IF NOT EXISTS title_words TEXT GENERATED ALWAYS AS (search_words(title)) STORED;
ALTER TABLE Game ADD COLUMN IF NOT EXISTS title_initials TEXT GENERATED ALWAYS AS (search_initials(title)) STORED;
DROP INDEX IF EXISTS idx_game_search_key;       -- earlier expression indexes, replaced below
DROP INDEX IF EXISTS idx_game_search_initials;
CREATE INDEX IF NOT EXISTS idx_game_title_key ON Game USING gin (title_key gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_game_title_initials ON Game USING gin (title_initials gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_game_title_trgm ON Game USING gin (lower(title) gin_trgm_ops);

COMMIT;

ANALYZE;
