"""新產品自動更新至商城：批次同步、合規複審、社群廣播。

資料來源可為 JSON API 或本機檔案；同一標題視為同一商品（更新而非重複建立）。
"""

from models.db import get_conn
from models.product import (
    create_product,
    get_product,
    list_products,
    set_compliance,
    update_product,
)
from models.transaction import log_audit
from services import llm
from services.compliance import review_product
from services.social_api import broadcast_product

REQUIRED = ("title", "price")


def _find_by_title(title, source=None):
    for p in list_products(active_only=False):
        if p["title"].strip().lower() == str(title).strip().lower():
            if source is None or (p.get("source") or "manual") == source:
                return p
    return None


def _set_ai(pid, score, note):
    conn = get_conn()
    conn.execute(
        "UPDATE products SET ai_score=?, ai_note=? WHERE id=?",
        (float(score), str(note)[:200], int(pid)),
    )
    conn.commit()
    conn.close()


def _normalize(item):
    return {
        "title": str(item.get("title", "")).strip(),
        "description": str(item.get("description", "") or ""),
        "category": str(item.get("category", "general") or "general"),
        "product_type": str(item.get("product_type", "product") or "product"),
        "price": float(item.get("price", 0) or 0),
        "stock": int(item.get("stock", 0) or 0),
        "faith_discount": float(item.get("faith_discount", 0) or 0),
        "image_url": str(item.get("image_url", "") or ""),
        "source": str(item.get("source", "import") or "import"),
    }


async def sync_items(items, use_llm=True, auto_broadcast=True, audit_user_id=None):
    """回傳統計與逐項結果。單項失敗不中斷整批。"""
    if not isinstance(items, list):
        raise ValueError("items 必須是陣列")

    out = {"total": len(items), "created": 0, "updated": 0, "failed": 0, "items": []}

    for raw in items:
        try:
            f = _normalize(raw)
            if not f["title"] or f["price"] <= 0:
                raise ValueError("title 不可為空且 price 必須大於 0")

            existing = _find_by_title(f["title"], f["source"])
            status, note = review_product(f)
            score = 0.5

            if use_llm:
                verdict = await llm.review_product(f)
                if verdict.get("ok"):
                    status = verdict["status"]
                    score = verdict["score"]
                    note = f"{note}；LLM：{verdict['reason']}".strip("；")

            source = f.pop("source")
            if existing:
                pid = existing["id"]
                update_product(pid, **f)
                conn = get_conn()
                conn.execute("UPDATE products SET source=? WHERE id=?", (source, pid))
                conn.commit()
                conn.close()
                action = "updated"
                out["updated"] += 1
            else:
                pid = create_product(
                    audit_user_id or 1,
                    f["title"],
                    f["description"],
                    f["category"],
                    f["product_type"],
                    f["price"],
                    f["stock"],
                    f["faith_discount"],
                    f["image_url"],
                )
                conn = get_conn()
                conn.execute("UPDATE products SET source=? WHERE id=?", (source, pid))
                conn.commit()
                conn.close()
                action = "created"
                out["created"] += 1

            set_compliance(pid, status, note)
            _set_ai(pid, score, note)
            get_product(pid)

            broadcast = False
            if auto_broadcast and status == "approved":
                broadcast_product(get_product(pid))
                broadcast = True

            if audit_user_id:
                log_audit(
                    audit_user_id,
                    "product",
                    pid,
                    f"sync_{action}",
                    None,
                    {"status": status, "score": score},
                )

            out["items"].append(
                {
                    "id": pid,
                    "title": f["title"],
                    "action": action,
                    "status": status,
                    "score": score,
                    "broadcast": broadcast,
                }
            )
        except Exception as exc:
            out["failed"] += 1
            out["items"].append(
                {
                    "title": str(raw.get("title", "")) if isinstance(raw, dict) else "",
                    "error": str(exc),
                }
            )
    return out
