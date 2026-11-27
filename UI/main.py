### 三、前端架構 (TornadoUI)


# ui/main.py
import tornado.web
from tornado_ui import Application, Component

class QianChengUI(Application):
    """
    TornadoUI 前端應用
    """
    
    def __init__(self):
        routes = [
            (r"/", HomeHandler),
            (r"/shop", ShopHandler),
            (r"/product/(\d+)", ProductDetailHandler),
            (r"/pilgrimage", PilgrimagePlannerHandler),
            (r"/dashboard", DashboardHandler),
            (r"/faith-verification", FaithVerificationHandler),
            (r"/api/(.*)", APIProxyHandler),  # 代理到後端API
        ]
        
        settings = {
            "template_path": "templates",
            "static_path": "static",
            "ui_modules": {
                "ProductCard": ProductCardModule,
                "FaithBadge": FaithBadgeModule,
                "TCoinWallet": TCoinWalletModule,
                "MapComponent": MapComponentModule,
            },
            "debug": True
        }
        
        super().__init__(routes, **settings)

# 組件示例：宗教認證徽章
class FaithBadgeModule(tornado.web.UIModule):
    def render(self, user):
        if not user.faith_identity or user.faith_identity.verification_status != 'verified':
            return '''
            <div class="faith-badge faith-badge--none">
                <span>一般會員</span>
                <a href="/faith-verification" class="btn-upgrade">升級信徒認證</a>
            </div>
            '''
        
        faith_icons = {
            'buddhism': '☸️',
            'taoism': '☯️',
            'christianity': '✝️',
            'catholicism': '✝️',
            'islam': '☪️'
        }
        
        icon = faith_icons.get(user.faith_identity.faith_type.value, '🙏')
        level_stars = '⭐' * user.faith_identity.faith_level
        
        return f'''
        <div class="faith-badge faith-badge--{user.faith_identity.faith_type.value}">
            <div class="faith-icon">{icon}</div>
            <div class="faith-info">
                <span class="faith-name">{user.faith_identity.faith_type.value}</span>
                <span class="faith-level">{level_stars}</span>
                <span class="faith-status">已認證信徒</span>
            </div>
            <div class="faith-privileges">
                <ul>
                    <li>✓ 商品上架權限</li>
                    <li>✓ {user.faith_identity.faith_level * 10}% T幣加成</li>
                    <li>✓ 朝聖行程折扣</li>
                </ul>
            </div>
        </div>
        '''
