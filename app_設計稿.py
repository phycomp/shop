### 二、主程式入口 (app.py)

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
虔城宗教信徒商城 - Tornado Server 主入口
啟動方式: python app.py --port=8888 --env=production
"""

import os
import sys
import asyncio
import argparse
import logging
from datetime import datetime

import tornado.ioloop
import tornado.web
import tornado.httpserver
import tornado.options
from tornado.options import define, options

# 載入設定
from config.settings import Settings
from config.database import init_db, get_db_session

# 載入Handlers
from handlers import (
    MainHandler, AuthHandler, ProductHandler, OrderHandler,
    PaymentHandler, AnalyticsHandler, PilgrimageHandler,
    WebSocketHandler, HealthCheckHandler, AdminHandler
)

# 載入Services
from services.ai_compliance import AIComplianceEngine
from services.blockchain import BlockchainLedger
from services.t_coin import TCoinService

# 定義命令列參數
define("port", default=8888, help="運行埠號", type=int)
define("env", default="development", help="執行環境", type=str)
define("workers", default=1, help="工作進程數量", type=int)
define("init_db", default=False, help="初始化資料庫", type=bool)

class Application(tornado.web.Application):
    """Tornado應用程式主類"""
    
    def __init__(self, settings):
        # 路由配置
        handlers = [
            # 前端頁面
            (r"/", MainHandler),
            (r"/shop", MainHandler),
            (r"/product/(\d+)", MainHandler),
            (r"/dashboard", MainHandler),
            (r"/pilgrimage", MainHandler),
            (r"/faith-verify", MainHandler),
            
            # API路由 - 認證
            (r"/api/auth/register", AuthHandler, {"action": "register"}),
            (r"/api/auth/login", AuthHandler, {"action": "login"}),
            (r"/api/auth/logout", AuthHandler, {"action": "logout"}),
            (r"/api/auth/refresh", AuthHandler, {"action": "refresh"}),
            (r"/api/auth/faith/verify", AuthHandler, {"action": "faith_verify"}),
            
            # API路由 - 商品
            (r"/api/products", ProductHandler, {"action": "list"}),
            (r"/api/products/(\d+)", ProductHandler, {"action": "detail"}),
            (r"/api/products/create", ProductHandler, {"action": "create"}),
            (r"/api/products/(\d+)/update", ProductHandler, {"action": "update"}),
            (r"/api/products/(\d+)/delete", ProductHandler, {"action": "delete"}),
            (r"/api/products/(\d+)/compliance", ProductHandler, {"action": "check_compliance"}),
            
            # API路由 - 訂單與支付
            (r"/api/orders", OrderHandler, {"action": "list"}),
            (r"/api/orders/create", OrderHandler, {"action": "create"}),
            (r"/api/orders/(\d+)", OrderHandler, {"action": "detail"}),
            (r"/api/orders/(\d+)/status", OrderHandler, {"action": "update_status"}),
            
            (r"/api/payment/create", PaymentHandler, {"action": "create"}),
            (r"/api/payment/(\d+)/execute", PaymentHandler, {"action": "execute"}),
            (r"/api/payment/(\d+)/refund", PaymentHandler, {"action": "refund"}),
            (r"/api/payment/webhook/(\w+)", PaymentHandler, {"action": "webhook"}),
            
            # API路由 - T幣經濟
            (r"/api/tcoin/balance", TCoinHandler, {"action": "balance"}),
            (r"/api/tcoin/history", TCoinHandler, {"action": "history"}),
            (r"/api/tcoin/transfer", TCoinHandler, {"action": "transfer"}),
            (r"/api/tcoin/earn", TCoinHandler, {"action": "earn"}),
            
            # API路由 - 數據分析
            (r"/api/analytics/sales", AnalyticsHandler, {"type": "sales"}),
            (r"/api/analytics/products", AnalyticsHandler, {"type": "products"}),
            (r"/api/analytics/users", AnalyticsHandler, {"type": "users"}),
            (r"/api/analytics/realtime", AnalyticsHandler, {"type": "realtime"}),
            (r"/api/analytics/export", AnalyticsHandler, {"type": "export"}),
            
            # API路由 - 朝聖與地圖
            (r"/api/pilgrimage/routes", PilgrimageHandler, {"action": "routes"}),
            (r"/api/pilgrimage/plan", PilgrimageHandler, {"action": "plan"}),
            (r"/api/pilgrimage/temples", PilgrimageHandler, {"action": "temples"}),
            (r"/api/pilgrimage/restaurants", PilgrimageHandler, {"action": "restaurants"}),
            (r"/api/map/nearby", PilgrimageHandler, {"action": "nearby"}),
            
            # API路由 - 推薦系統
            (r"/api/referral/code", ReferralHandler, {"action": "get_code"}),
            (r"/api/referral/stats", ReferralHandler, {"action": "stats"}),
            (r"/api/referral/network", ReferralHandler, {"action": "network"}),
            
            # WebSocket - 即時通訊
            (r"/ws/tcoin/(\d+)", WebSocketHandler, {"channel": "tcoin"}),
            (r"/ws/orders/(\d+)", WebSocketHandler, {"channel": "orders"}),
            (r"/ws/notifications/(\d+)", WebSocketHandler, {"channel": "notifications"}),
            (r"/ws/analytics", WebSocketHandler, {"channel": "analytics"}),
            
            # 系統路由
            (r"/health", HealthCheckHandler),
            (r"/api/health/detailed", HealthCheckHandler, {"detailed": True}),
            
            # 管理後台
            (r"/admin", AdminHandler),
            (r"/api/admin/users", AdminHandler, {"resource": "users"}),
            (r"/api/admin/compliance", AdminHandler, {"resource": "compliance"}),
            (r"/api/admin/escrow", AdminHandler, {"resource": "escrow"}),
            
            # 靜態檔案 (開發環境)
            (r"/static/(.*)", tornado.web.StaticFileHandler, {"path": "static"}),
        ]
        
        # Tornado應用設定
        app_settings = {
            "template_path": os.path.join(os.path.dirname(__file__), "templates"),
            "static_path": os.path.join(os.path.dirname(__file__), "static"),
            "cookie_secret": settings.COOKIE_SECRET,
            "xsrf_cookies": True,
            "debug": settings.DEBUG,
            "autoreload": settings.DEBUG,
            "serve_traceback": settings.DEBUG,
            
            # 自定義設定
            "settings": settings,
            "db": init_db(settings.DATABASE_URL),
            "ai_compliance": AIComplianceEngine() if settings.ENABLE_AI else None,
            "blockchain": BlockchainLedger(settings.BLOCKCHAIN_RPC) if settings.ENABLE_BLOCKCHAIN else None,
            "tcoin_service": TCoinService(),
        }
        
        super().__init__(handlers, **app_settings)
        
        logging.info(f"🚀 虔城商城伺服器初始化完成")
        logging.info(f"   環境: {settings.ENV}")
        logging.info(f"   AI合規引擎: {'啟用' if settings.ENABLE_AI else '停用'}")
        logging.info(f"   區塊鏈存證: {'啟用' if settings.ENABLE_BLOCKCHAIN else '停用'}")

def main():
    """主程式入口"""
    tornado.options.parse_command_line()
    
    # 載入環境設定
    settings = Settings(env=options.env)
    
    # 設定日誌
    logging.basicConfig(
        level=logging.INFO if options.env == "production" else logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(f'logs/qiancheng-{datetime.now().strftime("%Y%m%d")}.log')
        ]
    )
    
    # 初始化資料庫 (若指定--init_db)
    if options.init_db:
        logging.info("🗄️ 初始化資料庫...")
        from models.models import Base
        engine = init_db(settings.DATABASE_URL)
        Base.metadata.create_all(engine)
        logging.info("✅ 資料庫初始化完成")
        return
    
    # 建立應用
    app = Application(settings)
    
    # 建立HTTP伺服器
    server = tornado.httpserver.HTTPServer(app)
    
    # 綁定埠號
    if options.workers > 1:
        # 多進程模式 (生產環境)
        server.bind(options.port)
        server.start(options.workers)
        logging.info(f"🔥 多進程模式啟動 {options.workers} workers")
    else:
        # 單進程模式 (開發環境)
        server.listen(options.port)
        logging.info(f"🛠️ 單進程開發模式")
    
    logging.info(f"🌐 伺服器運行於: http://localhost:{options.port}")
    logging.info(f"📚 API文件: http://localhost:{options.port}/api/docs")
    
    # 啟動事件循環
    try:
        tornado.ioloop.IOLoop.current().start()
    except KeyboardInterrupt:
        logging.info("👋 伺服器關閉中...")
        tornado.ioloop.IOLoop.current().stop()

if __name__ == "__main__":
    main()
