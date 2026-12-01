"""Product model helpers."""

from models.db import get_conn, row_to_dict


def create_product(
    seller_id,
    title,
    description,
    category,
    product_type,
    price,
    stock,
    faith_discount=0.0,
    image_url=None,
    model_url="",
    model_format="",
):
    conn = get_conn()
    cur = conn.execute(
        """INSERT INTO products (seller_id,title,description,category,product_type,price,stock,faith_discount,image_url,model_url,model_format)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (
            seller_id,
            title,
            description,
            category,
            product_type,
            price,
            stock,
            faith_discount,
            image_url,
            model_url,
            model_format,
        ),
    )
    conn.commit()
    pid = cur.lastrowid
    conn.close()
    return pid


def get_product(pid):
    conn = get_conn()
    row = conn.execute(
        "SELECT p.*, u.username as seller_name FROM products p LEFT JOIN users u ON p.seller_id=u.id WHERE p.id=?",
        (pid,),
    ).fetchone()
    conn.close()
    return row_to_dict(row)


def list_products(active_only=True, category=None, seller_id=None, product_type=None):
    conn = get_conn()
    q = "SELECT p.*, u.username as seller_name FROM products p LEFT JOIN users u ON p.seller_id=u.id WHERE 1=1"
    args = []
    if active_only:
        q += " AND p.is_active=1"
    if category:
        q += " AND p.category=?"
        args.append(category)
    if seller_id:
        q += " AND p.seller_id=?"
        args.append(seller_id)
    if product_type:
        q += " AND p.product_type=?"
        args.append(product_type)
    rows = conn.execute(q + " ORDER BY p.created_at DESC", args).fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]


def update_product(pid, **fields):
    if not fields:
        return
    conn = get_conn()
    sets = ", ".join(f"{k}=?" for k in fields)
    vals = list(fields.values()) + [pid]
    conn.execute(f"UPDATE products SET {sets} WHERE id=?", vals)
    conn.commit()
    conn.close()


def set_compliance(pid, status, note=""):
    update_product(
        pid,
        compliance_status=status,
        compliance_note=note,
        is_active=1 if status == "approved" else 0,
    )
