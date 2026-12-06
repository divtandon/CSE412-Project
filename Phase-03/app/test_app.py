"""End-to-end self-check against the configured database (set the same PG variables as app.py).

It creates a temporary game and user, then removes them. Run: python test_app.py
"""
import re
import uuid
from datetime import date, timedelta

import psycopg2

from app import app, transaction

APPID = 999999999
EMAIL = f"selfcheck-{uuid.uuid4().hex[:8]}@example.com"


def one(sql, params=()):
    with transaction() as cur:
        cur.execute(sql, params)
        row = cur.fetchone()
    return next(iter(row.values())) if row else None


def post(client, url, **data):
    client.get("/login")  # makes sure the session has a CSRF token
    with client.session_transaction() as s:
        data["csrf"] = s["csrf"]
    return client.post(url, data=data, follow_redirects=True)


def main():
    assert one("SELECT 1 FROM Game WHERE steam_appid = %s", (APPID,)) is None, "test game id already used"
    user, admin, other = app.test_client(), app.test_client(), app.test_client()
    try:
        for url in ("/", "/insights", "/?q=a&sort=price&discounted=1&year=2020&genre=1&company=valve",
                    "/?q=%27%3B--&page=-5&sort=bogus&year=abc"):
            assert user.get(url).status_code == 200, url
        assert user.get("/game/1").status_code == 404
        assert user.get("/admin/game/new").status_code == 403
        assert user.post("/login", data={}).status_code == 400, "CSRF check missing"
        assert b"Please log in" in user.get("/watchlist", follow_redirects=True).data

        # release status: upcoming games never appear as released
        future = one("SELECT title FROM Game WHERE release_date > current_date ORDER BY release_date DESC LIMIT 1")
        if future:
            assert future.encode() not in user.get("/").data, "newest sort must list released games first"
            assert b"Coming " in user.get("/?status=upcoming&sort=upcoming").data
        latest = one("SELECT max(release_date) FROM Game WHERE NOT coming_soon")
        assert latest is None or latest <= date.today(), "a released game has a future date"
        insights = user.get("/insights").data.decode()
        assert f"<td>{date.today().year + 1}</td>" not in insights, "future year in releases by year"

        # default order is most popular; adult-only games are hidden unless asked for
        top = one("""SELECT g.steam_appid FROM Game g
                     LEFT JOIN (SELECT replaced_by, max(recommendations) AS r FROM Game
                                WHERE replaced_by IS NOT NULL GROUP BY replaced_by) o ON o.replaced_by = g.steam_appid
                     WHERE NOT g.is_adult AND g.replaced_by IS NULL
                     ORDER BY GREATEST(g.recommendations, o.r) DESC NULLS LAST, g.delisted, g.title LIMIT 1""")
        grid = user.get("/?sort=popular").data.decode().split('class="game-grid"', 1)[1]
        assert re.search(r'href="/game/(\d+)"', grid).group(1) == str(top), "most popular game first"
        adult = one("SELECT steam_appid FROM Game WHERE is_adult ORDER BY recommendations DESC NULLS LAST LIMIT 1")
        if adult:
            title = one("SELECT title FROM Game WHERE steam_appid = %s", (adult,))
            assert f'/game/{adult}"' not in user.get("/", query_string={"q": title}).data.decode()
            assert f'/game/{adult}"' in user.get("/", query_string={"q": title, "adult": 1}).data.decode()

        # search: % and _ are literal characters, not wildcards
        percent = one("SELECT count(*) FROM Game WHERE strpos(title, '%%') > 0 AND NOT is_adult")
        page = user.get("/?q=%25").data
        assert (f"{percent} games found".encode() in page) if percent else (b"No games" in page)
        assert user.get("/?page=999999", follow_redirects=False).status_code == 302, "past last page"

        # search ignores punctuation, spacing and word order, and suggests titles for typos
        appid, title = None, None
        with transaction() as cur:
            cur.execute("""SELECT steam_appid, title FROM Game
                           WHERE NOT is_adult AND title ~ '[[:alnum:]][^[:alnum:] ]+[[:alnum:]]'
                           ORDER BY recommendations DESC NULLS LAST LIMIT 1""")  # e.g. "Counter-Strike 2"
            appid, title = cur.fetchone().values()
        plain = re.sub(r"[^0-9a-z]+", "", title.lower())
        first_card = lambda url: re.search(r'href="/game/(\d+)"', user.get(url).data.decode()
                                           .split('class="game-grid"', 1)[1]).group(1)
        assert first_card(f"/?q={plain}") == str(appid), f"{plain!r} should find {title!r} first"
        words = re.findall(r"[0-9A-Za-z]+", title)
        assert f'/game/{appid}"' in user.get("/", query_string={"q": " ".join(reversed(words))}).data.decode()
        assert user.get(f"/api/suggest?q={plain}").get_json()[0]["title"] == title
        longest = max(words, key=len)
        if len(longest) >= 6:
            typo = longest[0] + longest[2] + longest[1] + longest[3:]  # swap two letters
            page = user.get("/", query_string={"q": typo}).data.decode()
            assert "Did you mean" in page or f'/game/{appid}"' in page, f"no help for typo {typo!r}"
        assert user.get("/api/suggest?q=%25").get_json() == []

        # administrator: insert, update, constraints
        post(admin, "/login", email="SHIVRAJ@example.com", password="demo-pass-1")
        # the SQL panels are an administrator-only option, off by default
        assert b"SQL behind this list" not in admin.get("/").data
        assert post(user, "/admin/sql").status_code == 403
        assert b"SQL behind this list" not in user.get("/").data
        post(admin, "/admin/sql", next="/")
        assert b"SQL behind this list" in admin.get("/").data
        r = post(admin, "/admin/game/new", steam_appid=APPID, title="Self Check", critic_score="50")
        assert b"SQL sent to PostgreSQL" in r.data
        assert one("SELECT title FROM Game WHERE steam_appid = %s", (APPID,)) == "Self Check"
        r = post(admin, f"/admin/game/{APPID}/edit", title="Self Check 2", critic_score="150")
        assert b"database rejected" in r.data
        post(admin, f"/admin/game/{APPID}/edit", title="Self Check 2", critic_score="90")
        assert one("SELECT critic_score FROM Game WHERE steam_appid = %s", (APPID,)) == 90
        assert b"whole number" in post(admin, f"/admin/game/{APPID}/edit", title="x", critic_score="9.5").data
        soon = (date.today() + timedelta(days=30)).isoformat()
        r = post(admin, f"/admin/game/{APPID}/edit", title="Self Check 2", critic_score="90", release_date=soon)
        assert b"in the future" in r.data and b"Self Check 2" in r.data, "form keeps what was typed"
        post(admin, f"/admin/game/{APPID}/edit", title="Self Check 2", critic_score="90", release_date=soon,
             coming_soon="on")
        assert one("SELECT coming_soon FROM Game WHERE steam_appid = %s", (APPID,)) is True
        assert b"Coming " in admin.get(f"/game/{APPID}").data
        post(admin, f"/admin/game/{APPID}/edit", title="Self Check 2", critic_score="90")

        # a game replaced by a newer version: hidden when browsing, found by search, points to the new one
        post(admin, f"/admin/game/{APPID}/edit", title="Self Check 2", critic_score="90", release_date="1951-01-01")
        assert f'/game/{APPID}"' in user.get("/?year=1951").data.decode()
        r = post(admin, f"/admin/game/{APPID}/edit", title="Self Check 2", critic_score="90", replaced_by=str(APPID))
        assert b"database rejected" in r.data, "a game cannot replace itself"
        post(admin, f"/admin/game/{APPID}/edit", title="Self Check 2", critic_score="90", replaced_by=str(top),
             release_date="1951-01-01")
        assert one("SELECT delisted FROM Game WHERE steam_appid = %s", (APPID,)) is True
        page = user.get(f"/game/{APPID}").data.decode()
        assert "No longer sold" in page and f'href="/game/{top}"' in page
        assert "Self Check 2" in user.get(f"/game/{top}").data.decode(), "the new version lists what it replaces"
        assert f'/game/{APPID}"' in user.get("/?q=self+check+2").data.decode()
        assert f'/game/{APPID}"' not in user.get("/?year=1951").data.decode(), "hidden when browsing"
        r = post(admin, f"/admin/game/{APPID}/edit", title="Self Check 2", critic_score="90", replaced_by="2147483647")
        assert b"database rejected" in r.data, "replacement must be a game in the catalog"
        post(admin, f"/admin/game/{APPID}/edit", title="Self Check 2", critic_score="90")
        assert one("SELECT delisted OR replaced_by IS NOT NULL FROM Game WHERE steam_appid = %s", (APPID,)) is False
        post(admin, f"/admin/game/{APPID}/price", currency="usd", list_price="20", sale_price="10",
             source="self check", observed_at="2025-01-01")
        r = post(admin, f"/admin/game/{APPID}/price", currency="USD", list_price="1", sale_price="2", source="x")
        assert b"database rejected" in r.data
        r = post(admin, f"/admin/game/{APPID}/price", currency="USD", list_price="NaN", sale_price="1", source="x")
        assert b"must be numbers" in r.data
        r = post(admin, f"/admin/game/{APPID}/update", title="t", source_url="javascript:alert(1)")
        assert b"must start with" in r.data
        post(admin, f"/admin/game/{APPID}/update", title="Patch", source_url="https://example.com")
        update_id = one("SELECT update_id FROM GameUpdate WHERE steam_appid = %s", (APPID,))
        assert update_id

        # registered user: account, watchlist, review
        post(user, "/register", name="Self Check", email=EMAIL, password="long-password")
        r = post(user, "/register", name="Dup", email=EMAIL.upper(), password="long-password")
        assert b"database rejected" in r.data, "emails must be unique ignoring case"
        login = user.get("/watchlist")
        assert login.status_code == 302 and "next=" in login.location
        r = post(user, login.location, email=EMAIL, password="long-password")
        assert b"My watchlist</h1>" in r.data, "login returns to the page that asked for it"
        uid = one('SELECT user_id FROM "User" WHERE email = %s', (EMAIL,))
        assert user.get("/admin/game/new").status_code == 403
        assert post(user, f"/admin/game/{APPID}/delete").status_code == 403

        post(user, f"/game/{APPID}/watch", target_price="15", target_currency="usd", notes="n")
        assert f"/game/{APPID}".encode() in user.get("/watchlist?met=1").data
        post(user, f"/game/{APPID}/watch", target_price="5", target_currency="USD")
        assert f"/game/{APPID}\"".encode() not in user.get("/watchlist?met=1").data
        post(user, f"/game/{APPID}/review", rating="4", review_text="<script>x</script>")
        assert b"<script>x" not in user.get(f"/game/{APPID}").data, "review text must be escaped"
        post(user, f"/game/{APPID}/review", rating="5", review_text="edited")
        assert one("SELECT rating FROM Review WHERE user_id = %s AND edited_at IS NOT NULL", (uid,)) == 5
        assert b"database rejected" in post(user, f"/game/{APPID}/review", rating="9").data
        assert b"whole number" in post(user, f"/game/{APPID}/review", rating="abc").data
        assert b"database rejected" in post(admin, f"/admin/game/{APPID}/delete").data, "FK should block"
        assert one("SELECT count(*) FROM PriceSnapshot WHERE steam_appid = %s", (APPID,)) == 1, \
            "a blocked game delete must not remove anything"

        # only the owner or an administrator may delete a review
        review = one("SELECT review_id FROM Review WHERE user_id = %s", (uid,))
        post(other, "/login", email="ava.chen@example.com", password="demo-pass-8")
        post(other, f"/game/{APPID}/review/{review}/delete")
        assert one("SELECT 1 FROM Review WHERE review_id = %s", (review,)) == 1
        post(admin, f"/game/{APPID}/review/{review}/delete")
        assert one("SELECT 1 FROM Review WHERE review_id = %s", (review,)) is None

        # deletes, including the account cascade
        post(user, f"/game/{APPID}/unwatch")
        assert one("SELECT 1 FROM WatchlistEntry WHERE user_id = %s", (uid,)) is None
        post(user, f"/game/{APPID}/watch")
        r = post(user, f"/game/{APPID}/unwatch", next="game")
        assert b"Add to your watchlist" in r.data, "remove from the game page returns to the game"
        post(user, f"/game/{APPID}/watch")
        post(user, "/account/delete", password="wrong")
        assert one('SELECT 1 FROM "User" WHERE user_id = %s', (uid,)) == 1
        post(user, "/account/delete", password="long-password")
        assert one('SELECT 1 FROM "User" WHERE user_id = %s', (uid,)) is None
        assert one("SELECT 1 FROM WatchlistEntry WHERE user_id = %s", (uid,)) is None, "cascade"

        price = one("SELECT price_id FROM PriceSnapshot WHERE steam_appid = %s", (APPID,))
        post(admin, f"/admin/game/{APPID}/price/{price}/delete")
        assert one("SELECT 1 FROM PriceSnapshot WHERE price_id = %s", (price,)) is None
        post(admin, f"/admin/game/{APPID}/update/{update_id}/delete")
        assert one("SELECT 1 FROM GameUpdate WHERE update_id = %s", (update_id,)) is None

        # prices from several stores: the best current price is the cheapest store
        today = date.today().isoformat()
        with transaction() as cur:
            cur.execute("INSERT INTO Store VALUES (999999, 'Self Check Store') ON CONFLICT DO NOTHING")
        try:
            post(admin, f"/admin/game/{APPID}/price", currency="USD", list_price="20", sale_price="12", source="x",
                 observed_at=today)
            # an old price at another store is not compared with this week's prices
            post(admin, f"/admin/game/{APPID}/price", store_id="999999", currency="USD", list_price="20",
                 sale_price="1", source="x", observed_at="2020-01-01")
            assert one("SELECT sale_price FROM v_latest_price WHERE steam_appid = %s", (APPID,)) == 12
            r = post(admin, f"/admin/game/{APPID}/price", store_id="999999", currency="USD", list_price="20",
                     sale_price="8", source="x", observed_at=today, store_url="http://example.com")
            assert b"must start with https://" in r.data
            post(admin, f"/admin/game/{APPID}/price", store_id="999999", currency="USD", list_price="20",
                 sale_price="8", source="x", observed_at=today, store_url="https://example.com/deal")
            assert one("SELECT store_id FROM v_latest_price WHERE steam_appid = %s", (APPID,)) == 999999
            assert one("SELECT count(*) FROM v_store_price WHERE steam_appid = %s", (APPID,)) == 2
            page = admin.get(f"/game/{APPID}").data.decode()
            assert "Where to buy" in page and "Best price: $8.00 at Self Check Store" in page
        finally:
            with transaction() as cur:
                cur.execute("DELETE FROM PriceSnapshot WHERE steam_appid = %s", (APPID,))
                cur.execute("DELETE FROM Store WHERE store_id = 999999")

        # Steam reviews: a score needs 10 sampled reviews, Steam's wording, quotes on the page and the card
        with transaction() as cur:
            cur.execute("INSERT INTO SteamReviewSummary VALUES (%s, 9, 9, DATE '2025-09-01')", (APPID,))
        assert one("SELECT label FROM v_steam_score WHERE steam_appid = %s", (APPID,)) is None
        assert "too few for a score" in admin.get(f"/game/{APPID}").data.decode()
        with transaction() as cur:
            cur.execute("UPDATE SteamReviewSummary SET sampled = 60, positive = 45 WHERE steam_appid = %s", (APPID,))
            cur.execute("INSERT INTO SteamReview VALUES (-1, %s, false, 'Self check review text', 2.5, 3, "
                        "DATE '2025-08-01')", (APPID,))
        assert one("SELECT label FROM v_steam_score WHERE steam_appid = %s", (APPID,)) == "Mostly Positive"
        page = admin.get(f"/game/{APPID}").data.decode()
        assert "75%" in page and "Not recommended" in page and "Self check review text" in page
        assert "75% positive" in admin.get("/?q=Self+Check+2").data.decode()
        ok = False
        try:
            with transaction() as cur:
                cur.execute("UPDATE SteamReviewSummary SET positive = 61 WHERE steam_appid = %s", (APPID,))
        except psycopg2.Error:
            ok = True
        assert ok, "positive cannot exceed sampled"

        # deleting a game also removes its genre, company, price and Steam review rows, in one transaction
        post(admin, f"/admin/game/{APPID}/price", currency="USD", list_price="5", sale_price="5", source="x")
        with transaction() as cur:
            cur.execute("INSERT INTO GameGenre SELECT %s, min(genre_id) FROM Genre", (APPID,))
            cur.execute("INSERT INTO GameCompany SELECT %s, min(company_id), 'developer' FROM Company", (APPID,))
        r = post(admin, f"/admin/game/{APPID}/delete")
        assert b"Game deleted" in r.data
        assert one("SELECT 1 FROM Game WHERE steam_appid = %s", (APPID,)) is None
        for table in ("GameGenre", "GameCompany", "PriceSnapshot", "SteamReview", "SteamReviewSummary"):
            assert one(f"SELECT 1 FROM {table} WHERE steam_appid = %s", (APPID,)) is None, table
        print("All checks passed.")
    finally:
        with transaction() as cur:
            for table in ("SteamReview", "SteamReviewSummary", "PriceSnapshot", "Review", "WatchlistEntry", "GameUpdate", "GameGenre", "GameCompany",
                          "Game"):
                cur.execute(f"DELETE FROM {table} WHERE steam_appid = %s", (APPID,))
            cur.execute('DELETE FROM "User" WHERE email = %s', (EMAIL,))


if __name__ == "__main__":
    main()
