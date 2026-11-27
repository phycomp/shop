"""Handlers 套件：統一匯出所有 RequestHandler，便於 app 與設計稿引用。"""

from .admin import (
    AdminDashboardHandler,
    ComplianceQueueHandler,
    RerunComplianceHandler,
    VerifyFaithHandler,
)
from .analytics import AnalyticsAPIHandler, AnalyticsPageHandler
from .audit import AuditHandler
from .auth import LoginHandler, LogoutHandler, RegisterHandler
from .base import BaseHandler
from .cart import AddToCartHandler, CartHandler, RemoveFromCartHandler
from .health import HealthHandler, MetricsHandler
from .home import HomeHandler
from .llm import LlmChatHandler, LlmPageHandler, LlmStatusHandler
from .order import (
    CheckoutHandler,
    OrderDetailHandler,
    OrderListHandler,
    PlaceOrderHandler,
    ReviewHandler,
    SellerOrdersHandler,
    UpdateOrderStatusHandler,
)
from .payment import (
    PaymentMethodsHandler,
    PaymentMockHandler,
    PaymentWebhookHandler,
)
from .product import (
    ProductCreateHandler,
    ProductDetailHandler,
    ProductEditHandler,
    ProductListHandler,
)
from .product_sync import ProductSyncHandler, ProductSyncPageHandler
from .revenue import RevenuePlanAPIHandler, RevenuePlanHandler
from .social import SocialBroadcastHandler, SocialPostsHandler
from .travel import (
    ItineraryCreateHandler,
    ItineraryDetailHandler,
    TravelHandler,
)

__all__ = [name for name in dir() if name.endswith("Handler")]
