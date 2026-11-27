"""Order handlers."""

import tornado.web
from handlers.base import BaseHandler
from models.order import (
    create_order,
    get_order,
    list_orders,
    can_transition,
    order_parties,
    restore_stock,
    set_payment,
    update_order_status,
)
from models.db import get_conn
from services.payment import charge
from models.transaction import log_transaction, log_audit
from services.tcoin import reward_review
from models.review import create_review


class CheckoutHandler(BaseHandler):
    @tornado.web.authenticated
    def get(self):
        conn = get_conn()
        rows = conn.execute(
            """SELECT c.*, p.title, p.price, p.faith_discount, p.seller_id
            FROM cart c JOIN products p ON c.product_id=p.id WHERE c.user_id=?""",
            (self.current_user["id"],),
        ).fetchall()
        conn.close()
        items = [dict(r) for r in rows]
        if not items:
            self.add_flash("購物車為空", "warning")
            self.redirect("/cart")
            return
        total = 0
        order_items = []
        for it in items:
            price = it["price"]
            if self.is_faithful and it.get("faith_discount"):
                price = price * (1 - it["faith_discount"] / 100.0)
            it["effective_price"] = price
            order_items.append((it["product_id"], it["qty"], price))
            total += price * it["qty"]
        self.render_page(
            "checkout.html", items=items, total=total, order_items=order_items
        )


class PlaceOrderHandler(BaseHandler):
    @tornado.web.authenticated
    async def post(self):
        provider = self.get_argument("payment_provider", "mock")
        conn = get_conn()
        rows = conn.execute(
            """SELECT c.*, p.title, p.price, p.faith_discount, p.stock FROM cart c
               JOIN products p ON c.product_id=p.id WHERE c.user_id=?""",
            (self.current_user["id"],),
        ).fetchall()
        conn.close()
        if not rows:
            self.redirect("/cart")
            return
        order_items = []
        for r in rows:
            r = dict(r)
            if r["qty"] > r["stock"]:
                self.add_flash(f"「{r['title']}」庫存不足", "error")
                self.redirect("/cart")
                return
            price = r["price"]
            if self.is_faithful and r.get("faith_discount"):
                price = price * (1 - r["faith_discount"] / 100.0)
            order_items.append((r["product_id"], r["qty"], price))
        oid, total = create_order(self.current_user["id"], order_items, provider)
        set_payment(oid, "processing")

        res = await charge(
            provider,
            total,
            self.current_user["id"],
            oid,
            idempotency_key=f"order-{oid}-{self.current_user['id']}",
        )
        if res.ok:
            status = "paid" if res.status == "paid" else "awaiting_payment"
            update_order_status(oid, status, res.ref)
            set_payment(oid, res.status, res.ref)
            if res.status == "paid":
                log_transaction(oid, self.current_user["id"], "payment", total, res.ref)
            log_audit(
                self.current_user["id"],
                "order",
                oid,
                "paid",
                None,
                {"ref": res.ref, "status": res.status},
            )
            conn = get_conn()
            conn.execute("DELETE FROM cart WHERE user_id=?", (self.current_user["id"],))
            conn.commit()
            conn.close()
            self.add_flash(f"付款已送出（{res.status}），訂單 #{oid}", "success")
            self.redirect(f"/order/{oid}")
        else:
            restore_stock(oid)
            update_order_status(oid, "cancelled")
            set_payment(oid, "failed", "")
            self.add_flash(f"付款失敗：{res.message}，庫存已回補", "error")
            self.redirect("/cart")


class OrderDetailHandler(BaseHandler):
    @tornado.web.authenticated
    def get(self, oid):
        oid = int(oid)
        parties = order_parties(oid)
        uid = self.current_user["id"]
        if not parties or (
            uid != parties["buyer_id"] and uid not in parties["seller_ids"]
        ):
            raise tornado.web.HTTPError(403)
        self.render_page("order_detail.html", order=get_order(oid))


class OrderListHandler(BaseHandler):
    @tornado.web.authenticated
    def get(self):
        orders = list_orders(self.current_user["id"], "buyer")
        self.render_page("order_list.html", orders=orders)


class SellerOrdersHandler(BaseHandler):
    @tornado.web.authenticated
    def get(self):
        orders = list_orders(self.current_user["id"], "seller")
        self.render_page("seller_orders.html", orders=orders)


class UpdateOrderStatusHandler(BaseHandler):
    @tornado.web.authenticated
    def post(self, oid):
        oid = int(oid)
        status = self.get_argument("status")
        parties = order_parties(oid)
        uid = self.current_user["id"]
        if not parties or (
            uid != parties["buyer_id"] and uid not in parties["seller_ids"]
        ):
            raise tornado.web.HTTPError(403)
        if not can_transition(parties["status"], status):
            raise tornado.web.HTTPError(400, reason="不允許的訂單狀態轉換")
        update_order_status(oid, status)
        log_audit(
            self.current_user["id"],
            "order",
            int(oid),
            "status_change",
            None,
            {"status": status},
        )
        self.add_flash("訂單狀態已更新", "success")
        self.redirect(f"/order/{oid}")


class ReviewHandler(BaseHandler):
    @tornado.web.authenticated
    def post(self, oid):
        o = get_order(int(oid))
        if not o or o["buyer_id"] != self.current_user["id"]:
            raise tornado.web.HTTPError(403)
        for item in o["items"]:
            rating = int(self.get_argument(f"rating_{item['product_id']}", "5"))
            comment = self.get_argument(f"comment_{item['product_id']}", "")
            create_review(
                o["id"],
                item["product_id"],
                self.current_user["id"],
                item["seller_id"],
                rating,
                comment,
            )
            reward = reward_review(item["seller_id"], rating)
            log_transaction(
                o["id"],
                item["seller_id"],
                "review_reward",
                reward,
                f"product={item['product_id']}",
            )
        update_order_status(o["id"], "completed")
        self.add_flash("評論已提交，賣家獲得 T 幣獎勵", "success")
        self.redirect(f"/order/{oid}")
