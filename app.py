"""Application entry point."""

import os

import logging_config
import tornado.ioloop
import tornado.web
import tornado.httpserver

from config import PORT, DEBUG, COOKIE_SECRET, TEMPLATE_PATH, STATIC_PATH
from models.db import init_db
from models.travel import seed_spots
from ui_modules import (
    ProductCard,
    NavBar,
    Flash,
    FaithBadge,
    CartBadge,
    PaymentSelector,
    KpiCard,
    AiChat,
)

from handlers.health import HealthHandler, MetricsHandler
from handlers.home import HomeHandler
from handlers.auth import LoginHandler, RegisterHandler, LogoutHandler
from handlers.product import (
    ProductListHandler,
    ProductDetailHandler,
    ProductCreateHandler,
    ProductEditHandler,
)
from handlers.cart import CartHandler, AddToCartHandler, RemoveFromCartHandler
from handlers.order import (
    CheckoutHandler,
    PlaceOrderHandler,
    OrderDetailHandler,
    OrderListHandler,
    SellerOrdersHandler,
    UpdateOrderStatusHandler,
    ReviewHandler,
)
from handlers.analytics import AnalyticsPageHandler, AnalyticsAPIHandler
from handlers.travel import (
    TravelHandler,
    ItineraryCreateHandler,
    ItineraryDetailHandler,
)
from handlers.admin import (
    AdminDashboardHandler,
    VerifyFaithHandler,
    ComplianceQueueHandler,
    RerunComplianceHandler,
)
from handlers.social import SocialBroadcastHandler, SocialPostsHandler
from handlers.audit import AuditHandler
from handlers.llm import LlmPageHandler, LlmChatHandler, LlmStatusHandler
from handlers.product_sync import ProductSyncPageHandler, ProductSyncHandler
from handlers.revenue import RevenuePlanHandler, RevenuePlanAPIHandler
from handlers.payment import (
    PaymentMethodsHandler,
    PaymentWebhookHandler,
    PaymentMockHandler,
    PayPalWebhookHandler,
    ECPayCallbackHandler,
    PaymentPageHandler,
    PaymentInitiateHandler,
)


def make_app():
    init_db()
    seed_spots()
    return tornado.web.Application(
        [
            (r"/", HomeHandler),
            (r"/login", LoginHandler),
            (r"/register", RegisterHandler),
            (r"/logout", LogoutHandler),
            (r"/products", ProductListHandler),
            (r"/product/(\d+)", ProductDetailHandler),
            (r"/product/new", ProductCreateHandler),
            (r"/product/(\d+)/edit", ProductEditHandler),
            (r"/cart", CartHandler),
            (r"/cart/add/(\d+)", AddToCartHandler),
            (r"/cart/remove/(\d+)", RemoveFromCartHandler),
            (r"/checkout", CheckoutHandler),
            (r"/order/place", PlaceOrderHandler),
            (r"/order/(\d+)", OrderDetailHandler),
            (r"/orders", OrderListHandler),
            (r"/seller/orders", SellerOrdersHandler),
            (r"/order/(\d+)/status", UpdateOrderStatusHandler),
            (r"/order/(\d+)/review", ReviewHandler),
            (r"/analytics", AnalyticsPageHandler),
            (r"/api/analytics", AnalyticsAPIHandler),
            (r"/travel", TravelHandler),
            (r"/travel/itinerary", ItineraryCreateHandler),
            (r"/travel/itinerary/(\d+)", ItineraryDetailHandler),
            (r"/admin", AdminDashboardHandler),
            (r"/admin/verify/(\d+)", VerifyFaithHandler),
            (r"/admin/compliance", ComplianceQueueHandler),
            (r"/admin/compliance/(\d+)/rerun", RerunComplianceHandler),
            (r"/social/broadcast/(\d+)", SocialBroadcastHandler),
            (r"/social/posts", SocialPostsHandler),
            (r"/audit", AuditHandler),
            # 本地 LLM 入口
            (r"/chat", LlmPageHandler),
            (r"/api/llm/chat", LlmChatHandler),
            (r"/api/llm/status", LlmStatusHandler),
            # 新產品自動更新
            (r"/products/sync", ProductSyncPageHandler),
            (r"/api/products/sync", ProductSyncHandler),
            # 年度盈利規劃
            (r"/revenue", RevenuePlanHandler),
            (r"/api/revenue/plan", RevenuePlanAPIHandler),
            # 金流 webhook / 查詢
            (r"/api/payment/methods", PaymentMethodsHandler),
            (r"/api/payment/webhook", PaymentWebhookHandler),
            (r"/api/payment/webhook/paypal", PayPalWebhookHandler),
            (r"/api/payment/ecpay/callback", ECPayCallbackHandler),
            (r"/api/payment/mock/(\d+)", PaymentMockHandler),
            (r"/payment/(\d+)", PaymentPageHandler),
            (r"/payment/(\d+)/pay", PaymentInitiateHandler),
            (r"/health", HealthHandler),
            (r"/metrics", MetricsHandler),
        ],
        cookie_secret=COOKIE_SECRET,
        login_url="/login",
        template_path=TEMPLATE_PATH,
        static_path=STATIC_PATH,
        debug=DEBUG,
        ui_modules={
            "ProductCard": ProductCard,
            "NavBar": NavBar,
            "Flash": Flash,
            "FaithBadge": FaithBadge,
            "CartBadge": CartBadge,
            "PaymentSelector": PaymentSelector,
            "KpiCard": KpiCard,
            "AiChat": AiChat,
        },
        xsrf_cookies=True,
    )


def main():
    logging_config.configure()
    app = make_app()
    app.listen(PORT)
    print(f"虔城宗教信徒商城 running on http://localhost:{PORT}")
    tornado.ioloop.IOLoop.current().start()


if __name__ == "__main__":
    main()
