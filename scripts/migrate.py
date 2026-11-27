"""Placeholder migration runner for qiancheng-mall.

Applies SQL files under migrations/ in lexical order, tracking applied
versions in a ``schema_migrations`` table. Idempotent and safe to re-run.
"""

import glob
import os
import sqlite3
import sys

DB_PATH = os.environ.get("DB_PATH", os.path.join("data", "mall.db"))
MIGRATIONS_DIR = os.path.join(os.path.dirname(__file__), "..", "migrations")


def main():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT DEFAULT (datetime('now')))"
    )
    conn.commit()

    applied = {r[0] for r in conn.execute("SELECT version FROM schema_migrations")}
    files = sorted(glob.glob(os.path.join(MIGRATIONS_DIR, "*.sql")))
    for path in files:
        version = os.path.basename(path)
        if version in applied:
            print(f"skip {version} (already applied)")
            continue
        with open(path, "r", encoding="utf-8") as f:
            sql = f.read()
        try:
            conn.executescript(sql)
            conn.execute(
                "INSERT INTO schema_migrations(version) VALUES (?)", (version,)
            )
            conn.commit()
            print(f"applied {version}")
        except Exception as exc:
            conn.rollback()
            print(f"FAILED {version}: {exc}", file=sys.stderr)
            raise
    conn.close()
    print("migrations done")


if __name__ == "__main__":
    main()
