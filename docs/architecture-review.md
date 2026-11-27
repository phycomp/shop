# 虔城商城架構審查（更新）

> 更新時間：2026-11-27。本版補上 box.simular.ai 實際部署、本機 LLM 連線/壓力測試與裁決。

## 現況摘要

- **主入口**：`app.py`（Tornado Application，32 條路由，單進程）。
- **UI**：Tornado UI Modules（8 個：ProductCard、NavBar、Flash、FaithBadge、CartBadge、PaymentSelector、KpiCard、AiChat），模板 20+，Chart.js 本地化至 `static/js/chart.umd.min.js`。
- **資料層**：SQLite + `models/db.py` 的 `CREATE TABLE IF NOT EXISTS` + `ALTER TABLE` 補欄位（無版本化 migration）。
- **服務層**：支付閘道抽象、產品同步、分析/盈利試算、本地 LLM（Ollama / OpenAI 相容雙協定）、社群 mock 廣播、合規規則、metrics。
- **測試**：本機 `15 passed + 14 warnings + 17 subtests`（OpenAI 相容層修改後）；box 上 `18 passed + 17 subtests`（`test_http.py` + `test_basic.py`）。E2E 腳本需手動啟動伺服器 + 種子帳號後執行。

## 五大功能成熟度

| 功能 | 狀態 | 關鍵證據 |
|---|---|---|
| 本地 LLM 入口（查詢/回覆） | 已實作 | `handlers/llm.py`、`services/llm.py`、`/chat`、`/api/llm/chat`、AiChat UI Module；支援 Ollama `/api/chat` 與 OpenAI `/v1/chat/completions`（`LLM_API_STYLE=auto` 依 base URL 結尾 `/v1` 自動判定）；逾時/失敗回 503。 |
| 新產品自動更新至商城 | 已實作 | `services/product_sync.py`、`/api/products/sync`；規則合規 + 可選 LLM 判讀、同標題更新不重複、審核通過自動社群廣播、寫稽核。 |
| 金流整合 | 已實作（mock 真實可跑；外部 provider 需金鑰） | `services/payment.py`、`handlers/payment.py`；未設金鑰時明確失敗、Stripe webhook 驗簽、idempotency key、付款失敗回補庫存。 |
| 年度 revenue 盈利規劃 | 已實作（假說試算） | `services/analytics.py` 的 `monthly_profit`/`linear_forecast`/`revenue_plan`、`/revenue`、`/api/revenue/plan`、`/api/analytics?kind=profit\|forecast`；明確標註「假說，非實績」。 |
| Tornado + Tornado UI Modules | 已實作 | `app.py` 註冊 8 個 UIModule；模板 4+ 處使用 module；Chart.js 本地化，無外部 CDN 依賴。 |

## 已修補安全項（P0）

| 項目 | 處理 |
|---|---|
| `COOKIE_SECRET` 預設弱值 | 生產模式未設定即 `RuntimeError`；DEBUG 才允許 dev 值。 |
| 密碼無 salt | 改 PBKDF2-HMAC-SHA256 + 隨機 salt；舊 SHA-256 登入自動升級。 |
| Admin 端點無角色檢查 | `AdminBaseHandler`：DB `is_admin` 或 `ADMIN_USERNAMES` 名單。 |
| 訂單 IDOR | 訂單詳情/狀態變更需為買方或賣方。 |
| 訂單狀態機 | `ALLOWED_TRANSITIONS` 阻擋非法轉換。 |
| logout 用 GET | 改 POST + 導覽列表單。 |
| analytics API 無驗證 | `/api/analytics` 加 `@authenticated`。 |

## Box 部署狀態（2026-11-27 完成）

- Box：`cb-8cd354d50c11`（`main`），image `sbxdesk:v32`，`upgrade_available=false`，狀態 `running`。view_url：`https://box.simular.ai/box/cb-8cd354d50c11/live`。
- 部署方式：tar.gz → base64 → 11 個 16KB 分塊，經 `write_file` 上傳後在 box 端 `cat` + `base64 -d` 還原；**rt.tar.gz sha256 `d3c0995d…831c1` 本機/box 一致**。分塊上傳曾因 content 結尾遺失 1 byte 失敗，改由 execute 內 fetch localhost HTTP server 取得精確內容後成功。
- 目標路徑：`/workspace/qiancheng-mall`（解壓含 `app.py`、`logging_config.py`、`config/`、`handlers/`、`services/`、`models/`、`templates/`、`static/`、`tests/`、`ui_modules/`、`docs/`）。
- 執行環境：`python3 -m venv .venv`（先 `sudo apt-get install python3.12-venv`），`pip install tornado==6.6.1`；`requirements.txt` 僅 `tornado>=6.4`。
- `.env`（`chmod 600`）：`APP_ENV=production`、`DEBUG=0`、`PORT=8888`、`DB_PATH=/workspace/qiancheng-mall/data/mall.db`、`COOKIE_SECRET=<openssl rand -hex 32>`（64 hex，不入 repo）、`LLM_BASE_URL=http://127.0.0.1:11434`、`LLM_MODEL=llama3:8b`、`LLM_API_STYLE=auto`、`LLM_MAX_TOKENS=256`。**未寫任何金流金鑰**。
- 啟動：`setsid nohup ./.venv/bin/python app.py > logs/app.log 2>&1 &`，pid 記錄於 `/workspace/.deploy/mall.pid`；監聽 `0.0.0.0:8888`。
- 上線後驗證（均 200/如預期）：
  - `/health` → `{"status":"ok","db":true,...}`
  - `/` → 200（1023 bytes）
  - `/api/payment/methods` → `{"mock":true,"stripe":false,"linepay":false,"ecpay":false}`
  - `/api/llm/status` → `{"ok":true,"model":"llama3:8b","api_style":"ollama","configured_api_style":"auto","max_tokens":256}`
  - `/revenue` 未登入 → 302；`/api/products/sync` GET → 405（正确方法限制）
  - box 上 unit 測試 18/18 + 17 subtests 通過。
- 已知限制：E2E 腳本在 box 上的 collection 錯誤為環境性（正式 DB 無種子帳號 alice → 403；box 無 Ollama → `/api/llm/chat` 503），**非程式缺陷**；`test_http.py`/`test_basic.py` 全綠。

## 本機 LLM 連線與壓力測試（最终结果）

### qiskit-granite — 可接入 ✅

- 端點：`http://127.0.0.1:8002/v1`，model id `qiskit-granite`（llama.cpp b12803 + `granite-3.3-8b-qiskit.Q4_K_M.gguf`，`CTX=8192 NGL=24`）。
- 連線：`/health` 200、`/v1/models` 200；smoke chat 200、回 "OK"、約 8.6s（冷啟動）。
- 壓力：並發 1/2/4 各 2 請求全數成功；p50 約 0.171/0.188/0.188s、p95 約 0.591/0.387/0.378s；throughput 2.561/5.155/5.263 rps；平均 completion tokens 2；無錯誤。報告：`docs/llm-stress-qiskit.json`。
- 商城 adapter 驗證（`services.llm.chat`，`LLM_API_STYLE=auto`）：`/v1` 自動判定 `openai` 相容層，回 `ok=true`、`model=qiskit-granite`、`reply="OK"`。報告：`docs/llm-adapter-verify.json`。
- 注意：輸出偏簡短、可能需 RAG／模擬器接線驗證，**不可單憑此模型回答當作電磁/量子結論**。

### glm52（glm-5.2-colibri）— 不可用 ❌

- 端點：`http://127.0.0.1:8000/v1`，model id `glm-5.2-colibri`（colibri `./coli serve`，`--ram 13 --ctx 1024 --ngen 16 --effort minimal`，`COLI_RAM_OVERCOMMIT=1 KVB_FLASH_MB=512 KVB_TILE_MB=256`）。
- 連線：`/health` 200、`/v1/models` 200（HTTP 層可達，但無法完成 chat completion）。
- **adapter 驗證失敗（最終）**：`services.llm.chat()` 以 `LLM_TIMEOUT_SEC=300`、`LLM_MAX_TOKENS=160` 送 `只回覆 OK`，smoke 與並發 2 共 3 個請求**全數在 300.05~300.07s 觸發 client timeout**，回 `ok=false`、`error=LLM 連線失敗：Timeout during request`、空回覆、`api_style=openai`。報告：`docs/llm-stress-glm52.json`。
- engine log 證據：同一個 141-token prefill 在 `+367s` 才到 layer 41/78、`+531.92s` 仍只到 layer 57/78，期間反覆 `Request timed out: TimeoutError`。即使把 timeout 調更高，單次請求也要 >10 分鐘。
- 前次 `tests/stress_llm.py` 曾在 prefill 約 173s 時 engine shutdown（`colibri engine is shutting down`、HTTP 500），無報告。
- 風險：`projected peak 19.5 GB is 6.5 GB OVER the budget`（13GB RAM + 4GB swap）；prefill 極慢、易被 OOM/重啟中斷。**先前「建議 LLM_TIMEOUT_SEC≥300」已證實不足，撤回。**

### inkling-mini — 目前不可達 ❌

- 原驗證路線（2026-11-27 早期）：llama.cpp `b12803` + `Inkling-2-Mini-GGUF:UD-Q4_K_M`，blob `/mnt/d/ollama/models/blobs/sha256-78fcedcf…34ae`（16.6GB）+ mmproj blob，port 8001，`/health` 200、`/v1/models` id `inkling-mini`，`Say OK.` 回 200、`content:"OK"`（約 2.65 tok/s、20.3s wall）。詳見 `/home/sam/skill-reports/inkling-mini-llamacpp-b12803-20261127.md`。
- **現況**：port 8001 無監聽、blob 檔案已消失（`find /mnt/d /home/sam` 找不到 >10G 檔案），服務無法啟動。
- 結論：不可作為目前商城 LLM 後端；需重新拉取 GGUF（約 16.6GB）並重建 llama-server 才能恢復。

### 裁決

- **建議接入 qiskit-granite** 作為商城 LLM 後端（連線穩定、相容層正確、壓力測試通過），但需明確標註其輸出未經 domain 驗證。
- **glm52 不接入**：HTTP 可連線但 3/3 chat 請求在 300s 全數逾時，prefill 531s 仍只到 57/78 層；備援需先換更小模型／更多 offload／更短 prompt 重新評測。
- **inkling-mini 不接入**：服務與 GGUF blob 皆已消失，需重新拉取 16.6GB 模型才能恢復。
- 三模型不得同時跑（VRAM/RAM 有限）：qiskit 約 833 MiB、glm52 約 4 GiB、inkling 約 7.6 GiB（`-ngl 8`）。

## 本機 LLM 部署與測試（2026-11-27 完成）

- 已於本機實際部署並驗證：qiskit-granite（llama.cpp b12803，`CTX=8192 NGL=24`）34s 載入，`/health` 200、`/v1/models` 200，alias `qiskit-granite`。
- 商城 `.env`（`chmod 600`，64-hex 隨機 `COOKIE_SECRET`、無金流金鑰）指向 `LLM_BASE_URL=http://127.0.0.1:8002/v1`、`LLM_MODEL=qiskit-granite`、`LLM_API_STYLE=auto`、`LLM_MAX_TOKENS=128`；app 以 `setsid nohup` 常駐於 port 8888。
- 端點實測：`/api/llm/status` 200（`api_style=openai` 自動判定正確）、`/chat` 200、`POST /api/llm/chat` 帶 xsrf 回 `ok=true, reply=OK, model=qiskit-granite`（1.885s）、併發 4/4 全成功（0.853s）。
- `xsrf_cookies=True`：無 `_xsrf` 的 POST 正確回 403；需先 GET `/login` 取 cookie 再帶 `X-XSRFToken` header。
- unit 測試 `18 passed + 17 subtests`；完整 `tests/` 因 E2E script 需外部 server/webhook key 而 collection 中斷，與 LLM 部署無關。
- 完整報告：`docs/llm-local-deploy-test.json`。注意 box 部署仍用 `11434`（無 Ollama），本機設定未覆蓋 box。

## Domain 交叉核對：RAG／模擬器（2026-11-27 完成）

- 方法：Qiskit Aer（`shots=8192`）與 `Statevector.probabilities_dict` 算出標準答案，本地知識庫（`Qiskit進階範例.md`、`SYSTEM_PROMPT.md`）提供佐證，再逐題比對 qiskit-granite 回答；腳本 `scripts/verify_domain_crosscheck.py`，報告 `docs/llm-domain-crosscheck.json`。
- 結果 **3/5 匹配**：Bell 態答 `0.25/0.75`（正確 `0.5/0.5`，且推導寫成「CNOT 將 |11⟩→|10⟩」為錯）、GHZ 態答 `0.5739/0.4261`（正確 `0.5/0.5`）— 兩題為**數值幻覺**；RZ 相位（`1/2, 1/2`）、Bell 電路語法、4-bit 量化 vs qubit 概念三題正確。
- 5 題中 3 題 `finish_reason=length` 被截斷且出現重複段落；回答偏長且口語化，不適合直接當 domain 結論。
- 評分邏輯曾出現兩個 bug（`0\.5` 匹配 `0.5739` 前綴造成假 MATCH；`bool(gt)` 讓語法題短路成假 MISMATCH），已修正並以 `--rescore` 離線重算；最終如實為 3/5。
- **裁決**：qiskit-granite 可用於连线／格式／概念性問答與程式碼骨架，但**任何數值結果必須經 Aer／Statevector 交叉核對**才能採用；符合 `quantum-llm` skill 對 `PASS` 的定義（僅代表端點可用，不代表答案正確）。

## 商城→本地 LLM 壓力測試（2026-11-27）

- 路徑：商城 `POST /api/llm/chat`（必須帶 XSRF）→ 本地 qiskit-granite（`llama.cpp` llama-server，8002）；固定 prompt「只回覆 OK」，每級請求數 = 併發 × 8，單筆 timeout 180s。腳本 `scripts/stress_local_llm.py`，完整報告 `docs/llm-stress-mall-local.json`（可重跑）。
- 結果：併發 1／2／4／8 各 8／16／32／64 筆，**120/120 成功（全 HTTP 200、reply 非空、ok=true）**；p50 分別 0.158／0.310／0.610／1.229s，p95 0.333／0.320／0.652／1.253s，p99 0.355／0.323／0.653／1.263s，max 0.361／0.324／0.653／1.277s；總耗時分別 1.56／2.49／4.94／9.88s。
- 伸縮性：llama-server 以 `-np 1` 啟動，單一 slot 排隊；併發 8 的 p50 約為併發 1 的 7.8 倍，延遲隨併發線性增加，但無失敗或錯誤日誌命中（app log + LLM log 新增行數中 500／TRACEBACK／連線錯誤皆為 0）。資源快照：LLM RSS 約 3207 MiB、app RSS 約 36 MiB、VRAM 4186 MiB。
- **範圍**：只驗證可用性與延遲，不代表回答正確；domain 正確性見上一節（3/5，兩題數值幻覺）。本機 8002/8888 設定不影響 box 部署。

## 仍需處理（P1）

1. **庫存與訂單一致性**：`create_order` 扣庫存非原子；建議引入交易鎖或 WAL + 序列化交易。
2. **Session/CSRF**：目前依賴 Tornado 預設；需確認 API 端點的 CSRF 策略（webhook 已簽章驗證）。
3. **外部金流**：Stripe/LINE Pay/ECPay 僅骨架；上線前必須用 test key 完成 webhook 對帳與退款流程。
4. **LLM 可靠性**：冷啟動慢、無佇列/降載；建議加暖機與快取，或改接已驗證的 qiskit-granite 常駐服務。
5. **遷移機制**：`_ensure_columns` 方便開發，但正式版需版本化 SQL migration。
6. **觀測性**：`/metrics` 已有基礎；需接結構化日誌、告警與持久化指標。
7. **LLM 網域驗證**：qiskit-granite 的回答需 RAG／電磁模擬器交叉核對；glm52 已判定不可用，不納入驗證流程。
8. **模型檔案生命週期**：inkling-mini blob 消失顯示 `/mnt/d` 掛載不穩定；Critical GGUF 需有 checksum manifest 與異地備援。

## 佈署前檢查（已執行）

- ~~box.simular.ai：hibernated / v31→v32~~ → 已升級 v32、已喚醒、已部署並驗證（見上）。
- 設定 `APP_ENV=production`、`COOKIE_SECRET`；未設金流金鑰（mock only）。
- `.env`、金鑰、SQLite DB、`.venv` 均未納入版本庫。
