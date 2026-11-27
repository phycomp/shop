#### 9. 社群媒體API整合 (Social Media Integration)

# integrations/social_media.py
import tornado.httpclient
import json
from typing import Dict, Optional

class SocialMediaIntegration:
    """
    LINE, WhatsApp, Facebook, Instagram API整合
    """
    
    def __init__(self):
        self.line_channel_token = "YOUR_LINE_CHANNEL_TOKEN"
        self.whatsapp_business_id = "YOUR_WHATSAPP_BUSINESS_ID"
        self.fb_access_token = "YOUR_FB_ACCESS_TOKEN"
        self.ig_business_id = "YOUR_IG_BUSINESS_ID"
        
        self.http_client = tornado.httpclient.AsyncHTTPClient()
    
    # ==================== LINE整合 ====================
    async def send_line_message(self, user_id: str, message: Dict) -> Dict:
        """發送LINE訊息 (支援Rich Menu、Flex Message)"""
        url = "https://api.line.me/v2/bot/message/push"
        headers = {
            "Authorization": f"Bearer {self.line_channel_token}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "to": user_id,
            "messages": [self._format_line_message(message)]
        }
        
        response = await self.http_client.fetch(
            url,
            method="POST",
            headers=headers,
            body=json.dumps(payload)
        )
        
        return json.loads(response.body)
    
    def _format_line_message(self, message: Dict) -> Dict:
        """格式化LINE訊息 (使用Flex Message呈現商品)"""
        if message['type'] == 'product':
            return {
                "type": "flex",
                "altText": f"商品推薦: {message['product_name']}",
                "contents": {
                    "type": "bubble",
                    "hero": {
                        "type": "image",
                        "url": message['image_url'],
                        "size": "full",
                        "aspectRatio": "20:13",
                        "action": {"type": "uri", "uri": message['product_url']}
                    },
                    "body": {
                        "type": "box",
                        "layout": "vertical",
                        "contents": [
                            {
                                "type": "text",
                                "text": message['product_name'],
                                "weight": "bold",
                                "size": "xl"
                            },
                            {
                                "type": "box",
                                "layout": "baseline",
                                "margin": "md",
                                "contents": [
                                    {
                                        "type": "text",
                                        "text": f"${message['price']}",
                                        "size": "xl",
                                        "color": "#999999"
                                    }
                                ]
                            }
                        ]
                    },
                    "footer": {
                        "type": "box",
                        "layout": "vertical",
                        "contents": [
                            {
                                "type": "button",
                                "style": "primary",
                                "action": {
                                    "type": "uri",
                                    "label": "立即購買",
                                    "uri": message['checkout_url']
                                }
                            }
                        ]
                    }
                }
            }
        return {"type": "text", "text": message.get('text', '')}
    
    async def setup_line_rich_menu(self):
        """設定LINE圖文選單 (宗教商城專用)"""
        rich_menu = {
            "size": {"width": 2500, "height": 1686},
            "selected": True,
            "name": "虔城商城主選單",
            "chatBarText": "查看更多選項",
            "areas": [
                {
                    "bounds": {"x": 0, "y": 0, "width": 833, "height": 843},
                    "action": {
                        "type": "uri",
                        "uri": "https://qiancheng.mall/shop?category=buddhism",
                        "label": "佛教專區"
                    }
                },
                {
                    "bounds": {"x": 833, "y": 0, "width": 834, "height": 843},
                    "action": {
                        "type": "uri",
                        "uri": "https://qiancheng.mall/pilgrimage",
                        "label": "朝聖規劃"
                    }
                },
                {
                    "bounds": {"x": 1667, "y": 0, "width": 833, "height": 843},
                    "action": {
                        "type": "uri",
                        "uri": "https://qiancheng.mall/t-coin",
                        "label": "我的T幣"
                    }
                },
                {
                    "bounds": {"x": 0, "y": 843, "width": 1250, "height": 843},
                    "action": {
                        "type": "uri",
                        "uri": "https://qiancheng.mall/orders",
                        "label": "訂單查詢"
                    }
                },
                {
                    "bounds": {"x": 1250, "y": 843, "width": 1250, "height": 843},
                    "action": {
                        "type": "uri",
                        "uri": "https://qiancheng.mall/support",
                        "label": "客服中心"
                    }
                }
            ]
        }
        
        # 上傳圖文選單...
    
    # ==================== WhatsApp Business整合 ====================
    async def send_whatsapp_template(self, phone_number: str, template_name: str, params: Dict) -> Dict:
        """發送WhatsApp範本訊息 (訂單通知、物流更新)"""
        url = f"https://graph.facebook.com/v18.0/{self.whatsapp_business_id}/messages"
        headers = {
            "Authorization": f"Bearer {self.fb_access_token}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": phone_number,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": "zh_TW"},
                "components": self._format_whatsapp_params(params)
            }
        }
        
        response = await self.http_client.fetch(
            url,
            method="POST",
            headers=headers,
            body=json.dumps(payload)
        )
        
        return json.loads(response.body)
    
    # ==================== Facebook/Instagram整合 ====================
    async def post_to_fb_page(self, message: str, image_url: Optional[str] = None) -> Dict:
        """發布到Facebook粉絲專頁"""
        url = f"https://graph.facebook.com/v18.0/me/feed"
        params = {
            "access_token": self.fb_access_token,
            "message": message
        }
        
        if image_url:
            params["link"] = image_url
        
        response = await self.http_client.fetch(
            f"{url}?{urllib.parse.urlencode(params)}",
            method="POST"
        )
        
        return json.loads(response.body)
    
    async def post_ig_story(self, image_url: str, sticker_text: str) -> Dict:
        """發布Instagram限時動態 (商品推廣)"""
        # 先創建媒體容器
        create_url = f"https://graph.facebook.com/v18.0/{self.ig_business_id}/media"
        create_params = {
            "access_token": self.fb_access_token,
            "image_url": image_url,
            "caption": sticker_text,
            "media_type": "STORIES"
        }
        
        response = await self.http_client.fetch(
            f"{create_url}?{urllib.parse.urlencode(create_params)}",
            method="POST"
        )
        creation_id = json.loads(response.body)['id']
        
        # 發布限時動態
        publish_url = f"https://graph.facebook.com/v18.0/{self.ig_business_id}/media_publish"
        publish_params = {
            "access_token": self.fb_access_token,
            "creation_id": creation_id
        }
        
        response = await self.http_client.fetch(
            f"{publish_url}?{urllib.parse.urlencode(publish_params)}",
            method="POST"
        )
        
        return json.loads(response.body)
    
    async def sync_product_catalog(self, products: List[Dict]):
        """同步商品目錄到Facebook/Instagram商店"""
        # 批次上傳商品到Facebook Catalog
        for product in products:
            await self._upload_to_fb_catalog(product)
    
    # ==================== 統一推播介面 ====================
    async def send_omni_channel_notification(self, user_id: int, notification: Dict):
        """
        全渠道推播：根據用戶偏好選擇最佳渠道
        """
        user = await self._get_user(user_id)
        preferences = user.notification_preferences
        
        results = {}
        
        # 依優先順序發送
        if preferences.get('line_enabled') and user.line_user_id:
            results['line'] = await self.send_line_message(user.line_user_id, notification)
        
        elif preferences.get('whatsapp_enabled') and user.phone_number:
            results['whatsapp'] = await self.send_whatsapp_template(
                user.phone_number, 
                notification.get('template', 'default'),
                notification
            )
        
        elif preferences.get('facebook_messenger'):
            results['messenger'] = await self._send_messenger(user.fb_messenger_id, notification)
        
        # 同時發送站內通知
        await self._send_in_app_notification(user_id, notification)
        
        return results
