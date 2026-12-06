-- Load the Steam catalog from CSV. Run from the Phase-02 folder.
-- \copy is psql's client-side COPY, so the server needs no access to our files.

\copy game (steam_appid, title, release_date, is_free_to_play, critic_score) FROM 'data/csv/game.csv' WITH (FORMAT csv, HEADER)
\copy company (company_id, name) FROM 'data/csv/company.csv' WITH (FORMAT csv, HEADER)
\copy genre (genre_id, name) FROM 'data/csv/genre.csv' WITH (FORMAT csv, HEADER)
\copy game_company FROM 'data/csv/game_company.csv' WITH (FORMAT csv, HEADER)
\copy game_genre FROM 'data/csv/game_genre.csv' WITH (FORMAT csv, HEADER)
\copy price_snapshot (steam_appid, currency, list_price, sale_price, source, observed_at) FROM 'data/csv/price_snapshot.csv' WITH (FORMAT csv, HEADER)

-- we gave company and genre their ids ourselves, so move the sequences past them
SELECT setval(pg_get_serial_sequence('company', 'company_id'), (SELECT max(company_id) FROM company));
SELECT setval(pg_get_serial_sequence('genre', 'genre_id'), (SELECT max(genre_id) FROM genre));
