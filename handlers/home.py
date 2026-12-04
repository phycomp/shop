"""Home handler."""

from handlers.base import BaseHandler
from services.referral import recommended_products


class HomeHandler(BaseHandler):
    def get(self):
        # 虔城宗教信徒商城：純粹保留宗教類別
        prods = recommended_products(self.current_user, category="religious")
        self.render_page("index.html", products=prods)
