-- Adds Steam player reviews from Steam Dataset 2025 (CC BY 4.0, collected in September 2025).
-- The dataset keeps up to 100 recent reviews a game, so the score is the share of positive reviews
-- in that sample, not Steam's all-time score. Run after phase3.sql and expand_catalog.sql, from the
-- Phase-03 folder (the \copy paths are relative):
--   psql -d gamestracker_team -v ON_ERROR_STOP=1 -f database/add_steam_reviews.sql
-- The CSV files come from scripts/steam_reviews.py. Safe to run more than once.

SET client_encoding = 'UTF8';
BEGIN;

-- 1. How many sampled reviews a game has and how many recommend it (1 Game : 0..1 summary).
CREATE TABLE IF NOT EXISTS SteamReviewSummary (
    steam_appid INTEGER PRIMARY KEY REFERENCES Game (steam_appid),
    sampled     INTEGER NOT NULL CHECK (sampled > 0),
    positive    INTEGER NOT NULL CHECK (positive BETWEEN 0 AND sampled),
    collected   DATE    NOT NULL
);

-- 2. A few of the most helpful English reviews (1 Game : N reviews).
CREATE TABLE IF NOT EXISTS SteamReview (
    review_id      BIGINT  PRIMARY KEY,               -- Steam's recommendation id
    steam_appid    INTEGER NOT NULL REFERENCES Game (steam_appid),
    voted_up       BOOLEAN NOT NULL,                  -- recommended or not
    review_text    TEXT    NOT NULL CHECK (length(review_text) > 0),
    playtime_hours NUMERIC(8,1) CHECK (playtime_hours >= 0),
    votes_up       INTEGER NOT NULL DEFAULT 0 CHECK (votes_up >= 0),  -- "helpful" votes on Steam
    posted_on      DATE    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_steamreview_game ON SteamReview (steam_appid, votes_up DESC);

-- 3. Score and Steam's wording for it. Steam needs at least 10 reviews before it shows a score,
-- and uses "Very" only from 50 reviews; the same rules are applied to the sample.
CREATE OR REPLACE VIEW v_steam_score AS
SELECT steam_appid, sampled, positive, collected,
       round(100.0 * positive / sampled)::int AS pct_positive,
       CASE WHEN sampled < 10 THEN NULL
            WHEN 100.0 * positive / sampled >= 80 THEN CASE WHEN sampled >= 50 THEN 'Very Positive' ELSE 'Positive' END
            WHEN 100.0 * positive / sampled >= 70 THEN 'Mostly Positive'
            WHEN 100.0 * positive / sampled >= 40 THEN 'Mixed'
            WHEN 100.0 * positive / sampled >= 20 THEN 'Mostly Negative'
            ELSE CASE WHEN sampled >= 50 THEN 'Very Negative' ELSE 'Negative' END
       END AS label
FROM SteamReviewSummary;

CREATE TEMP TABLE stage_summary (steam_appid INTEGER, sampled INTEGER, positive INTEGER) ON COMMIT DROP;
\copy stage_summary FROM 'database/steam_reviews/review_summary.csv' WITH (FORMAT csv, HEADER)

CREATE TEMP TABLE stage_review (review_id BIGINT, steam_appid INTEGER, voted_up BOOLEAN, review_text TEXT,
    playtime_hours NUMERIC(8,1), votes_up INTEGER, posted_on DATE) ON COMMIT DROP;
\copy stage_review FROM 'database/steam_reviews/review_quote.csv' WITH (FORMAT csv, HEADER)

INSERT INTO SteamReviewSummary (steam_appid, sampled, positive, collected)
SELECT s.steam_appid, s.sampled, s.positive, DATE '2025-09-01'
FROM stage_summary s JOIN Game g ON g.steam_appid = s.steam_appid
ON CONFLICT (steam_appid) DO UPDATE SET sampled = EXCLUDED.sampled, positive = EXCLUDED.positive,
                                        collected = EXCLUDED.collected;

-- The quotes are replaced as a set, so a newer CSV does not leave old picks behind.
DELETE FROM SteamReview r WHERE NOT EXISTS (SELECT 1 FROM stage_review s WHERE s.review_id = r.review_id);

INSERT INTO SteamReview (review_id, steam_appid, voted_up, review_text, playtime_hours, votes_up, posted_on)
SELECT s.review_id, s.steam_appid, s.voted_up, s.review_text, s.playtime_hours, s.votes_up, s.posted_on
FROM stage_review s JOIN Game g ON g.steam_appid = s.steam_appid
ON CONFLICT (review_id) DO NOTHING;

COMMIT;

ANALYZE SteamReviewSummary;
ANALYZE SteamReview;
