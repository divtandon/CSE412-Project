"""Build the CSV files that expand the Games Tracker catalog (loaded by database/expand_catalog.sql).

Phase 02 loaded a random sample of 5,000 games, so most well-known games were missing. This adds
every game in the full Steam Dataset 2025 that has a Steam recommendation count (popular,
released games), and adds cover art, descriptions, popularity and an adult-content flag to all
games, including the original 5,000.

Inputs (not stored in the repository because of their size):
  steam_csv  the extracted csv package of Steam Dataset 2025 (steam_dataset_2025_csv_package_v1.zip,
             https://doi.org/10.5281/zenodo.17266922, CC BY 4.0)
  raw_json   Phase-02/data/raw/games.json.gz (the Phase 02 sample, collected 2025-08-31)

Usage, from the Phase-03 folder:
  python -I scripts/expand_catalog.py <steam_csv folder> ../Phase-02/data/raw/games.json.gz database/expansion
"""
import csv
import gzip
import json
import os
import re
import sys
from collections import Counter

csv.field_size_limit(10**9)
steam_csv, raw_json, out = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(out, exist_ok=True)
COLLECTED = "2025-09-29"  # last update in the full dataset; later dates are planned release dates
ADULT_DESCRIPTORS = {3, 4}  # Steam content descriptors: adult-only sexual content, frequent nudity/sexual content
ADULT_GENRES = {"Sexual Content", "Nudity"}

# The full dataset stores genre names in the language Steam answered in. Our Genre table is English.
GENRE_NAMES = {
    "Adventure": "Aventură Eventyr Petualangan Abenteuer Avventura Пригоди Aventura Macera Aventure Äventyr "
                 "Przygodowe 冒險 アドベンチャー Приключенческие_игры Dobrodružné 冒险",
    "Massively Multiplayer": "Многопользовательские_игры MMO Multijogador_Massivo Masivně_multiplayerové "
                             "Devasa_Çok_Oyunculu Multigiocatore_di_massa Multijugador_masivo",
    "Indie": "Nezávislé インディー Bağımsız_Yapımcı 獨立製作 独立 Indépendant Інді Независими Niezależne Инди",
    "Strategy": "Strategie Stratégie Estratégia ストラテジー Stratégia Strategické 策略 Strateji Strategi "
                "Стратегии Стратегії Strategia Estrategia",
    "Action": "Acțiune アクション Azione Aksiyon Akcja Ação 动作 Acción Экшены Бойовики Aksi 動作 Actie Akció",
    "Early Access": "Acesso_Antecipado",
    "Simulation": "Simulaatio Simuladores Szimuláció Simulação Симулятори Simulatoare Симуляторы 模拟 Simulatie "
                  "Simülasyon Симулатори Simulering Simulasi Simulátory Simuleringar Simulationen Simulazione "
                  "Symulacje",
    "Free To Play": "Бесплатные Gratis_at_spille Gratuitos_para_Jogar 免费开玩 Free_to_Play Gratis_te_spelen "
                    "Gratis_att_spela مجانية",
    "Casual": "Basit_Eğlence Kasual Rekreacyjne 休閒 Неангажиращи カジュアル Gelegenheitsspiele Passatempo Fritid",
    "RPG": "Rollespill Rollenspiel Rol Рольові_ігри Ролевые_игры 角色扮演 RYO",
    "Sports": "Sport Esportes Spor 体育 Sportowe Sportovní Deportes Спорт",
    "Racing": "Гонки Corrida Corse Rennspiele Перегони 竞速",
    "Education": "Bildung",
    "Game Development": "Spieleentwicklung",
    "Web Publishing": "Web-Publishing",
}
TRANSLATE = {word.replace("_", " "): english for english, words in GENRE_NAMES.items() for word in words.split()}


def rows(name):
    with open(os.path.join(steam_csv, name), encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def writer(name, header):
    f = open(os.path.join(out, name), "w", encoding="utf-8", newline="")
    w = csv.writer(f)
    w.writerow(header)
    return w


def number(value):
    return float(value) if value not in ("", None) else None


# --- the Phase 02 sample: these games are already in the database ---
sample = {}
for r in json.load(gzip.open(raw_json, "rt", encoding="utf-8"))["games"]:
    d = r["app_details"].get("data")
    if d and d.get("type") == "game":
        sample[d["steam_appid"]] = d

# --- the full dataset ---
english = {}
for g in rows("genres.csv"):
    english[g["id"]] = TRANSLATE.get(g["name"].strip(), g["name"].strip())
genres_of = {}
for g in rows("application_genres.csv"):
    genres_of.setdefault(int(g["appid"]), set()).add(english[g["genre_id"]])

apps = {}
for a in rows("applications.csv"):
    if a["type"] == "game":
        apps[int(a["appid"])] = a

popular = {appid for appid, a in apps.items() if (number(a["recommendations_total"]) or 0) > 0}
new = sorted(popular - sample.keys())
keep = set(new) | sample.keys()
stats = Counter()

# New games (columns of Game).
w = writer("new_game.csv", ["steam_appid", "title", "release_date", "is_free_to_play", "critic_score", "coming_soon"])
for appid in new:
    a = apps[appid]
    title = a["name"].strip()[:255]
    if not title:
        stats["skipped, no title"] += 1
        keep.discard(appid)
        continue
    released = a["release_date"].strip()
    if released[:4] > "2100":  # 9998-12-31 is Steam's placeholder for "to be announced"
        released = ""
    # Every new game has Steam recommendations, so it was playable when collected; a missing date
    # (e.g. Counter-Strike 2) means the date is unknown, not that the game is unreleased.
    coming_soon = bool(released) and released > COLLECTED
    stats["coming soon" if coming_soon else "released"] += 1
    score = number(a["metacritic_score"])
    w.writerow([appid, title, released, "t" if a["is_free"] == "True" else "f",
                int(score) if score else "", "t" if coming_soon else "f"])

# Cover art, description, popularity and adult flag for every game we keep.
w = writer("game_extra.csv", ["steam_appid", "header_image", "short_description", "recommendations", "is_adult"])
for appid in sorted(keep):
    a, s = apps.get(appid), sample.get(appid)
    if s:  # Phase 02 games: use the same snapshot they were loaded from
        image, about = s.get("header_image"), s.get("short_description")
        descriptors = set((s.get("content_descriptors") or {}).get("ids") or [])
        adult = bool(descriptors & ADULT_DESCRIPTORS)
    else:
        image, about = a["header_image"], a["short_description"]
        adult = bool(genres_of.get(appid, set()) & ADULT_GENRES)
    recs = number(a["recommendations_total"]) if a else None
    if recs is None and s:
        recs = (s.get("recommendations") or {}).get("total")
    image = image if image and image.startswith("https://") else ""
    stats["adult"] += adult
    w.writerow([appid, image, (about or "").strip(), int(recs) if recs else "", "t" if adult else "f"])

# Genres, developers and publishers of the new games.
w = writer("new_game_genre.csv", ["steam_appid", "genre_name"])
for appid in new:
    if appid in keep:
        for name in sorted(genres_of.get(appid, ())):
            w.writerow([appid, name])
for role, table, link in (("developer", "developers.csv", "application_developers.csv"),
                          ("publisher", "publishers.csv", "application_publishers.csv")):
    names = {c["id"]: c["name"].strip()[:255] for c in rows(table)}
    w = writer(f"new_game_{role}.csv", ["steam_appid", "company_name"])
    seen = set()
    for c in rows(link):
        appid, name = int(c["appid"]), names.get(c[f"{role}_id"], "")
        if appid in keep and appid not in sample and name and (appid, name) not in seen:
            seen.add((appid, name))
            w.writerow([appid, name])

# A second price observation (September 2025) for every kept game with a price.
w = writer("price_sep2025.csv", ["steam_appid", "currency", "list_price", "sale_price", "observed_at"])
for appid in sorted(keep):
    a = apps.get(appid)
    if not a or not a["mat_final_price"]:
        continue
    initial, final, currency = number(a["mat_initial_price"]), number(a["mat_final_price"]), a["mat_currency"]
    if not re.fullmatch(r"[A-Z]{3}", currency or "") or initial is None or final is None or final > initial:
        stats["price skipped"] += 1
        continue
    stats["prices"] += 1
    w.writerow([appid, currency, f"{initial / 100:.2f}", f"{final / 100:.2f}", a["updated_at"]])

print(f"sample games {len(sample)}, new games {len(new)}, total {len(keep)}", dict(stats))
