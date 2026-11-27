# 虔城宗教信徒商城 — 首批社群廣播文案模板

> 對應平台：LINE / WhatsApp / Facebook / Instagram（config.SOCIAL_PLATFORMS）  
> 技術觸發：`POST /social/broadcast/{product_id}` → `services.social_api.broadcast_product()` 佇列 4 平台貼文（payload: title/price/url/image）。  
> 自訂文案：可直接 `queue_post(product_id, platform, payload)` 寫入自訂 payload，或在平台後台手動發布本模板。

---

## 通用變數

- `{product_title}` 商品名稱
- `{price}` 價格（NT$）
- `{faith_discount}` 信徒折扣 %
- `{url}` 商品連結 `/product/{id}`
- `{image}` 商品圖
- `{seller}` 賣家名稱
- `{code}` 推薦碼
- `{temple}` 廟宇/名勝名稱

---

## A. LINE 官方帳號（OA）

**字數建議**：≤ 500 字，含 1 張圖 + 1 個 CTA 按鈕。

### A1 商品新上架
```
【虔城新上架】{product_title}
售價 NT${price}
信徒專屬 faith_discount {faith_discount}% OFF 🙏

由信賴商家 {seller} 供應，AI 合規審核通過 ✅
👉 立即查看：{url}

分享推薦碼 {code}，好友註冊雙方各得 20 T 幣！
```

### A2 服務類（物流/載人/清洗）
```
【虔城服務】{product_title}
NT${price} 起，由已驗證信徒 {seller} 提供
✅ 服務完成可評論，賣家獲得 T 幣獎勵
👉 預約：{url}
```

### A3 朝聖旅遊
```
【虔城朝聖路線】{temple} + 素食美食一日遊
地圖規劃、行程建立，完成打卡贈 T 幣 🎁
👉 規劃行程：/travel
```

### A4 推薦碼邀請
```
🙏 邀請你加入虔城宗教信徒商城
輸入我的推薦碼 {code}，雙方各得 20 T 幣
 believers 上架自有品牌，享有 faith_discount
👉 註冊：/register?ref={code}
```

---

## B. WhatsApp Business（廣播）

**字數建議**：≤ 1024 字，純文字 + 連結，避免過多 emoji。

### B1 商品新上架
```
虔城宗教信徒商城 — 新商品上架
{product_title}
價格：NT${price}
信徒折扣：{faith_discount}%
賣家：{seller}（AI 合規審核通過）
連結：{url}

推薦好友註冊，雙方各得 20 T 幣。推薦碼：{code}
```

### B2 服務預約
```
虔城服務預約
{product_title} — NT${price}
提供者：{seller}
完成服務後可評論，賣家獲得 T 幣獎勵
預約連結：{url}
```

### B3 節慶促銷（中元/媽祖誕辰/佛誕）
```
虔城節慶專屬
{product_title} 信徒專屬 faith_discount {faith_discount}% OFF
活動期間限定，數量有限
立即選購：{url}
推薦碼 {code} 分享好友，雙方各得 T 幣
```

---

## C. Facebook（粉絲頁/社團）

**字數建議**：≤ 2000 字，含 1–3 張圖，hashtag 5–10 個。

### C1 商品新上架（含故事）
```
🙏 虔城宗教信徒商城｜新商品上架

{product_title}
💰 NT${price}（ believers faith_discount {faith_discount}%）
👤 賣家：{seller}（AI 合規審核通過 ✅）

這是由已驗證信徒上架的自有品牌商品，每筆交易完成後可評論，
賣家累積 T 幣達標即成為「信賴商家」，讓你買得安心。

👉 立即查看：{url}

#虔城宗教信徒商城 #faith_discount #信賴商家 #T幣 #宗教文化 #素食 #朝聖之旅
# believers #temple #religious #shopping
```

### C2 宗教文化內容貼文
```
📖 【宗教文化小知識】
{content_snippet}

虔城不只賣商品，更串起 believers、廟方與文化。
 believers 可上架自有品牌、享有 faith_discount；
一般消費者也能輕鬆瀏覽購買。

👉 探索虔城：/
#宗教文化 #虔城 # believers #廟宇 #素食
```

### C3 信賴商家榜單
```
🏆 本月信賴商家榜單
恭喜以下 believers 賣家累積 T 幣達標，成為信賴商家！
1. {seller1}
2. {seller2}
3. {seller3}

想成為信賴商家？上架商品、服務好買家、累積 T 幣即可。
👉 開始上架：/product/new

#信賴商家 #T幣 #虔城 # believers
```

---

## D. Instagram（貼文/Reels）

**字數建議**：caption ≤ 2200 字，hashtag 10–20 個，正方形/4:5 圖。

### D1 商品貼文
```
🙏 虔城新上架
{product_title}
NT${price} ｜ believers faith_discount {faith_discount}% OFF

由信賴商家 {seller} 供應 ✅ AI 合規審核
每筆交易評論累積 T 幣，賣家達標成為信賴商家 🏆

🔗 連結在 bio：{url}

#虔城宗教信徒商城 #faith_discount #信賴商家 #T幣 #宗教用品 # believers
#temple #religious #shopping #vegan #pilgrimage #taiwan
```

### D2 朝聖 Reels 腳本（15–30 秒）
```
[0–3s] 鏡頭：廟宇全景 + 文字「虔城朝聖路線」
[3–8s] 鏡頭： believers 點香/祈福 + 文字「 believers 上架自有品牌」
[8–15s] 鏡頭：商品展示 + 文字「faith_discount 信徒專屬」
[15–22s] 鏡頭：素食餐廳 + 文字「朝聖之旅 + 素食」
[22–30s] 鏡頭：T 幣徽章 + 文字「交易有溫度，信任有價值」+ CTA「連結在 bio」

Caption:
🙏 虔城宗教信徒商城｜ believers 的信仰電商
 believers 上架自有品牌、faith_discount 專屬優惠
朝聖路線 + 素食餐廳 + T 幣信任機制
👉 連結在 bio

#虔城 # believers #temple #pilgrimage #vegan #faith #shopping
```

### D3 推薦碼貼文
```
🎁 邀請好友，雙方各得 20 T 幣
輸入我的推薦碼 {code} 註冊虔城
 believers 可上架自有品牌、享有 faith_discount
一般消費者也能輕鬆瀏覽購買 🛒

🔗 連結在 bio：/register?ref={code}

#虔城 #推薦碼 #T幣 # believers #shopping #referral
```

---

## payload 對應（SocialBroadcastHandler）

`broadcast_product(product)` 產生：
```json
{"title": "{product_title}", "price": {price}, "url": "/product/{id}", "image": "{image_url}"}
```
如需自訂文案，請在 `services/social_api.py` 擴充 `queue_post()` 或在平台後台手動發布上述模板。

---

## 發布節奏（首月）

| 週 | LINE | WhatsApp | Facebook | Instagram |
|---|---|---|---|---|
| W1 | A1×2, A4 | B1, B4 | C1×2, C2 | D1×3, D3 |
| W2 | A1, A2, A3 | B1, B2 | C1, C3 | D1, D2 |
| W3 | A1, A4 | B3 | C2, C1 | D1, D3 |
| W4 | A2, A3 | B1, B2 | C3, C1 | D2, D1 |
