"""Admin handlers."""

import tornado.web
from handlers.base import BaseHandler
from models.product import list_products, get_product, update_product
from models.user import get_user, is_admin as is_admin_user, update_faith
from models.db import get_conn
from services.compliance import review_product


class AdminBaseHandler(BaseHandler):
    """管理端點統一角色檢查：DB is_admin 或 ADMIN_USERNAMES 名單。"""

    def prepare(self):
        super().prepare()
        if not self.current_user or not is_admin_user(self.current_user):
            raise tornado.web.HTTPError(403)


class AdminDashboardHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def get(self):
        products = list_products(active_only=False)
        conn = get_conn()
        users = conn.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
        conn.close()
        self.render_page(
            "admin.html",
            products=[dict(p) for p in products] if False else products,
            users=[dict(u) for u in users],
        )


class VerifyFaithHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def post(self, uid):
        level = self.get_argument("level", "devotee")
        update_faith(int(uid), level, verified=True)
        self.add_flash("信仰驗證完成", "success")
        self.redirect("/admin")


class ComplianceQueueHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def get(self):
        products = list_products(active_only=False)
        pending = [p for p in products if p.get("compliance_status") != "approved"]
        self.render_page("compliance.html", products=pending)


class RerunComplianceHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def post(self, pid):
        p = get_product(int(pid))
        status, note = review_product(p)
        from models.product import set_compliance

        set_compliance(int(pid), status, note)
        self.add_flash(f"審核結果: {status}", "info")
        self.redirect("/admin/compliance")
