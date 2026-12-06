INSERT INTO "User" (name, email, password_hash, account_role, created_at) VALUES
('Shivraj Jadeja',   'shivraj@example.com',     md5('demo-pass-1'),  'admin', now()),
('Divyanshu Tandon', 'divyanshu@example.com',   md5('demo-pass-2'),  'admin', now()),
('Shivansh Goyal',   'shivansh@example.com',    md5('demo-pass-3'),  'user',  now()),
('Dikshant Sharma',  'dikshant@example.com',    md5('demo-pass-4'),  'user',  now()),
('Maya Patel',       'maya.patel@example.com',  md5('demo-pass-5'),  'user',  now()),
('Jordan Lee',       'jordan.lee@example.com',  md5('demo-pass-6'),  'user',  now()),
('Sam Rivera',       'sam.rivera@example.com',  md5('demo-pass-7'),  'user',  now()),
('Ava Chen',         'ava.chen@example.com',    md5('demo-pass-8'),  'user',  now()),
('Noah Brooks',      'noah.brooks@example.com', md5('demo-pass-9'),  'user',  now()),
('Priya Nair',       'priya.nair@example.com',  md5('demo-pass-10'), 'user',  now());

INSERT INTO WatchlistEntry (user_id, steam_appid, added_at, target_price, target_currency)
SELECT user_id, steam_appid, now(), round((sale_price * (0.8 + random() * 0.4))::numeric, 2), currency
FROM (SELECT u.user_id, p.steam_appid, p.sale_price, p.currency,
             row_number() OVER (PARTITION BY u.user_id ORDER BY random()) AS rn
      FROM "User" u CROSS JOIN PriceSnapshot p
      WHERE u.account_role = 'user') t
WHERE rn <= 6;

INSERT INTO Review (user_id, steam_appid, rating, review_text, created_at)
SELECT user_id, steam_appid, 1 + rn % 5,
       (ARRAY['Not worth it.', 'Rough around the edges.', 'Decent for the price.',
              'Fun and polished.', 'One of my favorites.'])[1 + rn % 5],
       now()
FROM (SELECT u.user_id, g.steam_appid,
             row_number() OVER (PARTITION BY u.user_id ORDER BY random()) AS rn
      FROM "User" u CROSS JOIN Game g
      WHERE u.account_role = 'user') t
WHERE rn <= 12;

INSERT INTO GameUpdate (steam_appid, user_id, title, summary, published_at, source_url)
SELECT steam_appid, 1 + floor(random() * 2)::int, '[Demo] Update announcement',
       'Demonstration record entered by an administrator. Not an official Steam announcement.',
       timestamp '2025-06-01' + floor(random() * 400)::int * interval '1 day',
       'https://store.steampowered.com/app/' || steam_appid
FROM (SELECT steam_appid FROM Game ORDER BY random() LIMIT 20) g;
