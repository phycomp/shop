#### 5. T幣經濟與評價系統 (T-Coin Economy & Reputation)

# services/t_coin_economy.py
from sqlalchemy import func
from typing import Dict, List
import math

class TCoinEconomy:
    """
    T幣：系統內部流通的信仰積分與信譽證明
    """
    
    def __init__(self):
        self.minting_rules = {
            'transaction_complete': 10,      # 完成交易
            'positive_review': 50,           # 獲得好評
            'photo_review': 20,              # 附圖評價
            'religious_verification': 100,   # 宗教認證
            'pilgrimage_participation': 200, # 參與朝聖
            'referral_success': 30,          # 成功推薦
            'dispute_resolution_fair': 50    # 公正處理爭議
        }
        
        self.burning_rules = {
            'platform_fee_discount': 1,      # 1 T幣 = 1% 手續費折扣
            'featured_listing': 100,         # 商品置頂
            'verification_badge': 500,       # 信譽徽章
            'priority_support': 50,          # 優先客服
            'pilgrimage_discount': 10        # 朝聖折扣 (每10幣折1%)
        }
    
    async def mint_t_coin(self, user_id: int, action: str, metadata: Dict = None) -> Dict:
        """鑄造T幣"""
        amount = self.minting_rules.get(action, 0)
        if amount == 0:
            return {'status': 'invalid_action'}
        
        # 計算信仰加成
        user = await self._get_user(user_id)
        multiplier = user.faith_identity.faith_level * 0.2 if user.faith_identity else 0
        final_amount = int(amount * (1 + multiplier))
        
        # 創建T幣記錄
        t_coin_tx = await self._create_transaction({
            'type': 'mint',
            'user_id': user_id,
            'amount': final_amount,
            'action': action,
            'metadata': metadata,
            'faith_bonus': multiplier > 0
        })
        
        # 更新用戶餘額
        await self._update_balance(user_id, final_amount)
        
        return {
            'status': 'success',
            'amount': final_amount,
            'tx_id': t_coin_tx.id,
            'new_balance': await self._get_balance(user_id)
        }
    
    async def calculate_seller_rating(self, seller_id: int) -> Dict:
        """
        多維度賣家評分算法
        """
        # 取得所有交易與評價
        transactions = await self._get_seller_transactions(seller_id)
        reviews = await self._get_seller_reviews(seller_id)
        
        if not transactions:
            return {'score': 0, 'tier': 'new', 'metrics': {}}
        
        # 1. 交易完成率
        completed = len([t for t in transactions if t.status == 'completed'])
        completion_rate = completed / len(transactions)
        
        # 2. 評價分析 (使用NLP情感分析)
        review_scores = []
        for review in reviews:
            base_score = review.rating  # 1-5星
            
            # 評價品質加權
            quality_multiplier = 1.0
            if review.has_photo:
                quality_multiplier += 0.2
            if review.detailed_description:
                quality_multiplier += 0.3
            if review.verified_purchase:
                quality_multiplier += 0.5
            
            # 買家信譽加權
            buyer_weight = min(review.buyer.t_coin_balance / 1000, 2.0) + 1
            
            weighted_score = base_score * quality_multiplier * buyer_weight
            review_scores.append(weighted_score)
        
        avg_review_score = sum(review_scores) / len(review_scores) if review_scores else 3
        
        # 3. 爭議率
        disputes = len([t for t in transactions if t.dispute_status])
        dispute_rate = disputes / len(transactions)
        
        # 4. 回應速度
        avg_response_time = await self._calculate_response_time(seller_id)
        response_score = max(0, 5 - (avg_response_time / 24))  # 24小時內5分
        
        # 5. 宗教貢獻度
        faith_contribution = 0
        if seller.faith_identity and seller.faith_identity.verification_status == 'verified':
            faith_contribution = seller.faith_identity.faith_level * 0.5
        
        # 綜合評分算法 (0-100)
        final_score = (
            completion_rate * 25 +
            (avg_review_score / 5) * 30 +
            (1 - dispute_rate) * 20 +
            (response_score / 5) * 15 +
            faith_contribution * 10
        )
        
        # 等級判定
        tier = self._determine_tier(final_score)
        
        # 獎勵T幣
        if tier in ['gold', 'platinum', 'diamond']:
            await self.mint_t_coin(seller_id, 'tier_achievement', {'tier': tier})
        
        return {
            'score': round(final_score, 2),
            'tier': tier,
            'metrics': {
                'completion_rate': round(completion_rate * 100, 1),
                'average_rating': round(avg_review_score, 2),
                'dispute_rate': round(dispute_rate * 100, 1),
                'response_score': round(response_score, 2),
                'faith_contribution': faith_contribution
            },
            't_coin_earned_this_month': await self._calculate_monthly_earning(seller_id)
        }
    
    def _determine_tier(self, score: float) -> str:
        if score >= 90: return 'diamond'      # 鑽石級：免手續費 + 專屬客服
        if score >= 80: return 'platinum'     # 白金級：手續費3折
        if score >= 70: return 'gold'         # 黃金級：手續費5折
        if score >= 60: return 'silver'       # 白銀級：手續費8折
        if score >= 40: return 'bronze'       # 青銅級：標準費率
        return 'new'                          # 新手：較高保證金要求
