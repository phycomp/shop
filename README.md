# 虔城宗教信徒商城 (Qiancheng Religious Marketplace)

以 Tornado + Tornado UI (UIModule) 開發的電商平台，強化宗教信仰優勢，同時允許無宗教者進入瀏覽與購買。

## 功能對應規格

1. **信仰優勢**：已驗證信徒 (`faith_verified`) 可上架商品/經營自有品牌，享有商品上架優惠 (`faith_discount`)；無宗教者可進入商城瀏覽與購買，但無法上架。
2. **AI 智能合規**：`services/compliance.py` 關鍵字/規則審核，自動上下架 (`is_active`)。
3. **金流**：`services/payment.py` 抽象介面，支援 mock/Stripe/LINE Pay/ECPay。
4. **商品/服務**：`product_type` 支援 `product` 與 `service`（物流、載人、清洗等）。
5. **評論與 T 幣**：完成訂單可評論，賣家獲得 T 幣；累積達標成為信賴商家。
6. **統計圖表 API**：`/api/analytics` 按年月統計訂單/營收/分類/使用者成長，前端 Chart.js。
7. **交易回溯**：`audit_log` + `transactions` 記錄所有操作。
8. **上下線推薦**：推薦碼 (`referral_code`) 註冊獎勵 T 幣，個人化推薦。
9. **旅遊規劃**：宗廟/名勝/素食餐廳地圖座標，行程建立。
10. **社群 API**：LINE/WhatsApp/Facebook/Instagram 廣播佇列。

## 啟動

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python app.py  # http://localhost:8888
```

## 測試

```bash
pytest tests/
```