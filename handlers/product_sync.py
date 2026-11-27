"""新產品自動更新入口（JSON API + 操作頁）。"""

import json

import tornado.web

from handlers.base import BaseHandler
from services.product_sync import sync_items


class ProductSyncPageHandler(BaseHandler):
    @tornado.web.authenticated
    def get(self):
        self.render_page("product_sync.html")


class ProductSyncHandler(BaseHandler):
    @tornado.web.authenticated
    async def post(self):
        try:
            payload = json.loads(self.request.body or b"{}")
        except ValueError:
            self.set_status(400)
            self.set_header("Content-Type", "application/json")
            self.write({"ok": False, "error": "JSON 格式錯誤"})
            return

        items = payload.get("items")
        if not isinstance(items, list):
            self.set_status(400)
            self.set_header("Content-Type", "application/json")
            self.write({"ok": False, "error": "items 必須是陣列"})
            return

        result = await sync_items(
            items,
            use_llm=bool(payload.get("use_llm", True)),
            auto_broadcast=bool(payload.get("auto_broadcast", True)),
            audit_user_id=self.current_user["id"],
        )
        self.set_header("Content-Type", "application/json")
        self.write({"ok": True, **result})
