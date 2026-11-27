"""Social integration handlers."""

import json
import tornado.web
from handlers.base import BaseHandler
from services.social_api import broadcast_product, list_posts
from models.product import get_product


class SocialBroadcastHandler(BaseHandler):
    @tornado.web.authenticated
    def post(self, pid):
        p = get_product(int(pid))
        res = broadcast_product(p)
        self.set_header("Content-Type", "application/json")
        self.write(json.dumps({"results": res}, ensure_ascii=False))


class SocialPostsHandler(BaseHandler):
    def get(self):
        posts = list_posts()
        self.render_page("social_posts.html", posts=posts)
