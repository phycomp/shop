"""Social platform API integration (mock connectors)."""

import json
from models.db import get_conn


PLATFORMS = ["line", "whatsapp", "facebook", "instagram"]


def queue_post(product_id, platform, payload):
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO social_posts (product_id, platform, payload, status) VALUES (?,?,?,?)",
        (product_id, platform, json.dumps(payload), "queued"),
    )
    conn.commit()
    sid = cur.lastrowid
    conn.close()
    return sid


def broadcast_product(product):
    results = []
    for p in PLATFORMS:
        payload = {
            "title": product["title"],
            "price": product["price"],
            "url": f"/product/{product['id']}",
            "image": product.get("image_url"),
        }
        sid = queue_post(product["id"], p, payload)
        results.append({"platform": p, "post_id": sid, "status": "queued"})
    return results


def list_posts():
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM social_posts ORDER BY created_at DESC LIMIT 50"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
