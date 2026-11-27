# 虔城宗教信徒商城 — 定價與 T 幣策略說明

## 1. faith_discount 定價策略

### 1.1 機制
- `products.faith_discount` 為賣家設定的信徒專屬折扣百分比（0–100）。
- 結帳時，僅 `faith_verified` 買家可享折扣（`handlers/cart.py`、`handlers/order.py`）：
  ```
  effective_price = price * (1 - faith_discount / 100)
  ```
- 無宗教買家以原價購買。

### 1.2 建議區間
| 商品類型 | 建議 faith_discount | 說明 |
|---|---|---|
| 宗教用品/平安符 | 5%–10% | 信仰優勢，非全面降價 |
| 自有品牌文創 | 10%–15% | 建立 believers 忠誠 |
| 服務（物流/載人/清洗） | 5%–8% | 服務業者薄利 |
| 促銷加碼期 | +10%（平台補貼） | 上線前 30 天 |

### 1.3 賣家引導
- 後台商品表單提供 faith_discount 欄位，預設 0。
- 行銷素材鼓勵 believers 賣家設定 5%–15%，以 faith_discount 作為差異化賣點。
- 平台不強制，但 faith_discount > 0 的商品在 believers 買家首頁推薦優先排序（`services/referral.recommended_products`）。

---

## 2. T 幣 (Tcoin) 價值設計

### 2.1 發放規則
- `TCOIN_PER_REVIEW = 10`（config.py）。
- 完成訂單後買家評論，賣家獲得 T 幣：`amount = 10 + max(0, (rating - 3) * 5)`。
  - 1 星：10 T 幣
  - 3 星：10 T 幣
  - 5 星：20 T 幣
- 推薦碼註冊：推薦人 +20 T 幣（`services/referral.register_referral`）。
- 朝聖行程建立：建議 +5 T 幣（行銷活動，需開發支援）。

### 2.2 信賴商家門檻
`TCOIN_TRUSTED_THRESHOLD = 100` T 幣，且：
- 評論數 ≥ 5
- 平均評分 ≥ 4.0
- T 幣餘額 ≥ 100

達標後 `is_trusted_merchant = 1`，獲得徽章與搜尋排序加權。

### 2.3 T 幣用途（內部流通，非現金）
為避免金融合規風險，T 幣不直接折抵現金，用途：
1. **曝光加權**：信賴商家商品在 believers 買家首頁優先展示。
2. **首頁推薦位**：T 幣兌換限時推薦位。
3. **運費折抵券**：T 幣兌換運費優惠券。
4. **未來（需法務評估）**：T 幣兌換商品折扣券。

### 2.4 T 幣價值主張（行銷包裝）
「交易有溫度，信任有價值。」
- 買家：評論即貢獻，幫助其他 believers 辨識好賣家。
- 賣家：服務品質 → T 幣 → 信賴商家 → 更多訂單。
- 平台：T 幣作為信任訊號，降低買家決策成本。

---

## 3. 上線促銷活動

### 3.1 「虔城啟航」（首 30 天）
- 新註冊 faith_verified 賣家前 5 筆商品 faith_discount 加碼 +10%（平台補貼）。
- 目標：快速累積 believers 賣家與商品。

### 3.2 「推薦雙享」
- 推薦人 + 被推薦人各得 20 T 幣。
- 被推薦人首次購買後，推薦人再 +10、被推薦人 +10。
- 透過 LINE/WhatsApp 一鍵分享推薦連結（含 referral_code）。

### 3.3 「朝聖首航」
- 建立旅遊行程贈 5 T 幣；完成朝聖打卡照片分享再 +10。
- 目標：啟動旅遊模組與 UGC。

### 3.4 節慶促銷（中元/媽祖誕辰/佛誕）
- believers 專屬 faith_discount 加碼；LINE OA 推播；社群廣播。
- 目標：季節性回購。

---

## 4. 定價原則

1. ** believers 優勢不等於全面低價**：faith_discount 僅 believers 可享，無宗教買家原價，保護賣家毛利。
2. **T 幣非現金**：避免金融合規風險，定位為信任/權益點數。
3. **AI 合規**：商品上架需通過 AI 審核，維持品質與宗教文化合規。
4. **服務類商品**：物流/載人/清洗以時段/距離計價，faith_discount 較低（5%–8%）。
