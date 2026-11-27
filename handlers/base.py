"""Base handler."""

import time

import tornado.web

from models.user import get_user
from services import metrics


class BaseHandler(tornado.web.RequestHandler):
    def prepare(self):
        self._request_start = time.perf_counter()

    def on_finish(self):
        try:
            duration_ms = (
                time.perf_counter()
                - getattr(self, "_request_start", time.perf_counter())
            ) * 1000.0
            metrics.record(self.request.path, self.get_status(), duration_ms)
        except Exception:  # noqa: BLE001, S110
            pass
        super().on_finish()

    def get_current_user(self):
        uid = self.get_secure_cookie("user_id")
        if not uid:
            return None
        try:
            return get_user(int(uid))
        except (ValueError, TypeError):
            return None

    def set_user_cookie(self, user_id):
        self.set_secure_cookie("user_id", str(user_id))

    def clear_user_cookie(self):
        self.clear_cookie("user_id")

    @property
    def is_faithful(self):
        u = self.current_user
        return bool(u and u.get("faith_verified"))

    def render_page(self, template, **kwargs):
        kwargs.setdefault("user", self.current_user)
        kwargs.setdefault("messages", self.get_flashes())
        self.render(template, **kwargs)

    def add_flash(self, msg, level="info"):
        flashes = self.get_secure_cookie("flash")
        # simple: store in cookie not ideal; use session-less approach via query? Use cookie json
        import json

        try:
            data = json.loads(flashes) if flashes else []
        except Exception:  # noqa: BLE001
            data = []
        data.append({"msg": msg, "level": level})
        self.set_secure_cookie("flash", json.dumps(data).encode())

    def get_flashes(self):
        import json

        raw = self.get_secure_cookie("flash")
        if not raw:
            return []
        try:
            data = json.loads(raw)
        except Exception:  # noqa: BLE001
            data = []
        self.clear_cookie("flash")
        return data
