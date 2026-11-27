"""Cart handlers."""

import tornado.web
from handlers.base import BaseHandler
from models.db import get_conn


class CartHandler(BaseHandler):
    @tornado.web.authenticated
    def get(self):
        conn = get_conn()
        rows = conn.execute(
            """SELECT c.*, p.title, p.price, p.faith_discount, p.image_url, p.seller_id
            FROM cart c JOIN products p ON c.product_id=p.id WHERE c.user_id=?""",
            (self.current_user["id"],),
        ).fetchall()
        conn.close()
        items = [dict(r) for r in rows]
        total = 0
        for it in items:
            price = it["price"]
            if self.is_faithful and it.get("faith_discount"):
                price = price * (1 - it["faith_discount"] / 100.0)
            it["effective_price"] = price
            total += price * it["qty"]
        self.render_page("cart.html", items=items, total=total)


class AddToCartHandler(BaseHandler):
    @tornado.web.authenticated
    def post(self, pid):
        qty = int(self.get_argument("qty", "1"))
        conn = get_conn()
        conn.execute(
            "INSERT INTO cart (user_id, product_id, qty) VALUES (?,?,?) ON CONFLICT(user_id, product_id) DO UPDATE SET qty=qty+?",
            (self.current_user["id"], int(pid), qty, qty),
        )
        conn.commit()
        conn.close()
        self.add_flash("已加入購物車", "success")
        self.redirect("/cart")


class RemoveFromCartHandler(BaseHandler):
    @tornado.web.authenticated
    def post(self, pid):
        conn = get_conn()
        conn.execute(
            "DELETE FROM cart WHERE user_id=? AND product_id=?",
            (self.current_user["id"], int(pid)),
        )
        conn.commit()
        conn.close()
        self.redirect("/cart")
