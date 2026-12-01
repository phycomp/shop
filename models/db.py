"""Database layer (SQLite) for the mall."""

import sqlite3
import threading
from contextlib import contextmanager

from config import DB_PATH

_lock = threading.RLock()


def get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def transaction():
    conn = get_conn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    import os

    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_conn()
    c = conn.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        email TEXT,
        faith_level TEXT DEFAULT 'none',
        faith_verified INTEGER DEFAULT 0,
        tcoin_balance INTEGER DEFAULT 0,
        is_trusted_merchant INTEGER DEFAULT 0,
        referral_code TEXT UNIQUE,
        referred_by INTEGER,
        created_at TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        seller_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        description TEXT,
        category TEXT,
        product_type TEXT DEFAULT 'product',  -- product | service
        price REAL NOT NULL,
        stock INTEGER DEFAULT 0,
        faith_discount REAL DEFAULT 0.0,     -- percent discount for faithful
        compliance_status TEXT DEFAULT 'pending',  -- pending|approved|rejected
        compliance_note TEXT,
        is_active INTEGER DEFAULT 0,
        image_url TEXT,
        model_url TEXT,
        model_format TEXT,
        created_at TEXT DEFAULT (datetime('now')),
        FOREIGN KEY (seller_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        buyer_id INTEGER NOT NULL,
        total REAL NOT NULL,
        status TEXT DEFAULT 'pending',  -- pending|paid|shipped|completed|cancelled|refunded
        payment_provider TEXT,
        payment_ref TEXT,
        created_at TEXT DEFAULT (datetime('now')),
        FOREIGN KEY (buyer_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        qty INTEGER NOT NULL,
        unit_price REAL NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    );

    CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        buyer_id INTEGER NOT NULL,
        seller_id INTEGER NOT NULL,
        rating INTEGER NOT NULL,
        comment TEXT,
        created_at TEXT DEFAULT (datetime('now')),
        FOREIGN KEY (order_id) REFERENCES orders(id)
    );

    CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER,
        user_id INTEGER,
        action TEXT NOT NULL,
        amount REAL,
        detail TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        actor_id INTEGER,
        entity_type TEXT,
        entity_id INTEGER,
        action TEXT NOT NULL,
        before_state TEXT,
        after_state TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS referrals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        referrer_id INTEGER NOT NULL,
        referred_id INTEGER NOT NULL,
        reward_tcoin INTEGER DEFAULT 0,
        created_at TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS travel_spots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        spot_type TEXT,  -- temple|scenic|restaurant_veg
        description TEXT,
        lat REAL,
        lng REAL,
        address TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS itineraries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT,
        spot_ids TEXT,  -- comma separated
        created_at TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS social_posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER,
        platform TEXT,
        status TEXT DEFAULT 'queued',
        payload TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS cart (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        qty INTEGER DEFAULT 1,
        UNIQUE(user_id, product_id)
    );
    """)
    conn.commit()
    _ensure_columns()
    conn.close()


def _ensure_columns():
    """為既有 DB 補上新增欄位（SQLite 不支援 IF NOT EXISTS for ADD COLUMN）。"""
    conn = get_conn()
    c = conn.cursor()
    wanted = [
        ("orders", "platform_fee", "REAL DEFAULT 0"),
        ("orders", "payment_status", "TEXT DEFAULT 'none'"),
        ("orders", "payment_ref", "TEXT DEFAULT ''"),
        ("order_items", "cost", "REAL DEFAULT 0"),
        ("products", "ai_score", "REAL DEFAULT 0"),
        ("products", "ai_note", "TEXT DEFAULT ''"),
        ("products", "source", "TEXT DEFAULT 'manual'"),
        ("products", "model_url", "TEXT DEFAULT ''"),
        ("products", "model_format", "TEXT DEFAULT ''"),
        ("users", "is_admin", "INTEGER DEFAULT 0"),
    ]
    for table, column, ddl in wanted:
        cols = {r[1] for r in c.execute(f"PRAGMA table_info({table})")}
        if column not in cols:
            c.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
    conn.commit()
    conn.close()


def row_to_dict(row):
    if row is None:
        return None
    return dict(row)
