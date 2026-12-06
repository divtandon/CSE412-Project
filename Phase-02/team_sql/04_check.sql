SELECT 'game' AS table_name, count(*) AS rows FROM Game
UNION ALL SELECT 'company', count(*) FROM Company
UNION ALL SELECT 'genre', count(*) FROM Genre
UNION ALL SELECT 'gamecompany', count(*) FROM GameCompany
UNION ALL SELECT 'gamegenre', count(*) FROM GameGenre
UNION ALL SELECT 'pricesnapshot', count(*) FROM PriceSnapshot
UNION ALL SELECT 'User', count(*) FROM "User"
UNION ALL SELECT 'watchlistentry', count(*) FROM WatchlistEntry
UNION ALL SELECT 'review', count(*) FROM Review
UNION ALL SELECT 'gameupdate', count(*) FROM GameUpdate;

SELECT * FROM Game ORDER BY steam_appid LIMIT 5;
SELECT * FROM GameUpdate ORDER BY update_id LIMIT 6;
