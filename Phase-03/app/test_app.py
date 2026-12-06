"""End-to-end self-check against the configured database (set the same PG variables as app.py).

It creates a temporary game and user, then removes them. Run: python test_app.py
"""
import uuid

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

        # administrator: insert, update, constraints
        post(admin, "/login", email="SHIVRAJ@example.com", password="demo-pass-1")
        post(admin, "/admin/game/new", steam_appid=APPID, title="Self Check", critic_score="50")
        assert one("SELECT title FROM Game WHERE steam_appid = %s", (APPID,)) == "Self Check"
        r = post(admin, f"/admin/game/{APPID}/edit", title="Self Check 2", critic_score="150")
        assert b"database rejected" in r.data
        post(admin, f"/admin/game/{APPID}/edit", title="Self Check 2", critic_score="90")
        assert one("SELECT critic_score FROM Game WHERE steam_appid = %s", (APPID,)) == 90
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
        post(user, "/login", email=EMAIL, password="long-password")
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
        assert b"database rejected" in post(admin, f"/admin/game/{APPID}/delete").data, "FK should block"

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
        post(user, "/account/delete", password="wrong")
        assert one('SELECT 1 FROM "User" WHERE user_id = %s', (uid,)) == 1
        post(user, "/account/delete", password="long-password")
        assert one('SELECT 1 FROM "User" WHERE user_id = %s', (uid,)) is None
        assert one("SELECT 1 FROM WatchlistEntry WHERE user_id = %s", (uid,)) is None, "cascade"

        price = one("SELECT price_id FROM PriceSnapshot WHERE steam_appid = %s", (APPID,))
        post(admin, f"/admin/game/{APPID}/price/{price}/delete")
        post(admin, f"/admin/game/{APPID}/update/{update_id}/delete")
        post(admin, f"/admin/game/{APPID}/delete")
        assert one("SELECT 1 FROM Game WHERE steam_appid = %s", (APPID,)) is None
        print("All checks passed.")
    finally:
        with transaction() as cur:
            for table in ("PriceSnapshot", "Review", "WatchlistEntry", "GameUpdate", "Game"):
                cur.execute(f"DELETE FROM {table} WHERE steam_appid = %s", (APPID,))
            cur.execute('DELETE FROM "User" WHERE email = %s', (EMAIL,))


if __name__ == "__main__":
    main()
