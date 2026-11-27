"""AI compliance checker for product listings."""

from config import PROHIBITED_KEYWORDS, RESTRICTED_CATEGORIES


def check_text(text):
    text = (text or "").lower()
    hits = [k for k in PROHIBITED_KEYWORDS if k.lower() in text]
    return hits


def review_product(product):
    """Return (status, note)."""
    title = product.get("title", "")
    desc = product.get("description", "")
    cat = product.get("category", "")
    combined = f"{title} {desc}"
    hits = check_text(combined)
    if hits:
        return "rejected", f"偵測到違規關鍵字: {', '.join(hits)}"
    if cat in RESTRICTED_CATEGORIES:
        return "pending", "受限類別，需人工複審"
    # price sanity
    try:
        if float(product.get("price", 0)) <= 0:
            return "rejected", "價格必須大於 0"
    except (TypeError, ValueError):
        return "rejected", "價格格式錯誤"
    if not product.get("title"):
        return "rejected", "缺少商品名稱"
    return "approved", "AI 自動審核通過"
