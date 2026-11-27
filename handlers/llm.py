"""本地 LLM 入口 handler（頁面 + JSON API）。"""

import json

import tornado.web

from config import LLM_API_STYLE, LLM_BASE_URL, LLM_MAX_TOKENS, LLM_MODEL
from handlers.base import BaseHandler
from models.db import get_conn
from services import llm


class LlmPageHandler(BaseHandler):
    def get(self):
        self.render_page("chat.html", model=LLM_MODEL)


class LlmStatusHandler(BaseHandler):
    """回報目前模型設定（不含任何金鑰）。"""

    def get(self):
        self.set_header("Content-Type", "application/json")
        self.write(
            json.dumps(
                {
                    "ok": True,
                    "model": LLM_MODEL,
                    "base_url": LLM_BASE_URL,
                    "api_style": llm.api_style(),
                    "configured_api_style": LLM_API_STYLE,
                    "max_tokens": LLM_MAX_TOKENS,
                },
                ensure_ascii=False,
            )
        )


class LlmChatHandler(BaseHandler):
    """POST /api/llm/chat → 以商品資料為上下文的非同步問答。"""

    async def post(self):
        try:
            payload = json.loads(self.request.body or b"{}")
        except ValueError:
            self.set_status(400)
            self.set_header("Content-Type", "application/json")
            self.write({"ok": False, "error": "JSON 格式錯誤"})
            return

        messages = payload.get("messages")
        if not isinstance(messages, list) or not messages:
            self.set_status(400)
            self.set_header("Content-Type", "application/json")
            self.write({"ok": False, "error": "messages 不可為空"})
            return

        # 基本輸入治理：限制則數與長度，避免濫用
        clean = []
        for m in messages[:12]:
            role = m.get("role") if isinstance(m, dict) else None
            content = m.get("content", "") if isinstance(m, dict) else ""
            if role not in ("user", "assistant"):
                continue
            content = str(content)[:2000]
            if content.strip():
                clean.append({"role": role, "content": content})
        if not clean:
            self.set_status(400)
            self.set_header("Content-Type", "application/json")
            self.write({"ok": False, "error": "沒有有效訊息"})
            return

        conn = get_conn()
        rows = conn.execute(
            "SELECT title, price, stock, category, faith_discount "
            "FROM products WHERE is_active=1 ORDER BY id DESC LIMIT 20"
        ).fetchall()
        conn.close()
        products = [dict(r) for r in rows]

        result = await llm.chat(clean, products=products)
        self.set_header("Content-Type", "application/json")
        if not result.get("ok"):
            self.set_status(503)
        self.write(result)
