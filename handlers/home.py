"""Home handler."""

from handlers.base import BaseHandler
from services.referral import recommended_products


class HomeHandler(BaseHandler):
    def get(self):
        prods = recommended_products(self.current_user)
        self.render_page("index.html", products=prods)
