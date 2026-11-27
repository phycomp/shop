"""以 tornado.testing.AsyncHTTPTestCase 驗證路由、UI Module、webhook 與核心服務。"""

import hashlib
import hmac
import json
import os
import re
import sys
import tempfile
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["PORT"] = "8902"

import config  # noqa: E402

# 必須在 import models.db / app 之前覆寫，避免打到正式 DB
config.DB_PATH = os.path.join(tempfile.mkdtemp(), "test_http.db")

from tornado.testing import AsyncHTTPTestCase  # noqa: E402

from app import make_app  # noqa: E402
from services import llm as llm_svc  # noqa: E402
from services import payment as pay_svc  # noqa: E402
from services.analytics import revenue_plan  # noqa: E402
from services.product_sync import sync_items  # noqa: E402
import handlers.payment as payment_handler  # noqa: E402


class MallTestCase(AsyncHTTPTestCase):
    def get_app(self):
        app = make_app()
        from models.user import create_user, get_user_by_username, update_faith

        if not get_user_by_username("e2e_user"):
            uid = create_user("e2e_user", "E2Etest123", "e2e@test", "devotee")
            update_faith(uid, "devotee", verified=True)
        return app

    def login_cookie(self):
        token = self.xsrf()
        body = urllib.parse.urlencode(
            {
                "username": "e2e_user",
                "password": "E2Etest123",
                "_xsrf": token,
            }
        )
        r = self.fetch(
            "/login",
            method="POST",
            body=body,
            headers={"Cookie": "_xsrf=" + token},
            follow_redirects=False,
        )
        cookies = []
        for header in r.headers.get_list("Set-Cookie"):
            pair = header.split(";", 1)[0]
            if pair.split("=", 1)[0] in ("user_id", "_xsrf", "flash"):
                cookies.append(pair)
        return "; ".join(cookies)

    def xsrf(self):
        r = self.fetch("/login")
        m = re.search(r"_xsrf=([^;]+)", r.headers.get("Set-Cookie", ""))
        return urllib.parse.unquote(m.group(1)) if m else ""

    def post_form(self, path, data):
        token = self.xsrf()
        body = urllib.parse.urlencode({**data, "_xsrf": token})
        return self.fetch(
            path,
            method="POST",
            body=body,
            headers={"Cookie": "_xsrf=" + token},
            follow_redirects=False,
        )

    def post_json(self, path, obj, extra=None):
        token = self.xsrf()
        headers = {
            "Content-Type": "application/json",
            "X-Xsrftoken": token,
            "Cookie": "_xsrf=" + token,
        }
        if extra:
            headers.update(extra)
        return self.fetch(
            path,
            method="POST",
            body=json.dumps(obj, ensure_ascii=False).encode("utf-8"),
            headers=headers,
        )


class TestRoutes(MallTestCase):
    def test_logout_is_post_only(self):
        self.assertEqual(self.fetch("/logout", follow_redirects=False).code, 405)
        cookie = self.login_cookie()
        token = self.xsrf()
        body = urllib.parse.urlencode({"_xsrf": token})
        r = self.fetch(
            "/logout",
            method="POST",
            body=body,
            headers={"Cookie": f"_xsrf={token}; {cookie}"},
            follow_redirects=False,
        )
        self.assertEqual(r.code, 302)

    def test_health(self):
        r = self.fetch("/health")
        self.assertEqual(r.code, 200)
        self.assertIn('"status": "ok"', r.body.decode())

    def test_public_pages(self):
        for path in (
            "/",
            "/login",
            "/register",
            "/products",
            "/travel",
            "/chat",
            "/social/posts",
            "/api/llm/status",
            "/api/payment/methods",
            "/static/js/chart.umd.min.js",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.fetch(path).code, 200)

    def test_protected_pages_redirect(self):
        for path in ("/revenue", "/products/sync", "/analytics", "/cart"):
            with self.subTest(path=path):
                r = self.fetch(path, follow_redirects=False)
                self.assertEqual(r.code, 302)
        self.assertEqual(self.fetch("/admin", follow_redirects=False).code, 403)

    def test_admin_requires_role(self):
        cookie = self.login_cookie()
        r = self.fetch("/admin", headers={"Cookie": cookie}, follow_redirects=False)
        self.assertEqual(r.code, 403)

    def test_analytics_requires_login(self):
        self.assertEqual(
            self.fetch("/api/analytics?kind=sales", follow_redirects=False).code,
            302,
        )

    def test_ui_modules_rendered(self):
        home = self.fetch("/").body.decode()
        self.assertIn("虔城商城", home)
        self.assertIn("nav-links", home)
        chat = self.fetch("/chat").body.decode()
        self.assertIn('id="aichat-log"', chat)
        self.assertIn("llama3:8b", chat)


class TestWebhook(MallTestCase):
    def setUp(self):
        super().setUp()
        self._old_handler = payment_handler.STRIPE_WEBHOOK_SECRET
        self._old_service = pay_svc.STRIPE_WEBHOOK_SECRET
        payment_handler.STRIPE_WEBHOOK_SECRET = "whsec_test"
        pay_svc.STRIPE_WEBHOOK_SECRET = "whsec_test"

    def tearDown(self):
        payment_handler.STRIPE_WEBHOOK_SECRET = self._old_handler
        pay_svc.STRIPE_WEBHOOK_SECRET = self._old_service
        super().tearDown()

    def _event(self):
        return {
            "type": "payment_intent.succeeded",
            "data": {
                "object": {
                    "id": "pi_test_webhook",
                    "metadata": {"order_id": "999", "buyer_id": "1"},
                    "amount_received": 10000,
                }
            },
        }

    def test_reject_bad_signature(self):
        r = self.post_json(
            "/api/payment/webhook",
            self._event(),
            {
                "Content-Type": "application/json",
                "Stripe-Signature": "t=1,v1=deadbeef",
                "X-Xsrftoken": "",
            },
        )
        self.assertEqual(r.code, 403)

    def test_accept_valid_signature(self):
        payload = json.dumps(self._event(), ensure_ascii=False).encode()
        ts = str(int(time.time()))
        sig = hmac.new(
            b"whsec_test", ts.encode() + b"." + payload, hashlib.sha256
        ).hexdigest()
        r = self.fetch(
            "/api/payment/webhook",
            method="POST",
            body=payload,
            headers={
                "Content-Type": "application/json",
                "Stripe-Signature": f"t={ts},v1={sig}",
            },
        )
        self.assertEqual(r.code, 200)
        self.assertIn('"ok": true', r.body.decode())


class TestLlmWithStub(MallTestCase):
    def setUp(self):
        super().setUp()
        self._orig = llm_svc.chat

        async def fake(messages, **kwargs):
            return {"ok": True, "reply": "stub 回覆", "model": "stub"}

        llm_svc.chat = fake

    def tearDown(self):
        llm_svc.chat = self._orig
        super().tearDown()

    def test_chat_api(self):
        r = self.post_json(
            "/api/llm/chat", {"messages": [{"role": "user", "content": "你好"}]}
        )
        self.assertEqual(r.code, 200)
        data = json.loads(r.body)
        self.assertTrue(data["ok"])
        self.assertEqual(data["reply"], "stub 回覆")

    def test_empty_messages_rejected(self):
        r = self.post_json("/api/llm/chat", {"messages": []})
        self.assertEqual(r.code, 400)


class TestAnalyticsAndRevenue(MallTestCase):
    def test_revenue_plan_math(self):
        plan = revenue_plan(
            {
                "gmv": 12000000,
                "take_rate": 0.05,
                "payment_fee_rate": 0.029,
                "fixed_cost_monthly": 10000,
                "variable_cost_monthly": 5000,
                "months": 12,
            }
        )
        self.assertAlmostEqual(plan["annual"]["profit"], 72000.0, places=2)
        self.assertIn("假說", plan["evidence"])
        self.assertEqual(len(plan["monthly"]), 12)

    def test_profit_and_forecast_api(self):
        cookie = self.login_cookie()
        self.assertFalse(
            self.fetch("/api/analytics?kind=sales", follow_redirects=False).code == 200
        )
        for kind in ("sales", "profit", "forecast"):
            with self.subTest(kind=kind):
                r = self.fetch(
                    f"/api/analytics?kind={kind}", headers={"Cookie": cookie}
                )
                self.assertEqual(r.code, 200)
                json.loads(r.body)

    def test_revenue_plan_api_needs_auth(self):
        r = self.post_json("/api/revenue/plan", {"gmv": 100})
        self.assertEqual(r.code, 403)


class TestProductSync(MallTestCase):
    def test_sync_creates_then_updates(self):
        item = {
            "title": "AsyncHTTP 同步商品",
            "description": "測試",
            "category": "general",
            "price": 88,
            "stock": 3,
        }

        async def run():
            return await sync_items([item], use_llm=False, auto_broadcast=False)

        first = self.io_loop.run_sync(run)
        second = self.io_loop.run_sync(run)
        self.assertEqual(first["created"], 1)
        self.assertEqual(second["updated"], 1)
        self.assertEqual(second["created"], 0)
