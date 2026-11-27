"""年度 revenue / 盈利規劃入口。"""

import json

import tornado.web

from config import FIXED_COST_MONTHLY, PAYMENT_FEE_RATE, PLATFORM_FEE_RATE
from handlers.base import BaseHandler
from services import analytics as A


def _default_params():
    return {
        "gmv": 12_000_000,
        "take_rate": PLATFORM_FEE_RATE,
        "payment_fee_rate": PAYMENT_FEE_RATE,
        "fixed_cost_monthly": FIXED_COST_MONTHLY,
        "variable_cost_monthly": 0,
        "months": 12,
    }


class RevenuePlanHandler(BaseHandler):
    @tornado.web.authenticated
    def get(self):
        result = A.revenue_plan(_default_params())
        history = A.monthly_profit()
        forecast = A.linear_forecast([r["revenue"] for r in history], months=3)
        self._render(result, history, forecast)

    @tornado.web.authenticated
    def post(self):
        params = _default_params()
        for key in list(params.keys()):
            value = self.get_argument(key, None)
            if value is not None and value != "":
                params[key] = value
        result = A.revenue_plan(params)
        history = A.monthly_profit()
        forecast = A.linear_forecast([r["revenue"] for r in history], months=3)
        self._render(result, history, forecast)

    def _render(self, plan, history, forecast):
        self.render_page(
            "revenue.html",
            plan=plan,
            history=history,
            forecast=forecast,
            defaults=plan["assumptions"],
        )


class RevenuePlanAPIHandler(BaseHandler):
    @tornado.web.authenticated
    def post(self):
        try:
            params = json.loads(self.request.body or b"{}")
        except ValueError:
            self.set_status(400)
            self.set_header("Content-Type", "application/json")
            self.write({"ok": False, "error": "JSON 格式錯誤"})
            return
        if not isinstance(params, dict):
            self.set_status(400)
            self.set_header("Content-Type", "application/json")
            self.write({"ok": False, "error": "params 必須是物件"})
            return
        self.set_header("Content-Type", "application/json")
        self.write({"ok": True, **A.revenue_plan(params)})
