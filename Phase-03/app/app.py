"""Games Tracker (CSE 412 Phase 03, Group 40): Flask + psycopg2 on the Phase 02 database."""
import os
import secrets
import threading
from contextlib import contextmanager
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import wraps

import psycopg2
import psycopg2.errorcodes
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool
from flask import Flask, abort, flash, g, jsonify, redirect, render_template, request, session, url_for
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
    # only offered with a title search: exact title, then titles starting with the search,
    # then titles with a word starting with it, then the rest; in each group games still sold
    # come before unlisted ones, then popular games first
    "relevance": ("Best match", """CASE WHEN g.title_key = search_key(%(q)s) THEN 0
                    WHEN g.title_key LIKE search_key(%(q)s) || '%%' THEN 1
                    WHEN g.title_words LIKE '%% ' || search_key(%(first)s) || '%%' THEN 2
                    ELSE 3 END, g.delisted, GREATEST(g.recommendations, old.recommendations) DESC NULLS LAST,
                    g.title"""),
    # a game that replaced an unlisted one also counts the old version's recommendations (POPULARITY_JOIN)
    "popular": ("Most popular", "GREATEST(g.recommendations, old.recommendations) DESC NULLS LAST, g.delisted, g.title"),
    # released games first; upcoming games have planned dates, not release dates
    "newest": ("Newest release", "g.coming_soon, g.release_date DESC NULLS LAST, g.title"),
    "oldest": ("Oldest release", "g.coming_soon, g.release_date ASC NULLS LAST, g.title"),
    # upcoming games: announced future dates (soonest first), then dates that have passed, then TBA
    "upcoming": ("Upcoming: soonest first",
                 "g.coming_soon DESC, g.release_date < current_date, g.release_date ASC NULLS LAST, g.title"),
    "title": ("Title A-Z", "g.title, g.steam_appid"),
    "score": ("Critic score", "g.critic_score DESC NULLS LAST, g.title"),
    "price": ("Lowest USD price", "CASE WHEN p.currency = 'USD' THEN p.sale_price END ASC NULLS LAST, g.title"),
    "discount": ("Biggest discount", "p.discount_pct DESC NULLS LAST, g.title"),
}
STATUSES = {"released": "NOT g.coming_soon", "upcoming": "g.coming_soon"}


class BadInput(Exception):
    pass


# --- database helpers ---
_pool = None
_pool_lock = threading.Lock()


def pool():
    """Connections are reused between requests instead of opening a new one each time."""
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = ThreadedConnectionPool(1, 20, **DB_CONFIG, cursor_factory=RealDictCursor)
    return _pool


@contextmanager
def transaction():
    """One transaction: commits on success, rolls back on any error."""
    p = pool()
    conn = p.getconn()
    broken = False
    try:
        with conn, conn.cursor() as cur:
            yield cur
    except (psycopg2.OperationalError, psycopg2.InterfaceError):
        broken = True  # e.g. the server restarted; do not hand this connection out again
        raise
    finally:
        p.putconn(conn, close=broken or bool(conn.closed))


def fetch(cur, sql, params=()):
    cur.execute(sql, params)
    return cur.fetchall()


def rows_word(count):
    return f"{count} row{'' if count == 1 else 's'}"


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
    flash(f"{message} ({rows_word(count)})", "ok")
    if show_sql and showing_sql():
        flash(sent[:900], "sql")  # flashes live in a ~4 KB cookie
    return True


def like(value):
    """ILIKE pattern that matches value literally: % and _ in a search are not wildcards."""
    return "%" + value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


# --- title search ---
def query_words(q):
    """Words of a title search that contain a letter or digit (at most 8)."""
    return [w for w in q.split() if any(ch.isalnum() for ch in w)][:8]


def title_matches(words, params):
    """WHERE conditions, one per word (functions in phase3.sql). A word matches when it appears in
    the title ignoring case, accents, spaces and punctuation, starting at the beginning of a title
    word: "repo" finds "R.E.P.O.", "counterstrike" finds "Counter-Strike", but "gta" does not match
    inside "Metal Slug Tactics". A word also matches the title's initials ("gta" finds
    "Grand Theft Auto V"). The LIKE uses the trigram index; the regular expression then checks
    that the match starts a word (" r e p o " allows a space between any two letters)."""
    conditions = []
    for i, word in enumerate(words):
        params[f"w{i}"] = word
        conditions.append(rf"""((g.title_key LIKE '%%' || search_key(%(w{i})s) || '%%'
                 AND g.title_words ~ (' ' || regexp_replace(search_key(%(w{i})s), '(.)', '\1 ?', 'g')))
                OR g.title_initials LIKE search_key(%(w{i})s) || '%%')""")
    return conditions


# Recommendations of the unlisted game(s) a game replaced, e.g. GTA V Legacy's for GTA V Enhanced,
# so the version sold now ranks where the old one did. Needed by the relevance and popular sorts.
POPULARITY_JOIN = """LEFT JOIN (SELECT replaced_by, max(recommendations) AS recommendations FROM Game
           WHERE replaced_by IS NOT NULL GROUP BY replaced_by) old ON old.replaced_by = g.steam_appid"""

# Price columns for a game card: the best current price, where it is, and how many stores were compared.
CARD_PRICE = """p.currency, p.list_price, p.sale_price, p.discount_pct, st.name AS store_name,
       (SELECT count(*) FROM v_store_price sp
        WHERE sp.steam_appid = p.steam_appid AND sp.currency = p.currency) AS store_count,
       ss.pct_positive AS steam_pct, ss.label AS steam_label, ss.sampled AS steam_sampled"""
# Steam review score for a card, shown only when the sample has 10 or more reviews (label is not null).
STEAM_JOIN = "LEFT JOIN v_steam_score ss ON ss.steam_appid = g.steam_appid AND ss.label IS NOT NULL"


def similar_titles(cur, q, adult):
    """'Did you mean' titles for a search with no results, by trigram word similarity (pg_trgm)."""
    cur.execute("SET LOCAL pg_trgm.word_similarity_threshold = 0.35")
    return fetch(cur, f"""SELECT g.*, {CARD_PRICE}
FROM Game g
LEFT JOIN v_latest_price p ON p.steam_appid = g.steam_appid AND p.currency = 'USD'
LEFT JOIN Store st ON st.store_id = p.store_id
{STEAM_JOIN}
WHERE lower(unaccent(%(q)s)) <%% lower(g.title) {"" if adult else "AND NOT g.is_adult"}
ORDER BY word_similarity(lower(unaccent(%(q)s)), lower(g.title)) DESC, g.recommendations DESC NULLS LAST
LIMIT 6""", {"q": q[:100]})


# --- form validation ---
def text(name):
    value = request.form.get(name, "").strip()
    if "\x00" in value:
        raise BadInput("Text cannot contain null characters.")
    return value or None


def whole(name, label):
    """A whole number, or None when empty. Ranges are left to the database's CHECK constraints."""
    value = text(name)
    if value is None:
        return None
    digits = value[1:] if value[:1] in "+-" else value
    if not (digits.isascii() and digits.isdigit()):
        raise BadInput(f"{label} must be a whole number.")
    return int(value)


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


# --- display helpers ---
@app.template_global()
def nice_date(d):
    return f"{d:%b} {d.day}, {d.year}"


CURRENCY_SIGNS = {"USD": "$", "EUR": "€", "GBP": "£", "CAD": "CA$", "AUD": "A$"}


@app.template_global()
def money_text(amount, currency):
    if amount is None:
        return ""
    sign = CURRENCY_SIGNS.get(currency)
    return f"{sign}{amount:,.2f}" if sign else f"{amount:,.2f} {currency}"


@app.template_filter()
def compact(n):
    """4661011 -> 4.7M, 12500 -> 12.5K"""
    if n is None:
        return ""
    for size, suffix in ((1_000_000, "M"), (1_000, "K")):
        if n >= size:
            return f"{n / size:.1f}".rstrip("0").rstrip(".") + suffix
    return str(n)


@app.template_global()
def cover_url(game):
    """Steam's public header image for the game (some newer games store it elsewhere)."""
    return game.get("header_image") or \
        f"https://cdn.akamai.steamstatic.com/steam/apps/{game['steam_appid']}/header.jpg"


@app.template_global()
def release_kind(game):
    if game.get("coming_soon"):
        return "upcoming"
    return "released" if game["release_date"] else "unknown"


@app.template_global()
def release_label(game):
    """How a game's release date reads on the page."""
    d = game["release_date"]
    if not game.get("coming_soon"):
        return nice_date(d) if d else "Date unknown"
    if d is None:
        return "Coming soon (date TBA)"
    if d > date.today():
        return f"Coming {nice_date(d)}"
    # planned before the 2025-08-31 snapshot; whether it shipped on time is not recorded
    return f"Planned for {nice_date(d)}"


# --- sessions ---
@app.before_request
def load_user():
    g.user = None
    if request.endpoint == "static":
        return
    if request.method == "POST":  # CSRF check for every state-changing request
        sent, expected = request.form.get("csrf", ""), session.get("csrf", "")
        if not expected or not secrets.compare_digest(sent.encode(), expected.encode()):
            abort(400, "The form expired. Reload the page and try again.")
    session.setdefault("csrf", secrets.token_hex(16))
    if "user_id" in session:
        with transaction() as cur:
            cur.execute('SELECT user_id, name, email, account_role FROM "User" WHERE user_id = %s',
                        (session["user_id"],))
            g.user = cur.fetchone()
        if g.user is None:  # the account no longer exists
            session.pop("user_id")


def safe_next(target):
    """Only redirect to paths on this site after logging in."""
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return None


@app.template_global()
def showing_sql():
    """Administrators can show the SQL behind each page and change (off by default)."""
    return bool(g.get("user") and g.user["account_role"] == "admin" and session.get("show_sql"))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.user:
            flash("Please log in first.", "err")
            back = request.full_path if request.query_string else request.path
            return redirect(url_for("login", next=back if request.method == "GET" else None))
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
    return render_template("error.html", code=503, title="Database unavailable",
                           message="Cannot reach the database. Check that PostgreSQL is running and that "
                                   "PGPASSWORD and the other PG settings are correct."), 503


ERROR_TITLES = {400: "Bad request", 403: "Administrators only", 404: "Page not found",
                405: "Not allowed", 500: "Something went wrong"}


@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(405)
@app.errorhandler(500)
def http_error(e):
    code = getattr(e, "code", 500) or 500
    message = {403: "This page is only available to administrators.",
               404: "We could not find that page or game.",
               500: "The server hit an unexpected error."}.get(code, getattr(e, "description", ""))
    return render_template("error.html", code=code, title=ERROR_TITLES.get(code, "Error"),
                           message=message), code


def back_to_game(appid):
    return redirect(url_for("game", appid=appid))


# --- catalog ---
@app.route("/")
def catalog():
    q = request.args.get("q", "").strip().replace("\x00", "")
    company = request.args.get("company", "").strip().replace("\x00", "")
    genre = request.args.get("genre", type=int)
    year = request.args.get("year", type=int)
    status = request.args.get("status") if request.args.get("status") in STATUSES else ""
    discounted = request.args.get("discounted") == "1"
    adult = request.args.get("adult") == "1"
    words = query_words(q)
    sort = request.args.get("sort") if request.args.get("sort") in SORTS else ("relevance" if words else "popular")
    if sort == "relevance" and not words:
        sort = "popular"
    page = min(max(request.args.get("page", 1, type=int), 1), 100000)

    where, params = [], {"q": q, "first": words[0] if words else ""}
    if words:
        where += title_matches(words, params)
    elif q:  # nothing but punctuation, e.g. "%": match it literally
        where.append("g.title ILIKE %(q_like)s")
        params["q_like"] = like(q)
    if genre is not None:
        where.append("""EXISTS (SELECT 1 FROM GameGenre gg
                        WHERE gg.steam_appid = g.steam_appid AND gg.genre_id = %(genre)s)""")
        params["genre"] = genre
    if company:
        where.append("""EXISTS (SELECT 1 FROM GameCompany gc
                        JOIN Company c ON c.company_id = gc.company_id
                        WHERE gc.steam_appid = g.steam_appid AND c.name ILIKE %(company)s)""")
        params["company"] = like(company)
    if year is not None and 1950 <= year <= 2100:
        where.append("g.release_date >= make_date(%(year)s, 1, 1) AND g.release_date < make_date(%(year)s + 1, 1, 1)")
        params["year"] = year
    if status:
        where.append(STATUSES[status])
    if discounted:
        where.append("p.discount_pct > 0")
    if not adult:  # adult-only games are hidden unless the visitor asks for them
        where.append("NOT g.is_adult")
    if not q:  # games replaced by a newer version are only found by searching for them
        where.append("g.replaced_by IS NULL")

    # One latest price per game: USD when recorded, otherwise the game's other currency.
    sql = f"""SELECT g.steam_appid, g.title, g.release_date, g.coming_soon, g.is_free_to_play, g.critic_score,
       g.header_image, g.recommendations, g.is_adult, g.delisted, {CARD_PRICE}, r.avg_rating, r.review_count,
       count(*) OVER () AS total
FROM Game g
{POPULARITY_JOIN}
LEFT JOIN (SELECT DISTINCT ON (steam_appid) * FROM v_latest_price
           ORDER BY steam_appid, currency <> 'USD', currency) p ON p.steam_appid = g.steam_appid
LEFT JOIN Store st ON st.store_id = p.store_id
{STEAM_JOIN}
LEFT JOIN v_game_rating r ON r.steam_appid = g.steam_appid
{"WHERE " + " AND ".join(where) if where else ""}
ORDER BY {SORTS[sort][1]}
LIMIT {PAGE_SIZE} OFFSET %(offset)s"""
    params["offset"] = (page - 1) * PAGE_SIZE
    filters = {k: v for k, v in request.args.items() if k != "page" and v != ""}
    spotlight, suggestions = [], []

    with transaction() as cur:
        games = fetch(cur, sql, params)
        sent = cur.query.decode()
        if q and not games and page == 1:
            suggestions = similar_titles(cur, q, adult)
        genres = fetch(cur, """SELECT ge.genre_id, ge.name, count(gg.steam_appid) AS games
                               FROM Genre ge LEFT JOIN GameGenre gg ON gg.genre_id = ge.genre_id
                               GROUP BY ge.genre_id, ge.name ORDER BY ge.name""")
        # genre tags for the cards on this page only
        tags = {row["steam_appid"]: row["names"] for row in fetch(cur, """
            SELECT gg.steam_appid, array_agg(ge.name ORDER BY ge.name) AS names
            FROM GameGenre gg JOIN Genre ge ON ge.genre_id = gg.genre_id
            WHERE gg.steam_appid = ANY(%s) GROUP BY gg.steam_appid""", ([x["steam_appid"] for x in games],))}
        if not filters and page == 1:  # front page: two featured rows above the full catalog
            spotlight = [
                ("Critically acclaimed", "Highest critic scores in the catalog", url_for("catalog", sort="score"),
                 fetch(cur, f"""SELECT g.*, {CARD_PRICE}
                               FROM Game g LEFT JOIN v_latest_price p
                                    ON p.steam_appid = g.steam_appid AND p.currency = 'USD'
                               LEFT JOIN Store st ON st.store_id = p.store_id {STEAM_JOIN}
                               WHERE g.critic_score IS NOT NULL AND NOT g.coming_soon AND NOT g.is_adult
                                 AND NOT g.delisted
                               ORDER BY g.critic_score DESC, g.recommendations DESC NULLS LAST, g.title
                               LIMIT 10""")),
                ("Deals on popular games", "Biggest USD discounts at any store, on games with 1,000+ recommendations",
                 url_for("catalog", sort="discount", discounted=1),
                 fetch(cur, f"""SELECT g.*, {CARD_PRICE}
                               FROM v_latest_price p JOIN Game g ON g.steam_appid = p.steam_appid
                               JOIN Store st ON st.store_id = p.store_id {STEAM_JOIN}
                               WHERE p.currency = 'USD' AND p.discount_pct > 0 AND NOT g.coming_soon
                                 AND NOT g.is_adult AND NOT g.delisted AND g.recommendations >= 1000
                               ORDER BY p.discount_pct DESC, g.recommendations DESC, g.title LIMIT 10""")),
            ]
    if not games and page > 1:  # past the last page, e.g. after narrowing a search
        return redirect(url_for("catalog", **filters))
    total = games[0]["total"] if games else 0
    return render_template("catalog.html", games=games, genres=genres, tags=tags, sorts=SORTS, sort=sort,
                           page=page, total=total, pages=-(-total // PAGE_SIZE), filters=filters,
                           spotlight=spotlight, suggestions=suggestions, sql=sent)


@app.route("/api/suggest")
def suggest():
    """Live search suggestions for the header search box (JSON)."""
    q = request.args.get("q", "").strip().replace("\x00", "")[:100]
    words = query_words(q)
    if not words:
        return jsonify([])
    params = {"q": q, "first": words[0]}
    with transaction() as cur:
        rows = fetch(cur, f"""SELECT g.steam_appid, g.title, g.release_date, g.coming_soon, g.header_image,
                                     g.delisted
                              FROM Game g {POPULARITY_JOIN}
                              WHERE NOT g.is_adult AND {" AND ".join(title_matches(words, params))}
                              ORDER BY {SORTS["relevance"][1]} LIMIT 6""", params)
        fuzzy = not rows
        if fuzzy:  # nothing contains the words: offer the closest titles instead
            rows = similar_titles(cur, q, adult=False)
    return jsonify([{"title": r["title"], "url": url_for("game", appid=r["steam_appid"]),
                     "image": cover_url(r), "fuzzy": fuzzy,
                     "release": release_label(r) + (" · No longer sold" if r.get("delisted") else "")}
                    for r in rows])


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
        latest = fetch(cur, """SELECT p.*, st.name AS store_name FROM v_latest_price p
                               JOIN Store st ON st.store_id = p.store_id
                               WHERE p.steam_appid = %s ORDER BY p.currency""", (appid,))
        offers = fetch(cur, """SELECT p.*, st.name AS store_name FROM v_store_price p
                               JOIN Store st ON st.store_id = p.store_id
                               WHERE p.steam_appid = %s AND p.currency = 'USD'
                               ORDER BY p.sale_price, p.store_id""", (appid,))
        history = fetch(cur, """SELECT p.*, st.name AS store_name FROM PriceSnapshot p
                                JOIN Store st ON st.store_id = p.store_id
                                WHERE p.steam_appid = %s
                                ORDER BY p.currency, p.observed_at DESC NULLS LAST, st.name, p.price_id DESC""",
                          (appid,))
        stores = g.user and g.user["account_role"] == "admin" and fetch(cur, "SELECT * FROM Store ORDER BY name")
        # the version sold now, if this one was unlisted; and the unlisted versions this one replaced
        replacement = fetch(cur, """SELECT g.*, p.sale_price, p.currency, st.name AS store_name FROM Game g
                                    LEFT JOIN v_latest_price p ON p.steam_appid = g.steam_appid AND p.currency = 'USD'
                                    LEFT JOIN Store st ON st.store_id = p.store_id
                                    WHERE g.steam_appid = %s""", (found[0]["replaced_by"],))
        replaces = fetch(cur, "SELECT steam_appid, title, recommendations FROM Game WHERE replaced_by = %s "
                              "ORDER BY title", (appid,))
        rating = fetch(cur, "SELECT * FROM v_game_rating WHERE steam_appid = %s", (appid,))
        steam = fetch(cur, "SELECT * FROM v_steam_score WHERE steam_appid = %s", (appid,))
        steam_reviews = fetch(cur, """SELECT * FROM SteamReview WHERE steam_appid = %s
                                      ORDER BY voted_up DESC, votes_up DESC, review_id""", (appid,))
        reviews = fetch(cur, """SELECT r.*, u.name FROM Review r JOIN "User" u ON u.user_id = r.user_id
                                WHERE r.steam_appid = %s ORDER BY r.created_at DESC, r.review_id DESC""", (appid,))
        updates = fetch(cur, """SELECT gu.*, u.name AS author FROM GameUpdate gu
                                JOIN "User" u ON u.user_id = gu.user_id
                                WHERE gu.steam_appid = %s ORDER BY gu.published_at DESC NULLS LAST""", (appid,))
        watch = uid and fetch(cur, "SELECT * FROM WatchlistEntry WHERE user_id = %s AND steam_appid = %s",
                              (uid, appid))
    return render_template("game.html", game=found[0], genres=genres, companies=companies,
                           latest=latest, offers=offers, history=history, stores=stores or [],
                           replacement=replacement[0] if replacement else None, replaces=replaces, rating=rating[0] if rating else None,
                           steam=steam[0] if steam else None, steam_reviews=steam_reviews,
                           reviews=reviews, updates=updates, watch=watch[0] if watch else None,
                           mine=next((r for r in reviews if r["user_id"] == uid), None))


# --- watchlist ---
@app.route("/watchlist")
@login_required
def watchlist():
    met = request.args.get("met") == "1"
    with transaction() as cur:
        rows = fetch(cur, f"""SELECT w.*, g.title, g.coming_soon, g.release_date, g.header_image,
       g.delisted, g.replaced_by, rep.title AS replacement_title,
       p.sale_price, p.list_price, p.store_url, p.store_id, st.name AS store_name,
       COALESCE(w.target_currency, 'USD') AS price_currency, p.observed_at,
       p.sale_price <= w.target_price AS meets_target
FROM WatchlistEntry w
JOIN Game g ON g.steam_appid = w.steam_appid
LEFT JOIN v_latest_price p ON p.steam_appid = w.steam_appid
     AND p.currency = COALESCE(w.target_currency, 'USD')
LEFT JOIN Store st ON st.store_id = p.store_id
LEFT JOIN Game rep ON rep.steam_appid = g.replaced_by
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
    if request.form.get("next") == "game":
        return back_to_game(appid)
    return redirect(url_for("watchlist"))


# --- reviews ---
@app.route("/game/<int:appid>/review", methods=["POST"])
@login_required
def save_review(appid):
    rating = whole("rating", "Rating")
    if rating is None:
        raise BadInput("Choose a rating from 1 to 5.")
    write("""INSERT INTO Review (user_id, steam_appid, rating, review_text, created_at)
             VALUES (%s, %s, %s, %s, now())
             ON CONFLICT (user_id, steam_appid) DO UPDATE
             SET rating = EXCLUDED.rating, review_text = EXCLUDED.review_text, edited_at = now()""",
          (g.user["user_id"], appid, rating, text("review_text")), "Review saved")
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
            return redirect(safe_next(request.args.get("next")) or url_for("catalog"))
        flash("Wrong email or password.", "err")
    return render_template("auth.html", register=False)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("catalog"))


@app.route("/admin/sql", methods=["POST"])
@admin_required
def toggle_sql():
    session["show_sql"] = not session.get("show_sql")
    return redirect(safe_next(request.form.get("next")) or url_for("catalog"))


@app.route("/account")
@login_required
def account():
    with transaction() as cur:
        cur.execute("""SELECT (SELECT count(*) FROM WatchlistEntry WHERE user_id = %(u)s) AS watching,
                              (SELECT count(*) FROM Review WHERE user_id = %(u)s) AS reviews,
                              (SELECT created_at FROM "User" WHERE user_id = %(u)s) AS joined""",
                    {"u": g.user["user_id"]})
        stats = cur.fetchone()
    return render_template("account.html", stats=stats)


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
# Each insight is one SQL query; the page draws it as a simple chart with a table view.
INSIGHT_SQL = {
    "stores": """SELECT st.name AS store, count(*) AS games, round(avg(p.discount_pct)) AS avg_discount_pct
FROM v_latest_price p
JOIN Store st ON st.store_id = p.store_id
WHERE p.currency = 'USD'
  AND p.steam_appid IN (SELECT steam_appid FROM v_store_price
                        WHERE currency = 'USD' GROUP BY steam_appid HAVING count(*) >= 2)
GROUP BY st.store_id, st.name
ORDER BY games DESC, store""",
    "savings": """SELECT g.steam_appid, g.title, st.name AS best_store, steam.sale_price AS steam_price,
       best.sale_price AS best_price, steam.sale_price - best.sale_price AS saving
FROM v_latest_price best
JOIN v_store_price steam ON steam.steam_appid = best.steam_appid
     AND steam.currency = best.currency AND steam.store_id = 1
JOIN Game g ON g.steam_appid = best.steam_appid
JOIN Store st ON st.store_id = best.store_id
WHERE best.currency = 'USD' AND best.sale_price < steam.sale_price AND NOT g.is_adult
ORDER BY saving DESC, g.title
LIMIT 8""",
    "discounts": """SELECT g.steam_appid, g.title, st.name AS store, p.list_price, p.sale_price, p.discount_pct
FROM v_latest_price p
JOIN Game g ON g.steam_appid = p.steam_appid
JOIN Store st ON st.store_id = p.store_id
WHERE p.currency = 'USD' AND p.discount_pct > 0
  AND NOT g.is_adult AND NOT g.delisted AND g.recommendations >= 5000
ORDER BY p.discount_pct DESC, g.recommendations DESC
LIMIT 10""",
    "status": """SELECT CASE
           WHEN NOT coming_soon THEN 'Released'
           WHEN release_date > current_date THEN 'Coming soon, date announced'
           WHEN release_date IS NOT NULL THEN 'Coming soon, planned date has passed'
           ELSE 'Coming soon, date to be announced' END AS status,
       count(*) AS games
FROM Game
GROUP BY status
ORDER BY games DESC""",
    "years": """SELECT EXTRACT(YEAR FROM release_date)::int AS year, count(*) AS games,
       round(avg(critic_score), 1) AS avg_critic_score
FROM Game
WHERE NOT coming_soon AND release_date >= date '2000-01-01'
GROUP BY year
ORDER BY year""",
    "genres": """SELECT ge.genre_id, ge.name AS genre, count(*) AS games,
       round(avg(g.critic_score), 1) AS avg_critic_score,
       count(*) FILTER (WHERE g.is_free_to_play) AS free_to_play
FROM Genre ge
JOIN GameGenre gg ON gg.genre_id = ge.genre_id
JOIN Game g ON g.steam_appid = gg.steam_appid
GROUP BY ge.genre_id, ge.name
ORDER BY games DESC, genre
LIMIT 12""",
    "companies": """SELECT c.name AS company, count(DISTINCT gc.steam_appid) AS games,
       count(*) FILTER (WHERE gc.company_role = 'developer') AS developer_credits,
       count(*) FILTER (WHERE gc.company_role = 'publisher') AS publisher_credits
FROM Company c
JOIN GameCompany gc ON gc.company_id = c.company_id
GROUP BY c.company_id, c.name
ORDER BY games DESC, company
LIMIT 12""",
    "popular": """SELECT steam_appid, title, recommendations, critic_score,
       EXTRACT(YEAR FROM release_date)::int AS year
FROM Game
WHERE recommendations IS NOT NULL AND NOT is_adult
ORDER BY recommendations DESC
LIMIT 10""",
    "ratings": """SELECT rating, count(*) AS reviews
FROM Review
GROUP BY rating
ORDER BY rating DESC""",
}


def plural(n, word):
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def share(part, whole):
    """A percentage for display: '95%', or '<1%' for a small non-zero part."""
    if not whole:
        return "0%"
    pct = 100 * part / whole
    return "<1%" if 0 < pct < 1 else f"{round(pct)}%"


def bar_rows(rows, value, label, href=None, display=None, tip=None, unit=""):
    """Rows for a ranked bar chart: bar width relative to the largest value. unit follows the
    value in the tooltip ("75 games")."""
    top = max((float(r[value] or 0) for r in rows), default=0)
    return [{"label": label(r), "value": r[value], "width": 100 * float(r[value] or 0) / top if top else 0,
             "display": display(r) if display else f"{r[value]:,}", "href": href(r) if href else None,
             "tip": tip(r) if tip else "", "unit": unit} for r in rows]


@app.route("/insights")
def insights():
    with transaction() as cur:
        cur.execute("""SELECT (SELECT count(*) FROM Game) AS games,
       (SELECT count(*) FROM Game WHERE coming_soon) AS upcoming,
       (SELECT count(*) FROM Company) AS companies,
       (SELECT count(*) FROM v_latest_price) AS prices,
       (SELECT count(*) FROM Store) AS stores,
       (SELECT count(*) FROM Review) AS reviews,
       (SELECT round(avg(rating), 2) FROM Review) AS avg_rating""")
        totals = cur.fetchone()
        data = {key: fetch(cur, sql) for key, sql in INSIGHT_SQL.items()}
    money = lambda v: money_text(v, "USD")
    charts = []

    # 1. stores
    rows = data["stores"]
    compared = sum(r["games"] for r in rows)
    steam = next((r["games"] for r in rows if r["store"] == "Steam"), 0)
    charts.append({
        "id": "stores", "group": "Prices and deals", "title": "Which store has the best price?",
        "how": f"For the {compared:,} games sold at two or more stores: how often each store is the cheapest.",
        "takeaway": (f"Steam is cheapest for {plural(steam, 'game')} ({share(steam, compared)}); "
                     f"another store beats it for the other {compared - steam:,}.") if compared else "",
        "kind": "bars", "rows": bar_rows(rows, "games", lambda r: r["store"],
                                        tip=lambda r: f"Average discount there: {r['avg_discount_pct']}%",
                                        unit=" games"),
        "table": rows, "sql": INSIGHT_SQL["stores"]})

    # 2. savings compared with Steam (dumbbell: Steam price and best price on one scale)
    rows = data["savings"]
    top = max((float(r["steam_price"]) for r in rows), default=0)
    charts.append({
        "id": "savings", "group": "Prices and deals", "title": "Where you save the most compared with Steam",
        "how": "Each line runs from the best price at another store (●) to the Steam price (○); "
               "the longer the line, the bigger the saving.",
        "takeaway": (f"{rows[0]['title']} is {money(rows[0]['saving'])} cheaper at {rows[0]['best_store']} "
                     f"than on Steam.") if rows else "",
        "kind": "dumbbell", "max": money(top),
        "rows": [{"label": r["title"], "href": url_for("game", appid=r["steam_appid"]),
                  "best": 100 * float(r["best_price"]) / top, "steam": 100 * float(r["steam_price"]) / top,
                  "display": f"−{money(r['saving'])}",
                  "tip": f"{money(r['best_price'])} at {r['best_store']} · {money(r['steam_price'])} on Steam"}
                 for r in rows],
        "table": rows, "sql": INSIGHT_SQL["savings"]})

    # 3. discounts on popular games
    rows = data["discounts"]
    charts.append({
        "id": "discounts", "group": "Prices and deals", "title": "Biggest discounts on popular games",
        "how": "Current discount at the cheapest store, for games with at least 5,000 recommendations.",
        "takeaway": (f"{rows[0]['title']} is {rows[0]['discount_pct']}% off at {rows[0]['store']} "
                     f"({money(rows[0]['sale_price'])} instead of {money(rows[0]['list_price'])}).") if rows else "",
        "kind": "bars", "rows": bar_rows(rows, "discount_pct", lambda r: r["title"],
                                        href=lambda r: url_for("game", appid=r["steam_appid"]),
                                        display=lambda r: f"{r['discount_pct']}%",
                                        tip=lambda r: f"{money(r['sale_price'])} at {r['store']}, "
                                                      f"normally {money(r['list_price'])}", unit=" off"),
        "table": rows, "sql": INSIGHT_SQL["discounts"]})

    # 4. release status (one whole split into released and coming soon)
    rows = data["status"]
    released = sum(r["games"] for r in rows if r["status"] == "Released")
    upcoming = sum(r["games"] for r in rows if r["status"] != "Released")
    whole = released + upcoming
    charts.append({
        "id": "status", "group": "The catalog", "title": "How much of the catalog is out already?",
        "how": "Every game in the catalog, split by whether it was released when the data was collected.",
        "takeaway": f"{share(released, whole)} of the {whole:,} games are released; "
                    f"{upcoming:,} are still coming soon.",
        "kind": "segments",
        "parts": [{"label": "Released", "value": released, "share": share(released, whole),
                   "width": 100 * released / whole if whole else 0, "href": url_for("catalog", status="released"),
                   "slot": 1},
                  {"label": "Coming soon", "value": upcoming, "share": share(upcoming, whole),
                   "width": 100 * upcoming / whole if whole else 0,
                   "href": url_for("catalog", status="upcoming", sort="upcoming"), "slot": 2}],
        "details": [r for r in rows if r["status"] != "Released"],
        "table": rows, "sql": INSIGHT_SQL["status"]})

    # 5. releases per year (columns)
    rows = data["years"]
    peak = max(rows, key=lambda r: r["games"]) if rows else None
    top = peak["games"] if peak else 0
    charts.append({
        "id": "years", "group": "The catalog", "title": "Releases per year",
        "how": "Released games in the catalog by release year, since 2000 (2025 only up to September, when the "
               "data was collected). Click a column to see that year's games.",
        "takeaway": f"{peak['year']} has the most games ({peak['games']:,})." if peak else "",
        "kind": "columns", "max": top,
        "rows": [{"label": str(r["year"]), "value": r["games"], "height": 100 * r["games"] / top if top else 0,
                  "href": url_for("catalog", year=r["year"], sort="popular"),
                  "tip": f"Average critic score {r['avg_critic_score']}" if r["avg_critic_score"] else "",
                  "peak": r is peak, "tick": r["year"] % 5 == 0} for r in rows],
        "table": rows, "sql": INSIGHT_SQL["years"]})

    # 6. genres
    rows = data["genres"]
    charts.append({
        "id": "genres", "group": "The catalog", "title": "Most common genres",
        "how": "Number of games in each genre (a game can have several). Click a genre to browse it.",
        "takeaway": f"{rows[0]['genre']} is the biggest genre, with {plural(rows[0]['games'], 'game')}." if rows else "",
        "kind": "bars", "rows": bar_rows(rows, "games", lambda r: r["genre"],
                                        href=lambda r: url_for("catalog", genre=r["genre_id"]),
                                        tip=lambda r: (f"Average critic score {r['avg_critic_score']} · " if r["avg_critic_score"] else "")
                                                      + f"{r['free_to_play']:,} free to play", unit=" games"),
        "table": rows, "sql": INSIGHT_SQL["genres"]})

    # 7. companies
    rows = data["companies"]
    charts.append({
        "id": "companies", "group": "The catalog", "title": "Companies with the most games",
        "how": "Games each company developed or published. Click a company to see its games.",
        "takeaway": f"{rows[0]['company']} is credited on {plural(rows[0]['games'], 'game')}." if rows else "",
        "kind": "bars", "rows": bar_rows(rows, "games", lambda r: r["company"],
                                        href=lambda r: url_for("catalog", company=r["company"]),
                                        tip=lambda r: f"Developer on {r['developer_credits']:,}, "
                                                      f"publisher on {r['publisher_credits']:,}", unit=" games"),
        "table": rows, "sql": INSIGHT_SQL["companies"]})

    # 8. most recommended
    rows = data["popular"]
    charts.append({
        "id": "popular", "group": "Players", "title": "Most recommended games",
        "how": "Steam recommendations: how many players recommended the game on Steam.",
        "takeaway": f"{rows[0]['title']} leads with {rows[0]['recommendations']:,} recommendations." if rows else "",
        "kind": "bars", "rows": bar_rows(rows, "recommendations", lambda r: r["title"],
                                        href=lambda r: url_for("game", appid=r["steam_appid"]),
                                        display=lambda r: compact(r["recommendations"]),
                                        tip=lambda r: ", ".join(x for x in (
                                            f"released {r['year']}" if r["year"] else "",
                                            f"critic score {r['critic_score']}" if r["critic_score"] else "") if x),
                                        unit=" recommendations"),
        "table": rows, "sql": INSIGHT_SQL["popular"]})

    # 9. community ratings
    rows = data["ratings"]
    reviews = sum(r["reviews"] for r in rows)
    charts.append({
        "id": "ratings", "group": "Players", "title": "How our users rate games",
        "how": "All reviews written on Games Tracker, by star rating.",
        "takeaway": f"{plural(reviews, 'review')}, averaging {totals['avg_rating']} stars." if reviews else "",
        "kind": "bars", "rows": bar_rows(rows, "reviews", lambda r: "★" * r["rating"] + "☆" * (5 - r["rating"]),
                                        tip=lambda r: f"{share(r['reviews'], reviews)} of reviews", unit=" reviews"),
        "table": rows, "sql": INSIGHT_SQL["ratings"]})

    return render_template("insights.html", charts=charts, totals=totals)


# --- administration ---
def game_fields():
    title, release, coming_soon = text("title"), day("release_date"), "coming_soon" in request.form
    if not title:
        raise BadInput("Enter a title.")
    if release and release > date.today() and not coming_soon:
        raise BadInput("That release date is in the future. Tick “Coming soon” for a game "
                       "that is not out yet.")
    replaced_by = whole("replaced_by", "Replaced by")
    delisted = "delisted" in request.form or replaced_by is not None  # a replaced game is not sold any more
    return (title, release, "is_free_to_play" in request.form, whole("critic_score", "Critic score"),
            coming_soon, delisted, replaced_by)


@app.route("/admin/game/new", methods=["GET", "POST"])
@app.route("/admin/game/<int:appid>/edit", methods=["GET", "POST"])
@admin_required
def game_form(appid=None):
    if request.method == "POST":
        try:
            fields = game_fields()
            if appid is None:
                new_id = text("steam_appid") or ""
                if not (new_id.isascii() and new_id.isdigit() and 0 < int(new_id) < 2**31):
                    raise BadInput("Steam app ID must be a positive whole number.")
        except BadInput as e:  # keep what the administrator typed
            flash(str(e), "err")
            return render_template("game_form.html", appid=appid, form=request.form)
        if appid is None:
            if write("""INSERT INTO Game (title, release_date, is_free_to_play, critic_score, coming_soon,
                                          delisted, replaced_by, steam_appid, imported_at)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, now())""", (*fields, int(new_id)), "Game added"):
                return back_to_game(int(new_id))
        elif write("""UPDATE Game SET title = %s, release_date = %s, is_free_to_play = %s, critic_score = %s,
                                      coming_soon = %s, delisted = %s, replaced_by = %s
                      WHERE steam_appid = %s""", (*fields, appid), "Game updated"):
            return back_to_game(appid)
        return render_template("game_form.html", appid=appid, form=request.form)
    form = {}
    if appid is not None:
        with transaction() as cur:
            cur.execute("SELECT * FROM Game WHERE steam_appid = %s", (appid,))
            form = cur.fetchone() or abort(404)
    return render_template("game_form.html", appid=appid, form=form)


# Catalog data that belongs to a game and goes with it. Reviews and watchlist entries belong
# to users, so their foreign keys still block the delete.
GAME_PARTS = ("GameGenre", "GameCompany", "PriceSnapshot", "GameUpdate", "SteamReview", "SteamReviewSummary")


@app.route("/admin/game/<int:appid>/delete", methods=["POST"])
@admin_required
def delete_game(appid):
    removed, sent = {}, []
    try:
        with transaction() as cur:  # all or nothing: a blocked delete keeps every row
            for table in GAME_PARTS:
                cur.execute(f"DELETE FROM {table} WHERE steam_appid = %s", (appid,))
                removed[table] = cur.rowcount
            cur.execute("DELETE FROM Game WHERE steam_appid = %s", (appid,))
            deleted = cur.rowcount
            sent.append(cur.query.decode())
    except psycopg2.Error as e:
        hint = (" Users still have reviews or watchlist entries for this game."
                if e.pgcode == psycopg2.errorcodes.FOREIGN_KEY_VIOLATION else "")
        flash(f"The database rejected this change: {e.diag.message_primary or 'database error'}.{hint} "
              "Nothing was deleted.", "err")
        return back_to_game(appid)
    if not deleted:
        flash("Nothing changed: no matching row.", "err")
        return back_to_game(appid)
    also = ", ".join(f"{rows_word(n)} from {t}" for t, n in removed.items() if n)
    flash(f"Game deleted ({rows_word(deleted)}){'; also removed ' + also if also else ''}", "ok")
    if showing_sql():
        flash(sent[0], "sql")
    return redirect(url_for("catalog"))


@app.route("/admin/game/<int:appid>/price", methods=["POST"])
@admin_required
def add_price(appid):
    url = text("store_url")
    if url and not url.startswith("https://"):
        raise BadInput("The store link must start with https://")
    write("""INSERT INTO PriceSnapshot (steam_appid, currency, list_price, sale_price, source,
                                        imported_at, observed_at, store_id, store_url)
             VALUES (%s, %s, %s, %s, %s, now(), %s, COALESCE(%s, 1), %s)""",
          (appid, (text("currency") or "").upper() or None, money("list_price"), money("sale_price"),
           text("source"), day("observed_at"), whole("store_id", "Store"), url), "Price observation added")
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
