#### 7. 上下線推薦與流量系統 (Referral & Traffic System)

# services/referral_system.py
from sqlalchemy import and_, func
import hashlib
import qrcode
import io
import base64

class ReferralSystem:
    """
    多層次推薦系統 (符合法規的傳銷防制設計)
    """
    
    def __init__(self):
        self.max_levels = 3  # 最多3層，避免違法金字塔
        self.commission_rates = [0.05, 0.03, 0.01]  # 各層分潤比例
        
        # 防洗錢與合規設定
        self.max_monthly_commission = 100000  # 每月最高獎金上限
        self.min_product_sale_ratio = 0.7     # 70%必須來自實際銷售
    
    async def generate_referral_code(self, user_id: int) -> Dict:
        """生成個人推薦碼與連結"""
        user = await self._get_user(user_id)
        
        # 檢查資格 (需完成宗教認證或高信譽)
        if not self._is_qualified_referrer(user):
            return {'error': 'Not qualified to refer. Complete faith verification or achieve Silver tier.'}
        
        # 生成唯一推薦碼
        code = hashlib.sha256(f"{user_id}{datetime.utcnow()}".encode()).hexdigest()[:8].upper()
        
        referral_link = f"https://qiancheng.mall/r/{code}"
        
        # 生成QR Code
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(referral_link)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        qr_base64 = base64.b64encode(buffer.getvalue()).decode()
        
        # 儲存推薦關係
        await self._save_referral_code(user_id, code)
        
        return {
            'referral_code': code,
            'referral_link': referral_link,
            'qr_code': f"data:image/png;base64,{qr_base64}",
            'share_text': f"加入虔城宗教信徒商城，使用我的推薦碼 {code} 獲得專屬優惠！",
            'social_links': {
                'line': f"https://social-plugins.line.me/lineit/share?url={referral_link}",
                'facebook': f"https://www.facebook.com/sharer/sharer.php?u={referral_link}",
                'whatsapp': f"https://wa.me/?text={referral_link}",
                'instagram': 'Copy link to share in bio'
            }
        }
    
    async def process_referral_signup(self, referral_code: str, new_user_id: int) -> Dict:
        """處理被推薦人註冊"""
        referrer = await self._get_user_by_referral_code(referral_code)
        if not referrer:
            return {'error': 'Invalid referral code'}
        
        # 建立推薦鏈
        await self._establish_referral_chain(referrer.id, new_user_id)
        
        # 獎勵推薦人
        await self._grant_signup_bonus(referrer.id, new_user_id)
        
        # 新用戶優惠
        await self._grant_new_user_bonus(new_user_id, referrer.id)
        
        return {
            'status': 'success',
            'referrer_name': referrer.display_name,
            'bonus_received': True
        }
    
    async def calculate_commission(self, transaction_id: int) -> Dict:
        """
        計算多層次佣金 (確保符合各國傳銷法規)
        """
        tx = await self._get_transaction(transaction_id)
        seller = await self._get_user(tx.seller_id)
        
        commissions = []
        current_user = seller
        total_commission = 0
        
        for level in range(self.max_levels):
            referrer = await self._get_referrer(current_user.id)
            if not referrer:
                break
            
            # 計算該層佣金
            rate = self.commission_rates[level]
            amount = tx.amount * rate
            
            # 檢查上限
            monthly_earned = await self._get_monthly_commission(referrer.id)
            if monthly_earned + amount > self.max_monthly_commission:
                amount = self.max_monthly_commission - monthly_earned
            
            if amount > 0:
                commission_record = {
                    'level': level + 1,
                    'referrer_id': referrer.id,
                    'referrer_name': referrer.display_name,
                    'amount': round(amount, 2),
                    'rate': rate,
                    'source_transaction': transaction_id,
                    'seller_id': seller.id
                }
                commissions.append(commission_record)
                total_commission += amount
                
                # 發放T幣 (非現金，避免金融監管問題)
                await self._issue_commission_t_coin(referrer.id, amount, commission_record)
            
            current_user = referrer
        
        return {
            'transaction_id': transaction_id,
            'total_commission': round(total_commission, 2),
            'commission_breakdown': commissions,
            'compliance_note': 'All commissions issued in T-Coin for platform use only'
        }
    
    async def get_network_tree(self, user_id: int, depth: int = 2) -> Dict:
        """取得推薦網絡結構 (視覺化展示)"""
        root = await self._get_user(user_id)
        
        async def build_tree(uid, current_depth):
            if current_depth > depth:
                return None
            
            children = await self._get_referrals(uid)
            child_nodes = []
            
            for child in children:
                node = await build_tree(child.id, current_depth + 1)
                if node:
                    child_nodes.append(node)
            
            return {
                'id': uid,
                'name': root.display_name if uid == user_id else (await self._get_user(uid)).display_name,
                'avatar': root.avatar_url,
                'faith_type': root.faith_identity.faith_type.value if root.faith_identity else None,
                'tier': (await self._get_seller_rating(uid))['tier'],
                'children': child_nodes,
                'stats': {
                    'direct_referrals': len(children),
                    'total_network_size': await self._count_network_size(uid),
                    'network_revenue_30d': await self._get_network_revenue(uid, days=30)
                }
            }
        
        return await build_tree(user_id, 0)
    
    async def detect_pyramid_scheme_risk(self) -> List[Dict]:
        """
        AI檢測潛在違法傳銷行為
        """
        risks = []
        
        # 1. 檢查招募導向 (而非銷售導向)
        query = """
        SELECT u.id, u.display_name,
               COUNT(DISTINCT r.id) as recruits,
               COUNT(DISTINCT t.id) as sales,
               SUM(t.amount) as sales_volume
        FROM users u
        LEFT JOIN referrals r ON u.id = r.referrer_id
        LEFT JOIN transactions t ON u.id = t.seller_id AND t.created_at > NOW() - INTERVAL '30 days'
        GROUP BY u.id
        HAVING COUNT(DISTINCT r.id) > 10 AND (COUNT(DISTINCT t.id) = 0 OR SUM(t.amount) < 1000)
        """
        
        suspicious_users = await self.db.execute(query)
        for row in suspicious_users:
            risks.append({
                'type': 'recruitment_focused',
                'user_id': row.id,
                'risk_score': 0.9,
                'details': f"High recruitment ({row.recruits}) with low sales ({row.sales})"
            })
        
        # 2. 檢查異常資金流
        # ... 更多檢測邏輯
        
        return risks
