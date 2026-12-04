"""金流 webhook 與付款方式查詢。"""

import json
import base64
import urllib.parse

import tornado.web
from tornado.httpclient import AsyncHTTPClient, HTTPRequest

from handlers.base import BaseHandler
from models.order import update_order_status, set_payment
from models.transaction import log_transaction
from services.payment import configured_providers, verify_stripe_signature
from config import (
    STRIPE_WEBHOOK_SECRET,
    PAYPAL_CLIENT_ID,
    PAYPAL_CLIENT_SECRET,
    PAYPAL_MODE,
    ECPAY_HASH_KEY,
    ECPAY_HASH_IV,
)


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


class PaymentPageHandler(BaseHandler):
    """付款頁面：顯示訂單與可用付款方式。"""

    @tornado.web.authenticated
    def get(self, oid):
        from models.order import get_order
        order = get_order(int(oid))
        if not order or order["buyer_id"] != self.current_user["id"]:
            raise tornado.web.HTTPError(404)
        providers = configured_providers()
        self.render_page(
            "payment.html", order=order, providers=providers
        )


class PaymentInitiateHandler(BaseHandler):
    """初始化付款：呼叫 charge() 建立付款，更新訂單狀態。"""

    @tornado.web.authenticated
    async def post(self, oid):
        from models.order import get_order
        from services.payment import charge

        order = get_order(int(oid))
        if not order or order["buyer_id"] != self.current_user["id"]:
            raise tornado.web.HTTPError(404)
        provider = self.get_argument("provider", "mock")
        res = await charge(
            provider,
            order["total"],
            self.current_user["id"],
            int(oid),
            idempotency_key=f"order-{oid}-{self.current_user['id']}",
        )
        if res.ok:
            from models.order import update_order_status, set_payment
            update_order_status(int(oid), "awaiting_payment" if res.status == "pending" else "paid", res.ref)
            set_payment(int(oid), res.status, res.ref)
            self.add_flash(f"付款已初始化（{res.status}）：{res.message}", "success")
        else:
            self.add_flash(f"付款失敗：{res.message}", "error")
        self.redirect(f"/order/{oid}")


class PayPalWebhookHandler(tornado.web.RequestHandler):
    """PayPal webhook：驗證後更新訂單狀態。"""

    def check_xsrf_cookie(self):
        return

    async def _token(self):
        api = "https://api-m.sandbox.paypal.com" if PAYPAL_MODE == "sandbox" else "https://api-m.paypal.com"
        req = HTTPRequest(
            f"{api}/v1/oauth2/token",
            method="POST",
            headers={
                "Authorization": "Basic " + base64.b64encode(f"{PAYPAL_CLIENT_ID}:{PAYPAL_CLIENT_SECRET}".encode()).decode(),
                "Content-Type": "application/x-www-form-urlencoded",
            },
            body=b"grant_type=client_credentials",
            request_timeout=20,
        )
        try:
            resp = await AsyncHTTPClient().fetch(req, raise_error=False)
            if resp.code >= 400:
                return None
            return json.loads(resp.body or b"{}").get("access_token")
        except Exception:
            return None

    async def post(self):
        if not PAYPAL_CLIENT_ID or not PAYPAL_CLIENT_SECRET:
            self.set_status(503)
            self.set_header("Content-Type", "application/json")
            self.write({"ok": False, "error": "PAYPAL credentials 未設定"})
            return
        token = await self._token()
        if not token:
            self.set_status(502)
            self.set_header("Content-Type", "application/json")
            self.write({"ok": False, "error": "PayPal token 取得失敗"})
            return
        api = "https://api-m.sandbox.paypal.com" if PAYPAL_MODE == "sandbox" else "https://api-m.paypal.com"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        }
        for k in ("PayPal-Transmission-Id", "PayPal-Transmission-Time", "PayPal-Signature", "PayPal-Cert-Url", "PayPal-Transmission-Sig"):
            v = self.request.headers.get(k)
            if v:
                headers[k] = v
        verify_body = {
            "auth_algo": self.request.headers.get("PayPal-Auth-Algo", ""),
            "cert_url": self.request.headers.get("PayPal-Cert-Url", ""),
            "transmission_id": self.request.headers.get("PayPal-Transmission-Id", ""),
            "transmission_sig": self.request.headers.get("PayPal-Transmission-Sig", ""),
            "transmission_time": self.request.headers.get("PayPal-Transmission-Time", ""),
            "webhook_id": self.request.headers.get("PayPal-Webhook-Id", ""),
            "webhook_event": json.loads(self.request.body or b"{}"),
        }
        req = HTTPRequest(
            f"{api}/v1/notifications/verify-webhook-signature",
            method="POST",
            headers=headers,
            body=json.dumps(verify_body).encode(),
            request_timeout=20,
        )
        try:
            resp = await AsyncHTTPClient().fetch(req, raise_error=False)
            data = json.loads(resp.body or b"{}")
        except Exception:
            data = {}
        if data.get("verification_status") != "SUCCESS":
            self.set_status(403)
            self.set_header("Content-Type", "application/json")
            self.write({"ok": False, "error": "PayPal webhook 簽章驗證失敗"})
            return
        event = verify_body["webhook_event"]
        etype = event.get("event_type", "")
        resource = event.get("resource") or {}
        oid = None
        try:
            oid = int(resource.get("purchase_units", [{}])[0].get("reference_id", "").replace("order-", ""))
        except (ValueError, IndexError, AttributeError):
            pass
        if oid and etype in ("PAYMENT.CAPTURE.COMPLETED", "CHECKOUT.ORDER.APPROVED"):
            ref = resource.get("id", "")
            update_order_status(oid, "paid", ref)
            set_payment(oid, "paid", ref)
            log_transaction(oid, 0, "payment", float((resource.get("amount") or {}).get("value", 0)), ref)
        self.set_header("Content-Type", "application/json")
        self.write({"ok": True, "received": etype})


class ECPayCallbackHandler(tornado.web.RequestHandler):
    """ECPay callback：驗證 CheckMacValue 後更新訂單狀態。"""

    def check_xsrf_cookie(self):
        return

    def post(self):
        args = {k: self.get_argument(k, "") for k in self.request.arguments}
        check = args.pop("CheckMacValue", "")
        raw = "HashKey=" + ECPAY_HASH_KEY + "&" + "&".join(f"{k}={args[k]}" for k in sorted(args)) + "&HashIV=" + ECPAY_HASH_IV
        expect = __import__("hashlib").sha256(__import__("urllib.parse", fromlist=["quote_plus"]).quote_plus(raw).lower().encode()).hexdigest().upper()
        if check.upper() != expect:
            self.set_status(403)
            self.write("CheckMacValue verification failed")
            return
        oid = None
        try:
            oid = int(args.get("MerchantTradeNo", "")[2:].split(int(time.time().__str__()[:0]) if False else "0")[0])
        except Exception:
            pass
        # MerchantTradeNo format: QC{order_id}{timestamp}
        import re
        m = re.match(r"QC(\d+)\d+$", args.get("MerchantTradeNo", ""))
        if m:
            oid = int(m.group(1))
        if oid and args.get("RtnCode") == "1":
            update_order_status(oid, "paid", args.get("TradeNo", ""))
            set_payment(oid, "paid", args.get("TradeNo", ""))
        self.write("OK")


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
