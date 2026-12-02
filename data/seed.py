"""Create and seed the demo SQLite database: a small digital music store.

Run directly (``python data/seed.py [path]``) or call
``create_database()`` / ``ensure_database()`` from code.
"""
from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

SCHEMA_SQL = """
CREATE TABLE genres (
    genre_id   INTEGER PRIMARY KEY,
    name       TEXT NOT NULL UNIQUE
);

CREATE TABLE artists (
    artist_id  INTEGER PRIMARY KEY,
    name       TEXT NOT NULL
);

CREATE TABLE albums (
    album_id   INTEGER PRIMARY KEY,
    title      TEXT NOT NULL,
    artist_id  INTEGER NOT NULL REFERENCES artists (artist_id)
);

CREATE TABLE tracks (
    track_id     INTEGER PRIMARY KEY,
    name         TEXT NOT NULL,
    album_id     INTEGER NOT NULL REFERENCES albums (album_id),
    genre_id     INTEGER NOT NULL REFERENCES genres (genre_id),
    composer     TEXT,
    milliseconds INTEGER NOT NULL,
    unit_price   REAL NOT NULL
);

CREATE TABLE employees (
    employee_id INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    title       TEXT NOT NULL,
    hire_date   TEXT NOT NULL
);

CREATE TABLE customers (
    customer_id    INTEGER PRIMARY KEY,
    name           TEXT NOT NULL,
    city           TEXT NOT NULL,
    country        TEXT NOT NULL,
    email          TEXT NOT NULL UNIQUE,
    support_rep_id INTEGER REFERENCES employees (employee_id)
);

CREATE TABLE invoices (
    invoice_id   INTEGER PRIMARY KEY,
    customer_id  INTEGER NOT NULL REFERENCES customers (customer_id),
    invoice_date TEXT NOT NULL,
    billing_city TEXT NOT NULL,
    total        REAL NOT NULL DEFAULT 0
);

CREATE TABLE invoice_items (
    invoice_item_id INTEGER PRIMARY KEY,
    invoice_id      INTEGER NOT NULL REFERENCES invoices (invoice_id),
    track_id        INTEGER NOT NULL REFERENCES tracks (track_id),
    quantity        INTEGER NOT NULL,
    unit_price      REAL NOT NULL
);

CREATE INDEX idx_tracks_album     ON tracks (album_id);
CREATE INDEX idx_tracks_genre     ON tracks (genre_id);
CREATE INDEX idx_invoices_customer ON invoices (customer_id);
CREATE INDEX idx_items_invoice    ON invoice_items (invoice_id);
"""

ARTISTS = [
    "The Midnight Owls", "Aurora Signal", "Velvet Static", "Copper Harbor",
    "Neon Meridian", "Glass River", "The Hollow Coast", "Solar Drift",
    "Echo Park Rangers", "Fable and Stone", "Northbound Ghosts", "Cassette Sunrise",
    "The Quiet Machines", "Lantern Fields", "Fever Dream Radio", "Salt and Cedar",
    "Paper Anchors", "Gravity's Pet", "Marble Season", "Dust Choir Union",
    "The Late Reply", "Orbit Motel", "Winter Arithmetic", "Blue Hour Revival",
]

ALBUM_TITLES = [
    "Northern Lights", "Echo Chamber", "Slow Parade", "Paper Cities",
    "Amber Routes", "Static Bloom", "Winter Arithmetic", "The Blue Hour",
    "Glasswork", "Signal Fires", "Low Tide", "Electric Prairie",
    "Cassette Mythology", "Velvet Winter", "Maps for Sleepwalkers", "Copper Lungs",
    "Radio Silence", "Feral Gardens", "Neon Cathedral", "Salt Air",
    "After the Flood", "Minor Astronomy", "Hollow Season", "The Quiet Loud",
    "Runaway Statistic", "Ghost Wires", "Dust Choir", "Anodyne",
    "Deep Fields", "Mercury Girls",
]

GENRES = [
    "Rock", "Jazz", "Metal", "Pop", "Blues",
    "Hip Hop", "Classical", "Electronic", "Folk", "R&B",
]

FIRST_NAMES = [
    "Ava", "Liam", "Noah", "Emma", "Olivia", "Mia", "Lucas", "Elena",
    "Mateo", "Sofia", "Ethan", "Isla", "Hugo", "Nora", "Leo", "Maya",
]

LAST_NAMES = [
    "Marchetti", "Okafor", "Tanaka", "Silva", "Novak", "Kowalski", "Dubois",
    "Garcia", "Kim", "Rossi", "Weber", "Costa", "Nilsson", "Petit", "Haddad",
    "Moreau",
]

LOCATIONS = [
    ("Berlin", "Germany"), ("Paris", "France"), ("Tokyo", "Japan"),
    ("Sao Paulo", "Brazil"), ("Lisbon", "Portugal"), ("Oslo", "Norway"),
    ("Toronto", "Canada"), ("Seoul", "South Korea"), ("Madrid", "Spain"),
    ("Dublin", "Ireland"), ("Amsterdam", "Netherlands"), ("Prague", "Czechia"),
]

TRACK_ADJECTIVES = [
    "Golden", "Silent", "Electric", "Paper", "Velvet", "Broken", "Northern",
    "Restless", "Amber", "Feral", "Neon", "Hollow", "Silver", "Midnight",
    "Careless", "Static", "Wild", "Gentle", "Crooked", "Distant",
]

TRACK_NOUNS = [
    "Hours", "Machines", "Weather", "Anchors", "Arithmetic", "Parade", "Bloom",
    "Harbor", "Signal", "Fires", "Lungs", "Cathedral", "Season", "Wires",
    "Choir", "Gardens", "Statues", "Fever", "Letters", "Maps",
]

SALES_SUPPORT_NAMES = [
    "Jonas Lindqvist", "Amara Diallo", "Tomas Vega", "Ingrid Bauer", "Yuki Sato",
]


def create_database(path: str | Path) -> Path:
    """(Re)create and seed the demo database at ``path``. Deterministic output."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()

    rng = random.Random(42)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA_SQL)

    # ---- dimension tables -------------------------------------------------
    conn.executemany("INSERT INTO genres (name) VALUES (?)", [(g,) for g in GENRES])
    conn.executemany("INSERT INTO artists (name) VALUES (?)", [(a,) for a in ARTISTS])

    albums: list[tuple] = []
    titles = ALBUM_TITLES * 3
    rng.shuffle(titles)
    album_id = 1
    for artist_id in range(1, len(ARTISTS) + 1):
        for _ in range(rng.randint(1, 4)):
            albums.append((album_id, titles.pop(), artist_id))
            album_id += 1

    combos = [(adj, noun) for adj in TRACK_ADJECTIVES for noun in TRACK_NOUNS]
    rng.shuffle(combos)
    tracks: list[tuple] = []
    track_id = 1
    for aid, _, _ in albums:
        for _ in range(rng.randint(8, 14)):
            if combos:
                adj, noun = combos.pop()
            else:
                adj, noun = rng.choice(TRACK_ADJECTIVES), rng.choice(TRACK_NOUNS)
            milliseconds = rng.randrange(120_000, 420_000, 1_000)
            unit_price = rng.choice([0.99, 1.29, 1.99])
            composer = None if rng.random() < 0.4 else rng.choice(ARTISTS)
            genre_id = rng.randint(1, len(GENRES))
            tracks.append((track_id, f"{adj} {noun}", aid, genre_id, composer, milliseconds, unit_price))
            track_id += 1

    employees = [
        (1, "Miriam Aoki", "General Manager", "2019-03-04"),
        (2, "Daniel Reyes", "Sales Manager", "2019-08-12"),
        (3, "Priya Nair", "IT Manager", "2020-01-20"),
    ]
    for offset, name in enumerate(SALES_SUPPORT_NAMES):
        hire = date(2020, 6, 1) + timedelta(days=rng.randint(0, 730))
        employees.append((4 + offset, name, "Sales Support Agent", hire.isoformat()))

    # ---- customers ----------------------------------------------------------
    customers: list[tuple] = []
    customer_cities: dict[int, str] = {}
    for cid in range(1, 41):
        first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
        city, country = rng.choice(LOCATIONS)
        email = f"{first}.{last}{cid}".lower().replace(" ", "") + "@example.com"
        support_rep_id = rng.randint(4, 3 + len(SALES_SUPPORT_NAMES))
        customers.append((cid, f"{first} {last}", city, country, email, support_rep_id))
        customer_cities[cid] = city

    # ---- invoices and line items ---------------------------------------------
    invoices: list[tuple] = []
    invoice_id = 1
    start = date(2023, 1, 1)
    for cid in range(1, 41):
        for _ in range(rng.randint(1, 7)):
            invoice_date = start + timedelta(days=rng.randint(0, 1030))
            invoices.append((invoice_id, cid, invoice_date.isoformat(), customer_cities[cid], 0.0))
            invoice_id += 1

    invoice_items: list[tuple] = []
    item_id = 1
    for inv_id, _, _, _, _ in invoices:
        for _ in range(rng.randint(1, 6)):
            track = rng.choice(tracks)
            quantity = rng.randint(1, 2)
            invoice_items.append((item_id, inv_id, track[0], quantity, track[6]))
            item_id += 1

    conn.executemany(
        "INSERT INTO albums (album_id, title, artist_id) VALUES (?, ?, ?)", albums
    )
    conn.executemany(
        "INSERT INTO tracks (track_id, name, album_id, genre_id, composer, milliseconds, unit_price) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        tracks,
    )
    conn.executemany(
        "INSERT INTO employees (employee_id, name, title, hire_date) VALUES (?, ?, ?, ?)",
        employees,
    )
    conn.executemany(
        "INSERT INTO customers (customer_id, name, city, country, email, support_rep_id) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        customers,
    )
    conn.executemany(
        "INSERT INTO invoices (invoice_id, customer_id, invoice_date, billing_city, total) "
        "VALUES (?, ?, ?, ?, ?)",
        invoices,
    )
    conn.executemany(
        "INSERT INTO invoice_items (invoice_item_id, invoice_id, track_id, quantity, unit_price) "
        "VALUES (?, ?, ?, ?, ?)",
        invoice_items,
    )

    conn.execute(
        "UPDATE invoices SET total = ROUND(("
        "  SELECT COALESCE(SUM(quantity * unit_price), 0)"
        "  FROM invoice_items WHERE invoice_id = invoices.invoice_id"
        "), 2)"
    )
    conn.commit()
    conn.close()
    return path


def ensure_database(path: str | Path) -> bool:
    """Seed the database if it does not exist yet. Returns True when created."""
    path = Path(path)
    if path.exists():
        return False
    create_database(path)
    return True


if __name__ == "__main__":
    import sys

    target = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).resolve().parent / "store.db"
    )
    create_database(target)
    print(f"Seeded database at {target}")
