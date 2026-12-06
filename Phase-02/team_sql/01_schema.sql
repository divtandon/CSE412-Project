CREATE TABLE Game (
    steam_appid INTEGER PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    release_date DATE,
    is_free_to_play BOOLEAN NOT NULL,
    critic_score INTEGER,
    imported_at TIMESTAMP NOT NULL,
    CHECK (
        critic_score IS NULL
        OR (critic_score >= 0 AND critic_score <= 100)
    )
);

CREATE TABLE Company (
    company_id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL
);

CREATE TABLE Genre (
    genre_id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE "User" (
    user_id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    account_role VARCHAR(10) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    CHECK (account_role IN ('user', 'admin'))
);

CREATE TABLE GameCompany (
    steam_appid INTEGER NOT NULL,
    company_id INTEGER NOT NULL,
    company_role VARCHAR(20) NOT NULL,

    PRIMARY KEY (steam_appid, company_id, company_role),

    FOREIGN KEY (steam_appid)
        REFERENCES Game(steam_appid),

    FOREIGN KEY (company_id)
        REFERENCES Company(company_id),

    CHECK (company_role IN ('developer', 'publisher'))
);

CREATE TABLE GameGenre (
    steam_appid INTEGER NOT NULL,
    genre_id INTEGER NOT NULL,

    PRIMARY KEY (steam_appid, genre_id),

    FOREIGN KEY (steam_appid)
        REFERENCES Game(steam_appid),

    FOREIGN KEY (genre_id)
        REFERENCES Genre(genre_id)
);

CREATE TABLE WatchlistEntry (
    user_id INTEGER NOT NULL,
    steam_appid INTEGER NOT NULL,
    added_at TIMESTAMP NOT NULL,
    notes TEXT,
    target_price DECIMAL(10,2),
    target_currency CHAR(3),

    PRIMARY KEY (user_id, steam_appid),

    FOREIGN KEY (user_id)
        REFERENCES "User"(user_id)
        ON DELETE CASCADE,

    FOREIGN KEY (steam_appid)
        REFERENCES Game(steam_appid),

    CHECK (target_price IS NULL OR target_price >= 0),

    CHECK (
        (target_price IS NULL AND target_currency IS NULL)
        OR
        (target_price IS NOT NULL AND target_currency IS NOT NULL)
    )
);

CREATE TABLE Review (
    review_id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    steam_appid INTEGER NOT NULL,
    rating INTEGER NOT NULL,
    review_text TEXT,
    created_at TIMESTAMP NOT NULL,
    edited_at TIMESTAMP,

    FOREIGN KEY (user_id)
        REFERENCES "User"(user_id)
        ON DELETE CASCADE,

    FOREIGN KEY (steam_appid)
        REFERENCES Game(steam_appid),

    UNIQUE (user_id, steam_appid),

    CHECK (rating >= 1 AND rating <= 5),

    CHECK (
        edited_at IS NULL
        OR edited_at >= created_at
    )
);

CREATE TABLE PriceSnapshot (
    price_id SERIAL PRIMARY KEY,
    steam_appid INTEGER NOT NULL,
    currency CHAR(3) NOT NULL,
    list_price DECIMAL(10,2) NOT NULL,
    sale_price DECIMAL(10,2) NOT NULL,
    source VARCHAR(255) NOT NULL,
    imported_at TIMESTAMP NOT NULL,
    observed_at TIMESTAMP,

    FOREIGN KEY (steam_appid)
        REFERENCES Game(steam_appid),

    CHECK (list_price >= 0),
    CHECK (sale_price >= 0),
    CHECK (sale_price <= list_price)
);

CREATE TABLE GameUpdate (
    update_id SERIAL PRIMARY KEY,
    steam_appid INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    title VARCHAR(255) NOT NULL,
    summary TEXT,
    published_at TIMESTAMP,
    source_url TEXT,

    FOREIGN KEY (steam_appid)
        REFERENCES Game(steam_appid),

    FOREIGN KEY (user_id)
        REFERENCES "User"(user_id)
);
