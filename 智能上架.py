#### 2. AI智能合規引擎 (AI Compliance Engine)


# services/ai_compliance_engine.py
import tensorflow as tf
from transformers import pipeline
import cv2
import numpy as np
from typing import Dict, List, Tuple
import asyncio

class AIComplianceEngine:
    """智能法規判讀與自動上下架系統"""

    def __init__(self):
        # 加載多模態審核模型
        self.text_classifier = pipeline("text-classification",
                                       model="unitary/toxic-bert")
        self.image_classifier = tf.keras.models.load_model('models/product_safety.h5')
        self.ocr_engine = pipeline("ocr", model="microsoft/trocr-base-printed")

        # 違規關鍵詞庫 (多語言)
        self.violation_keywords = {
            'illegal_items': ['毒品', '槍械', '偽鈔', '盜版', '象牙', '犀牛角'],
            'religious_inappropriate': ['褻瀆', '污穢', '血祭', '邪教儀式'],
            'medical_claims': ['治癒癌症', '神蹟治療', '保證痊癒', '取代藥物'],
            'financial_fraud': ['保證獲利', '穩賺不賠', '投資報酬率100%', '傳銷']
        }

        # 法規資料庫
        self.regulations = self._load_regulations()

    async def analyze_product(self, product_data: Dict) -> Dict:
        """
        全面商品合規分析
        回傳: {
            'is_compliant': bool,
            'confidence_score': float,
            'violations': List[Dict],
            'auto_action': str,  # 'approve', 'reject', 'manual_review'
            'reasoning': str
        }
        """
        results = {
            'text_analysis': await self._analyze_text(product_data),
            'image_analysis': await self._analyze_images(product_data.get('images', [])),
            'price_analysis': self._check_price_compliance(product_data),
            'category_analysis': self._validate_category(product_data),
            'seller_credibility': await self._check_seller_history(product_data['seller_id'])
        }

        # 綜合評分
        final_score = self._calculate_compliance_score(results)

        action = self._determine_action(final_score, results)

        return {
            'is_compliant': final_score > 0.8,
            'confidence_score': final_score,
            'violations': self._aggregate_violations(results),
            'auto_action': action,
            'reasoning': self._generate_reasoning(results),
            'detail_report': results
        }

    async def _analyze_text(self, product_data: Dict) -> Dict:
        """NLP文本合規分析"""
        text_to_check = f"{product_data.get('name', '')} {product_data.get('description', '')}"

        # 1. 違規關鍵詞檢測
        violations = []
        for category, keywords in self.violation_keywords.items():
            for keyword in keywords:
                if keyword in text_to_check:
                    violations.append({
                        'type': category,
                        'keyword': keyword,
                        'severity': 'high' if category in ['illegal_items', 'financial_fraud'] else 'medium'
                    })

        # 2. AI語義理解
        toxicity_result = self.text_classifier(text_to_check[:512])

        # 3. 醫療聲稱檢測 (使用專門模型)
        medical_claims = self._detect_medical_claims(text_to_check)

        return {
            'toxicity_score': toxicity_result[0]['score'],
            'violations_found': violations,
            'medical_claims_detected': medical_claims,
            'is_religious_appropriate': len([v for v in violations if v['type'] == 'religious_inappropriate']) == 0
        }

    async def _analyze_images(self, image_urls: List[str]) -> Dict:
        """計算機視覺圖片審核"""
        violations = []
        nsfw_score = 0
        violence_score = 0

        for url in image_urls:
            # 下載並處理圖片
            img = await self._download_image(url)
            if img is None:
                continue

            # AI模型預測
            predictions = self.image_classifier.predict(img)

            # 檢測違規內容
            if predictions['nsfw'] > 0.7:
                nsfw_score = max(nsfw_score, predictions['nsfw'])
                violations.append({'type': 'nsfw', 'confidence': predictions['nsfw']})

            # OCR檢測圖片中的違規文字
            ocr_text = self.ocr_engine(img)
            text_violations = await self._analyze_text({'name': '', 'description': ocr_text})
            violations.extend(text_violations['violations_found'])

        return {
            'nsfw_score': nsfw_score,
            'violations': violations,
            'image_quality_score': self._assess_image_quality(img) if img else 0
        }

    def _determine_action(self, score: float, details: Dict) -> str:
        """智能決策：自動通過、人工審核、自動下架"""
        if score > 0.95:
            return 'approve'  # 高置信度自動通過
        elif score < 0.3 or any(v['severity'] == 'high' for v in details['text_analysis']['violations_found']):
            return 'reject'   # 明顯違規自動拒絕
        else:
            return 'manual_review'  # 邊界案例人工審核

    async def continuous_monitoring(self):
        """持續監控已上架商品"""
        while True:
            # 定期重新掃描活躍商品
            active_products = await self._get_active_products()
            for product in active_products:
                result = await self.analyze_product(product)
                if result['auto_action'] == 'reject':
                    await self._auto_delist(product['id'], result['reasoning'])
                elif result['auto_action'] == 'manual_review':
                    await self._flag_for_review(product['id'], result)

            await asyncio.sleep(3600)  # 每小時檢查一次
