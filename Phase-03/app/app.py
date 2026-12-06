"""Games Tracker (CSE 412 Phase 03, Group 40): Flask + psycopg2 on the Phase 02 database."""
import os
import secrets
from contextlib import contextmanager
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import wraps

import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
# Without SECRET_KEY a random one is used, so a restart logs everyone out.
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(32)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

DB_CONFIG = dict(
    dbname=os.environ.get("PGDATABASE", "gamestracker_team"),
    user=os.environ.get("PGUSER", "postgres"),
    password=os.environ.get("PGPASSWORD"),
    host=os.environ.get("PGHOST", "127.0.0.1"),
    port=os.environ.get("PGPORT", "5432"),
)

PAGE_SIZE = 25
SORTS = {  # whitelist: ORDER BY cannot be a query parameter
    "newest": ("Newest release", "g.release_date DESC NULLS LAST, g.title"),
    "oldest": ("Oldest release", "g.release_date ASC NULLS LAST, g.title"),
    "title": ("Title A-Z", "g.title, g.steam_appid"),
    "score": ("Critic score", "g.critic_score DESC NULLS LAST, g.title"),
    "price": ("Lowest USD price", "p.sale_price ASC NULLS LAST, g.title"),
    "discount": ("Biggest USD discount", "p.discount_pct DESC NULLS LAST, g.title"),
}


class BadInput(Exception):
    pass


# --- database helpers ---
@contextmanager
def transaction():
    """One connection per request step: commits on success, rolls back on any error."""
    conn = psycopg2.connect(**DB_CONFIG, cursor_factory=RealDictCursor)
    try:
        with conn, conn.cursor() as cur:
            yield cur
    finally:
        conn.close()


def fetch(cur, sql, params=()):
    cur.execute(sql, params)
    return cur.fetchall()


def write(sql, params, message, show_sql=True):
    """Run one INSERT/UPDATE/DELETE and report the result to the user."""
    try:
        with transaction() as cur:
            cur.execute(sql, params)
            count, sent = cur.rowcount, cur.query.decode()
    except psycopg2.Error as e:
        # message_detail can contain whole rows, so only the primary message is shown
        flash(f"The database rejected this change: {e.diag.message_primary or 'database error'}", "err")
        return False
    if count == 0:
        flash("Nothing changed: no matching row.", "err")
        return False
    flash(f"{message} ({count} row)", "ok")
    if show_sql:
        flash(sent[:900], "sql")  # flashes live in a ~4 KB cookie
    return True


# --- form validation ---
def text(name):
    value = request.form.get(name, "").strip()
    if "\x00" in value:
        raise BadInput("Text cannot contain null characters.")
    return value or None


def money(name):
    value = text(name)
    if value is None:
        return None
    try:
        amount = Decimal(value)
    except InvalidOperation:
        raise BadInput("Prices must be numbers.")
    if not amount.is_finite():
        raise BadInput("Prices must be numbers.")
    return amount


def day(name):
    value = text(name)
    if value is None:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise BadInput("Dates must look like YYYY-MM-DD.")


# --- sessions ---
@app.before_request
def load_user():
    if request.method == "POST":  # CSRF check for every state-changing request
        sent, expected = request.form.get("csrf", ""), session.get("csrf", "")
        if not expected or not secrets.compare_digest(sent.encode(), expected.encode()):
            abort(400, "The form expired. Reload the page and try again.")
    session.setdefault("csrf", secrets.token_hex(16))
    g.user = None
    if "user_id" in session:
        with transaction() as cur:
            cur.execute('SELECT user_id, name, email, account_role FROM "User" WHERE user_id = %s',
                        (session["user_id"],))
            g.user = cur.fetchone()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.user:
            flash("Please log in first.", "err")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.user or g.user["account_role"] != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


@app.errorhandler(BadInput)
def bad_input(e):
    flash(str(e), "err")
    return redirect(request.referrer or url_for("catalog"))


@app.errorhandler(psycopg2.OperationalError)
def database_down(e):
    app.logger.error("database error: %s", e)
    return ("Cannot reach the database. Check that PostgreSQL is running and that "
            "PGPASSWORD and the other PG settings are correct.", 503)


def back_to_game(appid):
    return redirect(url_for("game", appid=appid))


# --- catalog ---
@app.route("/")
def catalog():
    q = request.args.get("q", "").strip().replace("\x00", "")
    company = request.args.get("company", "").strip().replace("\x00", "")
    genre = request.args.get("genre", type=int)
    year = request.args.get("year", type=int)
    discounted = request.args.get("discounted") == "1"
    sort = request.args.get("sort") if request.args.get("sort") in SORTS else "newest"
    page = min(max(request.args.get("page", 1, type=int), 1), 100000)

    where, params = [], []
    if q:
        where.append("g.title ILIKE %s")
        params.append(f"%{q}%")
    if genre is not None:
        where.append("""EXISTS (SELECT 1 FROM GameGenre gg
                        WHERE gg.steam_appid = g.steam_appid AND gg.genre_id = %s)""")
        params.append(genre)
    if company:
        where.append("""EXISTS (SELECT 1 FROM GameCompany gc
                        JOIN Company c ON c.company_id = gc.company_id
                        WHERE gc.steam_appid = g.steam_appid AND c.name ILIKE %s)""")
        params.append(f"%{company}%")
    if year is not None and 1950 <= year <= 2100:
        where.append("g.release_date >= make_date(%s, 1, 1) AND g.release_date < make_date(%s, 1, 1)")
        params += [year, year + 1]
    if discounted:
        where.append("p.discount_pct > 0")

    sql = f"""SELECT g.steam_appid, g.title, g.release_date, g.is_free_to_play, g.critic_score,
       p.list_price, p.sale_price, p.discount_pct, count(*) OVER () AS total
FROM Game g
LEFT JOIN v_latest_price p ON p.steam_appid = g.steam_appid AND p.currency = 'USD'
{"WHERE " + " AND ".join(where) if where else ""}
ORDER BY {SORTS[sort][1]}
LIMIT {PAGE_SIZE} OFFSET %s"""
    params.append((page - 1) * PAGE_SIZE)

    with transaction() as cur:
        games = fetch(cur, sql, params)
        sent = cur.query.decode()
        genres = fetch(cur, "SELECT genre_id, name FROM Genre ORDER BY name")
    total = games[0]["total"] if games else 0
    filters = {k: v for k, v in request.args.items() if k != "page"}
    return render_template("catalog.html", games=games, genres=genres, sorts=SORTS, sort=sort,
                           page=page, total=total, pages=-(-total // PAGE_SIZE), filters=filters,
                           sql=sent)


@app.route("/game/<int:appid>")
def game(appid):
    uid = g.user["user_id"] if g.user else None
    with transaction() as cur:
        found = fetch(cur, "SELECT * FROM Game WHERE steam_appid = %s", (appid,))
        if not found:
            abort(404)
        genres = fetch(cur, """SELECT ge.name FROM GameGenre gg
                               JOIN Genre ge ON ge.genre_id = gg.genre_id
                               WHERE gg.steam_appid = %s ORDER BY ge.name""", (appid,))
        companies = fetch(cur, """SELECT c.name, gc.company_role FROM GameCompany gc
                                  JOIN Company c ON c.company_id = gc.company_id
                                  WHERE gc.steam_appid = %s ORDER BY gc.company_role, c.name""", (appid,))
        latest = fetch(cur, "SELECT * FROM v_latest_price WHERE steam_appid = %s ORDER BY currency", (appid,))
        history = fetch(cur, """SELECT * FROM PriceSnapshot WHERE steam_appid = %s
                                ORDER BY currency, observed_at DESC NULLS LAST, price_id DESC""", (appid,))
        rating = fetch(cur, "SELECT * FROM v_game_rating WHERE steam_appid = %s", (appid,))
        reviews = fetch(cur, """SELECT r.*, u.name FROM Review r JOIN "User" u ON u.user_id = r.user_id
                                WHERE r.steam_appid = %s ORDER BY r.created_at DESC, r.review_id DESC""", (appid,))
        updates = fetch(cur, """SELECT gu.*, u.name AS author FROM GameUpdate gu
                                JOIN "User" u ON u.user_id = gu.user_id
                                WHERE gu.steam_appid = %s ORDER BY gu.published_at DESC NULLS LAST""", (appid,))
        watch = fetch(cur, "SELECT * FROM WatchlistEntry WHERE user_id = %s AND steam_appid = %s", (uid, appid))
    return render_template("game.html", game=found[0], genres=genres, companies=companies,
                           latest=latest, history=history, rating=rating[0] if rating else None,
                           reviews=reviews, updates=updates, watch=watch[0] if watch else None,
                           mine=next((r for r in reviews if r["user_id"] == uid), None))


# --- watchlist ---
@app.route("/watchlist")
@login_required
def watchlist():
    met = request.args.get("met") == "1"
    with transaction() as cur:
        rows = fetch(cur, f"""SELECT w.*, g.title, p.sale_price,
       COALESCE(w.target_currency, 'USD') AS price_currency, p.observed_at,
       p.sale_price <= w.target_price AS meets_target
FROM WatchlistEntry w
JOIN Game g ON g.steam_appid = w.steam_appid
LEFT JOIN v_latest_price p ON p.steam_appid = w.steam_appid
     AND p.currency = COALESCE(w.target_currency, 'USD')
WHERE w.user_id = %s {"AND p.sale_price <= w.target_price" if met else ""}
ORDER BY g.title""", (g.user["user_id"],))
        sent = cur.query.decode()
    return render_template("watchlist.html", rows=rows, met=met, sql=sent)


@app.route("/game/<int:appid>/watch", methods=["POST"])
@login_required
def watch(appid):
    price = money("target_price")
    currency = (text("target_currency") or "USD").upper() if price is not None else None
    write("""INSERT INTO WatchlistEntry (user_id, steam_appid, added_at, notes, target_price, target_currency)
             VALUES (%s, %s, now(), %s, %s, %s)
             ON CONFLICT (user_id, steam_appid) DO UPDATE
             SET notes = EXCLUDED.notes, target_price = EXCLUDED.target_price,
                 target_currency = EXCLUDED.target_currency""",
          (g.user["user_id"], appid, text("notes"), price, currency), "Watchlist saved")
    return back_to_game(appid)


@app.route("/game/<int:appid>/unwatch", methods=["POST"])
@login_required
def unwatch(appid):
    write("DELETE FROM WatchlistEntry WHERE user_id = %s AND steam_appid = %s",
          (g.user["user_id"], appid), "Removed from your watchlist")
    return redirect(url_for("watchlist"))


# --- reviews ---
@app.route("/game/<int:appid>/review", methods=["POST"])
@login_required
def save_review(appid):
    write("""INSERT INTO Review (user_id, steam_appid, rating, review_text, created_at)
             VALUES (%s, %s, %s, %s, now())
             ON CONFLICT (user_id, steam_appid) DO UPDATE
             SET rating = EXCLUDED.rating, review_text = EXCLUDED.review_text, edited_at = now()""",
          (g.user["user_id"], appid, text("rating"), text("review_text")), "Review saved")
    return back_to_game(appid)


@app.route("/game/<int:appid>/review/<int:review_id>/delete", methods=["POST"])
@login_required
def delete_review(appid, review_id):
    # users delete their own review; administrators may moderate any review
    write("DELETE FROM Review WHERE review_id = %s AND (user_id = %s OR %s)",
          (review_id, g.user["user_id"], g.user["account_role"] == "admin"), "Review deleted")
    return back_to_game(appid)


# --- accounts ---
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name, email = text("name"), text("email")
        password = request.form.get("password", "")
        if not name or not email or "@" not in email or len(password) < 8:
            flash("Enter a name, a valid email, and a password of at least 8 characters.", "err")
        elif write("""INSERT INTO "User" (name, email, password_hash, account_role, created_at)
                      VALUES (%s, %s, %s, 'user', now())""",
                   (name, email, generate_password_hash(password)), "Account created. Please log in",
                   show_sql=False):
            return redirect(url_for("login"))
    return render_template("auth.html", register=True)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = text("email")
        with transaction() as cur:
            cur.execute('SELECT user_id, password_hash FROM "User" WHERE lower(email) = lower(%s)', (email,))
            user = cur.fetchone()
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            session.clear()
            session["user_id"] = user["user_id"]
            return redirect(url_for("catalog"))
        flash("Wrong email or password.", "err")
    return render_template("auth.html", register=False)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("catalog"))


@app.route("/account")
@login_required
def account():
    return render_template("account.html")


@app.route("/account/delete", methods=["POST"])
@login_required
def delete_account():
    uid = g.user["user_id"]
    # One transaction: hand over authored announcements, then delete the user.
    # Watchlist entries and reviews go with the user (ON DELETE CASCADE).
    with transaction() as cur:
        cur.execute('SELECT password_hash FROM "User" WHERE user_id = %s', (uid,))
        if not check_password_hash(cur.fetchone()["password_hash"], request.form.get("password", "")):
            raise BadInput("Wrong password. Your account was not deleted.")
        if g.user["account_role"] == "admin":
            # FOR UPDATE stops two administrators from deleting each other at the same time
            admins = fetch(cur, """SELECT user_id FROM "User" WHERE account_role = 'admin'
                                   ORDER BY user_id FOR UPDATE""")
            others = [a["user_id"] for a in admins if a["user_id"] != uid]
            if not others:
                raise BadInput("You are the only administrator, so this account cannot be deleted.")
            cur.execute("UPDATE GameUpdate SET user_id = %s WHERE user_id = %s", (others[0], uid))
        cur.execute('DELETE FROM "User" WHERE user_id = %s', (uid,))
    session.clear()
    flash("Your account was deleted.", "ok")
    return redirect(url_for("catalog"))


# --- summaries ---
@app.route("/insights")
def insights():
    reports = [
        ("Games by genre", """SELECT ge.name AS genre, count(*) AS games,
       round(avg(g.critic_score), 1) AS avg_critic_score,
       count(*) FILTER (WHERE g.is_free_to_play) AS free_to_play
FROM Genre ge
JOIN GameGenre gg ON gg.genre_id = ge.genre_id
JOIN Game g ON g.steam_appid = gg.steam_appid
GROUP BY ge.genre_id, ge.name
ORDER BY games DESC, genre
LIMIT 15"""),
        ("Companies with the most games", """SELECT c.name AS company, count(DISTINCT gc.steam_appid) AS games,
       count(*) FILTER (WHERE gc.company_role = 'developer') AS developer_credits,
       count(*) FILTER (WHERE gc.company_role = 'publisher') AS publisher_credits
FROM Company c
JOIN GameCompany gc ON gc.company_id = c.company_id
GROUP BY c.company_id, c.name
HAVING count(DISTINCT gc.steam_appid) >= 3
ORDER BY games DESC, company
LIMIT 15"""),
        ("Releases by year", """SELECT EXTRACT(YEAR FROM release_date)::int AS year, count(*) AS games,
       round(avg(critic_score), 1) AS avg_critic_score
FROM Game
WHERE release_date IS NOT NULL
GROUP BY year
ORDER BY year DESC
LIMIT 15"""),
        ("Biggest recorded USD discounts", """SELECT g.title, p.list_price, p.sale_price, p.discount_pct
FROM v_latest_price p
JOIN Game g ON g.steam_appid = p.steam_appid
WHERE p.currency = 'USD' AND p.discount_pct > 0
ORDER BY p.discount_pct DESC, g.title
LIMIT 10"""),
        ("Top community ratings (2 or more reviews)", """SELECT g.title, r.avg_rating, r.review_count
FROM v_game_rating r
JOIN Game g ON g.steam_appid = r.steam_appid
WHERE r.review_count >= 2
ORDER BY r.avg_rating DESC, r.review_count DESC, g.title
LIMIT 10"""),
    ]
    with transaction() as cur:
        results = [(title, sql, fetch(cur, sql)) for title, sql in reports]
    return render_template("insights.html", results=results)


# --- administration ---
@app.route("/admin/game/new", methods=["GET", "POST"])
@app.route("/admin/game/<int:appid>/edit", methods=["GET", "POST"])
@admin_required
def game_form(appid=None):
    if request.method == "POST":
        fields = (text("title"), day("release_date"), "is_free_to_play" in request.form, text("critic_score"))
        if appid is None:
            new_id = text("steam_appid") or ""
            if not (new_id.isascii() and new_id.isdigit() and 0 < int(new_id) < 2**31):
                raise BadInput("Steam app ID must be a positive whole number.")
            if write("""INSERT INTO Game (title, release_date, is_free_to_play, critic_score,
                                          steam_appid, imported_at)
                        VALUES (%s, %s, %s, %s, %s, now())""", (*fields, int(new_id)), "Game added"):
                return back_to_game(int(new_id))
        elif write("""UPDATE Game SET title = %s, release_date = %s, is_free_to_play = %s, critic_score = %s
                      WHERE steam_appid = %s""", (*fields, appid), "Game updated"):
            return back_to_game(appid)
        return render_template("game_form.html", appid=appid, form=request.form)
    form = {}
    if appid is not None:
        with transaction() as cur:
            cur.execute("SELECT * FROM Game WHERE steam_appid = %s", (appid,))
            form = cur.fetchone() or abort(404)
    return render_template("game_form.html", appid=appid, form=form)


@app.route("/admin/game/<int:appid>/delete", methods=["POST"])
@admin_required
def delete_game(appid):
    # foreign keys block this while genres, credits, prices, reviews, etc. still refer to the game
    if write("DELETE FROM Game WHERE steam_appid = %s", (appid,), "Game deleted"):
        return redirect(url_for("catalog"))
    return back_to_game(appid)


@app.route("/admin/game/<int:appid>/price", methods=["POST"])
@admin_required
def add_price(appid):
    write("""INSERT INTO PriceSnapshot (steam_appid, currency, list_price, sale_price, source,
                                        imported_at, observed_at)
             VALUES (%s, %s, %s, %s, %s, now(), %s)""",
          (appid, (text("currency") or "").upper() or None, money("list_price"), money("sale_price"),
           text("source"), day("observed_at")), "Price observation added")
    return back_to_game(appid)


@app.route("/admin/game/<int:appid>/price/<int:price_id>/delete", methods=["POST"])
@admin_required
def delete_price(appid, price_id):
    write("DELETE FROM PriceSnapshot WHERE price_id = %s AND steam_appid = %s",
          (price_id, appid), "Price observation deleted")
    return back_to_game(appid)


@app.route("/admin/game/<int:appid>/update", methods=["POST"])
@admin_required
def add_update(appid):
    url = text("source_url")
    if url and not url.lower().startswith(("http://", "https://")):
        raise BadInput("The source URL must start with http:// or https://")
    write("""INSERT INTO GameUpdate (steam_appid, user_id, title, summary, published_at, source_url)
             VALUES (%s, %s, %s, %s, %s, %s)""",
          (appid, g.user["user_id"], text("title"), text("summary"), day("published_at"), url),
          "Announcement added")
    return back_to_game(appid)


@app.route("/admin/game/<int:appid>/update/<int:update_id>/delete", methods=["POST"])
@admin_required
def delete_update(appid, update_id):
    write("DELETE FROM GameUpdate WHERE update_id = %s AND steam_appid = %s",
          (update_id, appid), "Announcement deleted")
    return back_to_game(appid)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
