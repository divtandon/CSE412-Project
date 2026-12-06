INSERT INTO users (name, email, password_hash, account_role) VALUES
('Shivraj Jadeja',   'shivraj@example.com',     md5('demo-pass-1'),  'admin'),
('Divyanshu Tandon', 'divyanshu@example.com',   md5('demo-pass-2'),  'admin'),
('Shivansh Goyal',   'shivansh@example.com',    md5('demo-pass-3'),  'user'),
('Dikshant Sharma',  'dikshant@example.com',    md5('demo-pass-4'),  'user'),
('Maya Patel',       'maya.patel@example.com',  md5('demo-pass-5'),  'user'),
('Jordan Lee',       'jordan.lee@example.com',  md5('demo-pass-6'),  'user'),
('Sam Rivera',       'sam.rivera@example.com',  md5('demo-pass-7'),  'user'),
('Ava Chen',         'ava.chen@example.com',    md5('demo-pass-8'),  'user'),
('Noah Brooks',      'noah.brooks@example.com', md5('demo-pass-9'),  'user'),
('Priya Nair',       'priya.nair@example.com',  md5('demo-pass-10'), 'user');

INSERT INTO watchlist_entry (user_id, steam_appid, target_price, target_currency)
SELECT user_id, steam_appid, round((sale_price * (0.8 + random() * 0.4))::numeric, 2), currency
FROM (SELECT u.user_id, p.steam_appid, p.sale_price, p.currency,
             row_number() OVER (PARTITION BY u.user_id ORDER BY random()) AS rn
      FROM users u CROSS JOIN price_snapshot p
      WHERE u.account_role = 'user') t
WHERE rn <= 6;

INSERT INTO review (user_id, steam_appid, rating, review_text)
SELECT user_id, steam_appid, 1 + rn % 5,
       (ARRAY['Not worth it.', 'Rough around the edges.', 'Decent for the price.',
              'Fun and polished.', 'One of my favorites.'])[1 + rn % 5]
FROM (SELECT u.user_id, g.steam_appid,
             row_number() OVER (PARTITION BY u.user_id ORDER BY random()) AS rn
      FROM users u CROSS JOIN game g
      WHERE u.account_role = 'user') t
WHERE rn <= 12;

INSERT INTO game_update (steam_appid, title, summary, published_at, source_url, author_id)
SELECT steam_appid, '[Demo] Update announcement',
       'Demonstration record entered by an administrator. Not an official Steam announcement.',
       date '2025-06-01' + floor(random() * 400)::int,
       'https://store.steampowered.com/app/' || steam_appid,
       1 + floor(random() * 2)::int
FROM (SELECT steam_appid FROM game ORDER BY random() LIMIT 20) g;
