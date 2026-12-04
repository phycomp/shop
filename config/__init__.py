"""Configuration for 虔城宗教信徒商城.

原 ``config.py`` 已封裝為 ``config/`` 套件。既有用法維持不變：

    from config import PORT, DB_PATH, PROHIBITED_KEYWORDS
    from config import Settings, init_db, get_db_session   # 給設計稿 app.py 使用

注意：``BASE_DIR`` 改為專案根目錄（往上兩層），以維持原 config.py 的路徑語意。
"""

import os

# 簡單 .env 載入（不覆蓋既有環境變數）
try:
    _env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if os.path.exists(_env_path):
        with open(_env_path, encoding="utf-8") as _f:
            for _line in _f:
                _line = _line.strip()
                if not _line or _line.startswith("#") or "=" not in _line:
                    continue
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip())
except Exception:
    pass

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.environ.get("DB_PATH", os.path.join(DATA_DIR, "mall.db"))
TEMPLATE_PATH = os.path.join(BASE_DIR, "templates")
STATIC_PATH = os.path.join(BASE_DIR, "static")

PORT = int(os.environ.get("PORT", "8888"))
APP_ENV = os.environ.get("APP_ENV", "development")
DEBUG = os.environ.get("DEBUG", "1" if APP_ENV == "development" else "0") == "1"
COOKIE_SECRET = os.environ.get("COOKIE_SECRET", "")
if not COOKIE_SECRET:
    if not DEBUG:
        raise RuntimeError("生產模式必須設定 COOKIE_SECRET 環境變數（不得使用預設值）")
    COOKIE_SECRET = "dev-only-insecure-secret-change-me"

# Internal currency
TCOIN_PER_REVIEW = 10
TCOIN_TRUSTED_THRESHOLD = 100

# Faith levels
FAITH_LEVELS = ["none", "seeker", "devotee", "clergy"]

# Compliance keywords (simplified AI heuristic)
PROHIBITED_KEYWORDS = [
    "毒品",
    "武器",
    "槍",
    "賭博",
    "詐騙",
    "色情",
    "違法",
    "禁藥",
    "drug",
    "weapon",
    "gun",
    "gambling",
    "scam",
]
RESTRICTED_CATEGORIES = ["medical", "finance", "religious_artifact"]

# Payment providers
PAYMENT_PROVIDERS = ["mock", "stripe", "linepay", "ecpay"]
DEFAULT_PAYMENT = "mock"

# Social API endpoints (mock)
SOCIAL_PLATFORMS = ["line", "whatsapp", "facebook", "instagram"]

# 管理員：DB 的 users.is_admin 或此名單（逗號分隔）二者其一
ADMIN_USERNAMES = {
    name.strip()
    for name in os.environ.get("ADMIN_USERNAMES", "").split(",")
    if name.strip()
}

# 本地 LLM（Ollama /api/chat 或 OpenAI 相容 /v1/chat/completions）
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434")
LLM_MODEL = os.environ.get("LLM_MODEL", "llama3:8b")
LLM_TIMEOUT_SEC = float(os.environ.get("LLM_TIMEOUT_SEC", "120"))
# auto：base URL 結尾為 /v1 時用 OpenAI 相容格式，其餘用 Ollama 格式
LLM_API_STYLE = os.environ.get("LLM_API_STYLE", "auto").strip().lower()
LLM_MAX_TOKENS = int(os.environ.get("LLM_MAX_TOKENS", "256"))

# 金流（金鑰一律由環境變數提供，不得寫入程式碼或 repo）
STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "")

# PayPal
PAYPAL_CLIENT_ID = os.environ.get("PAYPAL_CLIENT_ID", "")
PAYPAL_CLIENT_SECRET = os.environ.get("PAYPAL_CLIENT_SECRET", "")
PAYPAL_MODE = os.environ.get("PAYPAL_MODE", "sandbox")  # sandbox | live
LINEPAY_CHANNEL_ID = os.environ.get("LINEPAY_CHANNEL_ID", "")
LINEPAY_CHANNEL_SECRET = os.environ.get("LINEPAY_CHANNEL_SECRET", "")
ECPAY_MERCHANT_ID = os.environ.get("ECPAY_MERCHANT_ID", "")
ECPAY_HASH_KEY = os.environ.get("ECPAY_HASH_KEY", "")
ECPAY_HASH_IV = os.environ.get("ECPAY_HASH_IV", "")

# 盈利規劃假設（無官方來源者標為假說，需以實際數據驗證）
PLATFORM_FEE_RATE = float(os.environ.get("PLATFORM_FEE_RATE", "0.05"))
PAYMENT_FEE_RATE = float(os.environ.get("PAYMENT_FEE_RATE", "0.029"))
FIXED_COST_MONTHLY = float(os.environ.get("FIXED_COST_MONTHLY", "0"))

# 由子模組提供（設計稿 app.py 的 import 契約）
from .settings import Settings


def __getattr__(name):
    """延遲載入 database，避免過早綁定 DB_PATH。

    tests/test_basic.py 會在 ``import config`` 後覆寫 ``config.DB_PATH``，
    若此處急切 import database → models.db，測試會用到錯誤的 DB。
    """
    if name in ("init_db", "get_db_session"):
        from . import database

        return getattr(database, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "BASE_DIR",
    "DATA_DIR",
    "DB_PATH",
    "TEMPLATE_PATH",
    "STATIC_PATH",
    "PORT",
    "DEBUG",
    "COOKIE_SECRET",
    "TCOIN_PER_REVIEW",
    "TCOIN_TRUSTED_THRESHOLD",
    "FAITH_LEVELS",
    "PROHIBITED_KEYWORDS",
    "RESTRICTED_CATEGORIES",
    "PAYMENT_PROVIDERS",
    "DEFAULT_PAYMENT",
    "SOCIAL_PLATFORMS",
    "Settings",
    "init_db",
    "get_db_session",
    "LLM_BASE_URL",
    "LLM_MODEL",
    "LLM_TIMEOUT_SEC",
    "LLM_API_STYLE",
    "LLM_MAX_TOKENS",
]
