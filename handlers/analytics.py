"""Analytics handlers (API + page)."""

import json
import tornado.web
from handlers.base import BaseHandler
from services import analytics as A


class AnalyticsPageHandler(BaseHandler):
    @tornado.web.authenticated
    def get(self):
        self.render_page("analytics.html")


class AnalyticsAPIHandler(BaseHandler):
    @tornado.web.authenticated
    def get(self):
        kind = self.get_argument("kind", "sales")
        year = self.get_argument("year", None)
        if kind == "sales":
            data = A.sales_by_month(year)
        elif kind == "categories":
            data = A.top_categories()
        elif kind == "users":
            data = A.user_growth_by_month()
        elif kind == "types":
            data = A.product_type_stats()
        elif kind == "profit":
            data = A.monthly_profit(year)
        elif kind == "forecast":
            history = A.monthly_profit(year)
            forecast = A.linear_forecast([r["revenue"] for r in history], months=3)
            data = {"forecast": forecast, "basis": [r["revenue"] for r in history]}
        else:
            data = []
        self.set_header("Content-Type", "application/json")
        self.write(json.dumps(data, ensure_ascii=False))
