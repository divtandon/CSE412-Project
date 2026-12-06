\copy Game (steam_appid, title, release_date, is_free_to_play, critic_score, imported_at) FROM 'data/csv_team/game.csv' WITH (FORMAT csv, HEADER)
\copy Company (company_id, name) FROM 'data/csv_team/company.csv' WITH (FORMAT csv, HEADER)
\copy Genre (genre_id, name) FROM 'data/csv_team/genre.csv' WITH (FORMAT csv, HEADER)
\copy GameCompany FROM 'data/csv_team/game_company.csv' WITH (FORMAT csv, HEADER)
\copy GameGenre FROM 'data/csv_team/game_genre.csv' WITH (FORMAT csv, HEADER)
\copy PriceSnapshot (steam_appid, currency, list_price, sale_price, source, observed_at, imported_at) FROM 'data/csv_team/price_snapshot.csv' WITH (FORMAT csv, HEADER)

SELECT setval(pg_get_serial_sequence('company', 'company_id'), (SELECT max(company_id) FROM Company));
SELECT setval(pg_get_serial_sequence('genre', 'genre_id'), (SELECT max(genre_id) FROM Genre));
