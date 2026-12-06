-- Queries for the report screenshots: row counts, then a peek at each table.

SELECT 'game' AS table_name, count(*) AS rows FROM game
UNION ALL SELECT 'company', count(*) FROM company
UNION ALL SELECT 'genre', count(*) FROM genre
UNION ALL SELECT 'game_company', count(*) FROM game_company
UNION ALL SELECT 'game_genre', count(*) FROM game_genre
UNION ALL SELECT 'price_snapshot', count(*) FROM price_snapshot
UNION ALL SELECT 'users', count(*) FROM users
UNION ALL SELECT 'watchlist_entry', count(*) FROM watchlist_entry
UNION ALL SELECT 'review', count(*) FROM review
UNION ALL SELECT 'game_update', count(*) FROM game_update;

SELECT * FROM game ORDER BY steam_appid LIMIT 5;
SELECT * FROM company ORDER BY company_id LIMIT 5;
SELECT * FROM genre ORDER BY genre_id LIMIT 8;

SELECT g.title, c.name AS company, gc.company_role
FROM game_company gc
JOIN game g USING (steam_appid)
JOIN company c USING (company_id)
ORDER BY g.steam_appid, gc.company_role LIMIT 8;

SELECT g.title, ge.name AS genre
FROM game_genre gg
JOIN game g USING (steam_appid)
JOIN genre ge USING (genre_id)
ORDER BY g.steam_appid, ge.name LIMIT 8;

SELECT price_id, steam_appid, currency, list_price, sale_price, observed_at FROM price_snapshot ORDER BY price_id LIMIT 5;
SELECT user_id, name, email, account_role, created_at FROM users ORDER BY user_id;
SELECT user_id, steam_appid, added_at, notes, target_price, target_currency FROM watchlist_entry ORDER BY user_id, added_at LIMIT 8;
SELECT review_id, user_id, steam_appid, rating, review_text FROM review ORDER BY review_id LIMIT 8;
SELECT update_id, steam_appid, title, published_at, author_id FROM game_update ORDER BY update_id LIMIT 6;
