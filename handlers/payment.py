"""金流 webhook 與付款方式查詢。"""

import json

import tornado.web

from handlers.base import BaseHandler
from models.order import update_order_status, set_payment
from models.transaction import log_transaction
from services.payment import configured_providers, verify_stripe_signature
from config import STRIPE_WEBHOOK_SECRET


class PaymentMethodsHandler(BaseHandler):
    def get(self):
        self.set_header("Content-Type", "application/json")
        self.write(json.dumps(configured_providers(), ensure_ascii=False))


class PaymentWebhookHandler(tornado.web.RequestHandler):
    """Stripe webhook：驗簽後才更新訂單狀態，避免偽造付款。"""

    def check_xsrf_cookie(self):
        return  # webhook 由簽章驗證，不使用 XSRF cookie

    async def post(self):
        if not STRIPE_WEBHOOK_SECRET:
            self.set_status(503)
            self.set_header("Content-Type", "application/json")
            self.write({"ok": False, "error": "STRIPE_WEBHOOK_SECRET 未設定"})
            return

        payload = self.request.body
        ok, _ = verify_stripe_signature(
            payload, self.request.headers.get("Stripe-Signature", "")
        )
        if not ok:
            self.set_status(403)
            self.set_header("Content-Type", "application/json")
            self.write({"ok": False, "error": "簽章驗證失敗"})
            return

        try:
            event = json.loads(payload or b"{}")
        except ValueError:
            self.set_status(400)
            self.set_header("Content-Type", "application/json")
            self.write({"ok": False, "error": "JSON 格式錯誤"})
            return

        etype = event.get("type", "")
        obj = (event.get("data") or {}).get("object") or {}
        meta = obj.get("metadata") or {}
        oid = meta.get("order_id")
        if oid and etype in (
            "payment_intent.succeeded",
            "payment_intent.payment_failed",
        ):
            try:
                oid = int(oid)
            except (TypeError, ValueError):
                oid = None
            if oid:
                if etype.endswith("succeeded"):
                    update_order_status(oid, "paid", obj.get("id"))
                    set_payment(oid, "paid", obj.get("id"))
                    log_transaction(
                        oid,
                        meta.get("buyer_id") or 0,
                        "payment",
                        float(
                            (obj.get("amount_received") or obj.get("amount") or 0) / 100
                        ),
                        str(obj.get("id", "")),
                    )
                else:
                    update_order_status(oid, "cancelled")
                    set_payment(oid, "failed", obj.get("id"))

        self.set_header("Content-Type", "application/json")
        self.write({"ok": True, "received": etype})


class PaymentMockHandler(BaseHandler):
    """開發用：立即標記訂單為已付款（僅 DEBUG 模式開放）。"""

    def post(self, oid):
        from config import DEBUG

        if not DEBUG:
            self.set_status(403)
            self.write({"ok": False, "error": "僅開發模式可用"})
            return
        update_order_status(int(oid), "paid", f"MOCK-{oid}")
        set_payment(int(oid), "paid", f"MOCK-{oid}")
        self.set_header("Content-Type", "application/json")
        self.write({"ok": True, "order_id": int(oid)})
