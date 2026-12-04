"""Product handlers."""

import json
import tornado.web
from handlers.base import BaseHandler
from models.product import create_product, get_product, list_products, update_product
from models.user import is_faithful
from services.compliance import review_product
from services.social_api import broadcast_product
from models.transaction import log_audit


class ProductListHandler(BaseHandler):
    def get(self):
        # 虔城宗教信徒商城：未指定分類時預設僅 religious
        category = self.get_argument("category", None)
        if not category:
            category = "religious"
        ptype = self.get_argument("type", None)
        prods = list_products(active_only=True, category=category, product_type=ptype)
        self.render_page(
            "product_list.html", products=prods, category=category, ptype=ptype
        )


class ProductDetailHandler(BaseHandler):
    def get(self, pid):
        p = get_product(int(pid))
        if not p:
            raise tornado.web.HTTPError(404)
        from models.review import list_reviews

        reviews = list_reviews(product_id=int(pid))
        self.render_page("product_detail.html", product=p, reviews=reviews)


class ProductCreateHandler(BaseHandler):
    @tornado.web.authenticated
    def get(self):
        if not self.is_faithful:
            self.add_flash("僅已驗證信仰的信徒可上架商品/自有品牌", "error")
            self.redirect("/")
            return
        self.render_page("product_form.html", product=None)

    @tornado.web.authenticated
    def post(self):
        if not self.is_faithful:
            self.add_flash("僅已驗證信仰的信徒可上架商品", "error")
            self.redirect("/")
            return
        u = self.current_user
        title = self.get_argument("title")
        description = self.get_argument("description", "")
        category = self.get_argument("category", "general")
        product_type = self.get_argument("product_type", "product")
        price = float(self.get_argument("price"))
        stock = int(self.get_argument("stock", "0"))
        faith_discount = float(self.get_argument("faith_discount", "0"))
        image_url = self.get_argument("image_url", "")
        model_url = self.get_argument("model_url", "")
        model_format = self.get_argument("model_format", "")
        pid = create_product(
            u["id"],
            title,
            description,
            category,
            product_type,
            price,
            stock,
            faith_discount,
            image_url,
            model_url=model_url,
            model_format=model_format,
        )
        # AI compliance review
        prod = {
            "title": title,
            "description": description,
            "category": category,
            "price": price,
        }
        status, note = review_product(prod)
        from models.product import set_compliance

        set_compliance(pid, status, note)
        log_audit(u["id"], "product", pid, "create", None, {"status": status})
        # auto broadcast if approved
        if status == "approved":
            p = get_product(pid)
            broadcast_product(p)
        self.add_flash(
            f"商品已提交，AI 審核結果: {status} - {note}",
            "success" if status == "approved" else "warning",
        )
        self.redirect(f"/product/{pid}")


class ProductEditHandler(BaseHandler):
    @tornado.web.authenticated
    def get(self, pid):
        p = get_product(int(pid))
        if not p or p["seller_id"] != self.current_user["id"]:
            raise tornado.web.HTTPError(403)
        self.render_page("product_form.html", product=p)

    @tornado.web.authenticated
    def post(self, pid):
        p = get_product(int(pid))
        if not p or p["seller_id"] != self.current_user["id"]:
            raise tornado.web.HTTPError(403)
        fields = {
            "title": self.get_argument("title"),
            "description": self.get_argument("description", ""),
            "category": self.get_argument("category", "general"),
            "product_type": self.get_argument("product_type", "product"),
            "price": float(self.get_argument("price")),
            "stock": int(self.get_argument("stock", "0")),
            "faith_discount": float(self.get_argument("faith_discount", "0")),
            "image_url": self.get_argument("image_url", ""),
            "model_url": self.get_argument("model_url", ""),
            "model_format": self.get_argument("model_format", ""),
        }
        before = dict(p)
        update_product(int(pid), **fields)
        # re-run compliance
        status, note = review_product(fields)
        from models.product import set_compliance

        set_compliance(int(pid), status, note)
        log_audit(
            self.current_user["id"], "product", int(pid), "update", before, fields
        )
        self.add_flash(f"商品已更新，AI 審核: {status}", "success")
        self.redirect(f"/product/{pid}")
