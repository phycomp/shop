"""Review model helpers."""

from models.db import get_conn, row_to_dict


def create_review(order_id, product_id, buyer_id, seller_id, rating, comment):
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO reviews (order_id,product_id,buyer_id,seller_id,rating,comment) VALUES (?,?,?,?,?,?)",
        (order_id, product_id, buyer_id, seller_id, rating, comment),
    )
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return rid


def list_reviews(product_id=None, seller_id=None):
    conn = get_conn()
    q = "SELECT r.*, u.username as buyer_name FROM reviews r JOIN users u ON r.buyer_id=u.id WHERE 1=1"
    args = []
    if product_id:
        q += " AND r.product_id=?"
        args.append(product_id)
    if seller_id:
        q += " AND r.seller_id=?"
        args.append(seller_id)
    rows = conn.execute(q + " ORDER BY r.created_at DESC", args).fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]


def seller_avg_rating(seller_id):
    conn = get_conn()
    row = conn.execute(
        "SELECT AVG(rating) as avg, COUNT(*) as n FROM reviews WHERE seller_id=?",
        (seller_id,),
    ).fetchone()
    conn.close()
    return row_to_dict(row)
