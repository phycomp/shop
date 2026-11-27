"""Order model helpers."""

from models.db import get_conn, row_to_dict


def create_order(buyer_id, items, payment_provider="mock"):
    # items: list of (product_id, qty, unit_price)
    conn = get_conn()
    total = sum(q * p for (_, q, p) in items)
    cur = conn.execute(
        "INSERT INTO orders (buyer_id, total, payment_provider) VALUES (?,?,?)",
        (buyer_id, total, payment_provider),
    )
    oid = cur.lastrowid
    for pid, q, price in items:
        conn.execute(
            "INSERT INTO order_items (order_id, product_id, qty, unit_price) VALUES (?,?,?,?)",
            (oid, pid, q, price),
        )
        conn.execute("UPDATE products SET stock = stock - ? WHERE id=?", (q, pid))
    conn.commit()
    conn.close()
    return oid, total


def get_order(oid):
    conn = get_conn()
    order = conn.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
    items = conn.execute(
        "SELECT oi.*, p.title, p.seller_id FROM order_items oi JOIN products p ON oi.product_id=p.id WHERE oi.order_id=?",
        (oid,),
    ).fetchall()
    conn.close()
    o = row_to_dict(order)
    if o:
        o["items"] = [row_to_dict(i) for i in items]
    return o


def list_orders(user_id=None, role="buyer"):
    conn = get_conn()
    if role == "buyer":
        rows = conn.execute(
            "SELECT * FROM orders WHERE buyer_id=? ORDER BY created_at DESC", (user_id,)
        ).fetchall()
    else:
        rows = conn.execute(
            """SELECT DISTINCT o.* FROM orders o JOIN order_items oi ON o.id=oi.order_id
            JOIN products p ON oi.product_id=p.id WHERE p.seller_id=? ORDER BY o.created_at DESC""",
            (user_id,),
        ).fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]


def update_order_status(oid, status, payment_ref=None):
    conn = get_conn()
    if payment_ref:
        conn.execute(
            "UPDATE orders SET status=?, payment_ref=? WHERE id=?",
            (status, payment_ref, oid),
        )
    else:
        conn.execute("UPDATE orders SET status=? WHERE id=?", (status, oid))
    conn.commit()
    conn.close()


def restore_stock(oid):
    """付款或下單失敗時回補庫存。"""
    conn = get_conn()
    rows = conn.execute(
        "SELECT product_id, qty FROM order_items WHERE order_id=?", (oid,)
    ).fetchall()
    for r in rows:
        conn.execute(
            "UPDATE products SET stock = stock + ? WHERE id=?",
            (r["qty"], r["product_id"]),
        )
    conn.commit()
    conn.close()


ALLOWED_TRANSITIONS = {
    "pending": {"paid", "cancelled"},
    "awaiting_payment": {"paid", "cancelled"},
    "paid": {"shipped", "refunded", "cancelled"},
    "shipped": {"completed", "refunded"},
    "completed": set(),
    "cancelled": set(),
    "refunded": set(),
}


def can_transition(current, target):
    return target in ALLOWED_TRANSITIONS.get(current, set())


def order_parties(oid):
    """回傳訂單買方、賣方與狀態，供所有權與狀態機檢查。"""
    conn = get_conn()
    o = conn.execute(
        "SELECT buyer_id, status FROM orders WHERE id=?", (oid,)
    ).fetchone()
    if not o:
        conn.close()
        return None
    sellers = conn.execute(
        """SELECT DISTINCT p.seller_id FROM order_items oi
           JOIN products p ON p.id=oi.product_id WHERE oi.order_id=?""",
        (oid,),
    ).fetchall()
    conn.close()
    return {
        "buyer_id": o["buyer_id"],
        "status": o["status"],
        "seller_ids": [r["seller_id"] for r in sellers],
    }


def set_payment(oid, status, ref=None):
    conn = get_conn()
    if ref is not None:
        conn.execute(
            "UPDATE orders SET payment_status=?, payment_ref=? WHERE id=?",
            (status, ref, oid),
        )
    else:
        conn.execute("UPDATE orders SET payment_status=? WHERE id=?", (status, oid))
    conn.commit()
    conn.close()
