"""Database 相容層：提供設計稿 app.py 所需的 ``init_db`` / ``get_db_session``。

底層仍使用專案既有的 ``models.db``（SQLite）。此層只做介面适配，不另建 DB 實作。
"""

import os
from contextlib import contextmanager

from models.db import get_conn, init_db as _init_db

_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_PATH = os.environ.get("DB_PATH", os.path.join(_BASE_DIR, "data", "mall.db"))


class _Engine:
    """SQLite 存的輕量 engine shim，供 ``app.settings`` 傳遞。"""

    def __init__(self, path: str):
        self.path = path

    def __repr__(self) -> str:
        return f"<SQLiteEngine path={self.path!r}>"


def _path_from_url(database_url: str | None) -> str | None:
    if not database_url:
        return None
    if database_url.startswith("sqlite:///"):
        return database_url[len("sqlite:///") :]
    # 非 SQLite URL 不在相容層支援範圍，回退到預設路徑
    return None


def migrate_3d_columns(db_path=None):
    """冪等 migration：為 products 補上 3D 模型欄位（缺才 ALTER TABLE）。"""
    import sqlite3

    path = db_path or _DEFAULT_PATH
    conn = sqlite3.connect(path)
    try:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(products)")}
        wanted = [
            ("model_url", "TEXT DEFAULT ''"),
            ("model_format", "TEXT DEFAULT ''"),
        ]
        for col, ddl in wanted:
            if col not in cols:
                conn.execute(f"ALTER TABLE products ADD COLUMN {col} {ddl}")
        conn.commit()
    finally:
        conn.close()


def init_db(database_url=None):
    """初始化資料表並回傳 engine shim。"""
    path = _path_from_url(database_url) or _DEFAULT_PATH
    # models.db 在 import 時已從 config.DB_PATH 固定路徑；
    # 若傳入不同 SQLite 路徑，以環境變數覆寫後才會生效（需重啟程序）。
    _init_db()
    migrate_3d_columns(path)
    return _Engine(path)


@contextmanager
def get_db_session(engine=None):
    """回傳 sqlite3.Connection 作為 session（autocommit 由 callers 處理）。"""
    conn = get_conn()
    try:
        yield conn
    finally:
        conn.close()
