"""Auth handlers."""

import tornado.web
from handlers.base import BaseHandler
from models.user import create_user, verify_user, update_faith
from services.referral import register_referral


class LoginHandler(BaseHandler):
    def get(self):
        self.render_page("login.html")

    def post(self):
        username = self.get_argument("username")
        password = self.get_argument("password")
        u = verify_user(username, password)
        if not u:
            self.add_flash("帳號或密碼錯誤", "error")
            self.redirect("/login")
            return
        self.set_user_cookie(u["id"])
        self.add_flash(f"歡迎回來，{u['username']}", "success")
        self.redirect("/")


class RegisterHandler(BaseHandler):
    def get(self):
        self.render_page("register.html")

    def post(self):
        username = self.get_argument("username")
        password = self.get_argument("password")
        email = self.get_argument("email", "")
        faith = self.get_argument("faith_level", "none")
        ref_code = self.get_argument("referral_code", "")
        uid = create_user(username, password, email, faith)
        if not uid:
            self.add_flash("使用者名稱已存在", "error")
            self.redirect("/register")
            return
        if ref_code:
            register_referral(ref_code, uid)
        if faith != "none":
            update_faith(uid, faith, verified=False)
        self.set_user_cookie(uid)
        self.add_flash("註冊成功，請等待信仰驗證", "info")
        self.redirect("/")


class LogoutHandler(BaseHandler):
    def post(self):
        self.clear_user_cookie()
        self.redirect("/")
