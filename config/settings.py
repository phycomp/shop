"""Settings 相容層：提供設計稿 app.py 所需的 ``Settings`` 介面。

設計稿（app_設計稿.py）使用 ``Settings(env=...)`` 並讀取
COOKIE_SECRET / DEBUG / DATABASE_URL / ENV / ENABLE_AI / BLOCKCHAIN_RPC /
ENABLE_BLOCKCHAIN。此模組不依賴 tornado，可單獨測試。
"""

import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "data", "mall.db")


class Settings:
    """以環境變數為主的輕量設定物件。"""

    def __init__(self, env: str = "development"):
        self.ENV = env
        is_dev = env == "development"
        self.DEBUG = os.environ.get("DEBUG", "1" if is_dev else "0") == "1"
        self.PORT = int(os.environ.get("PORT", "8888"))
        self.COOKIE_SECRET = os.environ.get(
            "COOKIE_SECRET", "qiancheng-mall-secret-change-me"
        )

        url = os.environ.get("DATABASE_URL", "")
        db_path = os.environ.get("DB_PATH", DEFAULT_DB_PATH)
        self.DATABASE_URL = url or "sqlite:///" + db_path

        self.ENABLE_AI = os.environ.get("ENABLE_AI", "1") == "1"
        self.ENABLE_BLOCKCHAIN = os.environ.get("ENABLE_BLOCKCHAIN", "0") == "1"
        self.BLOCKCHAIN_RPC = os.environ.get("BLOCKCHAIN_RPC", "http://127.0.0.1:8545")

    def __repr__(self) -> str:
        return f"<Settings env={self.ENV!r} db={self.DATABASE_URL!r}>"
