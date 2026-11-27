# 工程標準 — 虔城宗教信徒商城 (Qiancheng Mall)

> 適用範圍：`/home/sam/軟體/qiancheng-mall/` 全部 Python/Tornado 程式碼、模板、測試。
> 目標：統一 coding standard、目錄結構、命名、錯誤處理、日誌、安全、測試、資料庫遷移。

---

## 1. 目錄結構規範

```
qiancheng-mall/
├── app.py                  # 應用程式組裝與路由註冊
├── config.py               # 設定（僅從 env 讀取 secret）
├── handlers/               # HTTP handler（薄層，不含業務邏輯）
│   ├── base.py
│   └── ...
├── services/               # 業務邏輯與外部整合
├── models/                 # 資料存取 (repository) + 領域物件
│   └── db.py
├── ui_modules/             # Tornado UIModule
├── templates/              # Tornado templates
├── static/                 # css/js/images
├── migrations/             # Alembic migrations
├── tests/                  # pytest
├── docs/                   # 架構/標準/ADR
└── requirements.txt
```

規則：
- handler 不直接寫 SQL；透過 `models/` 或 `services/`。
- 服務層不 import handler。
- `models/db.py` 為唯一 DB 連線入口。

---

## 2. 命名規範

- 模組/檔案：`snake_case.py`。
- 類別：`PascalCase`（Handler 以 `XxxHandler` 結尾）。
- 函式/變數：`snake_case`。
- 常數：`UPPER_SNAKE_CASE`（置於 config.py 或模組頂端）。
- 資料表/欄位：`snake_case`；布林欄位 `is_*`/`has_*`。
- 路由：kebab-case 或小寫 path（`/product/new`）。
- 測試檔：`test_<module>.py`；測試函式 `test_<behavior>`。

---

## 3. Coding Standard (Python)

- 遵循 PEP 8；行長 100 字元。
- 格式化：`black`；lint：`ruff`；型別：`mypy`（漸進式）。
- 必須 type hints 於 public function。
- 禁止裸 `except:`；使用具體例外；必要時 `except Exception` 並記錄。
- 禁止 `print` 於 production code；使用 `logging`。
- 禁止 SQL 字串拼接欄位名；欄位更新需白名單。
- 所有查詢必須參數化。
- 禁止在 handler 直接 `int()/float()` 未防護；使用 `parse_int/parse_float` helper。
- Import 順序：stdlib / third-party / local，各組空行分隔。

---

## 4. 錯誤處理規範

- Handler 層：業務錯誤拋 `tornado.web.HTTPError(status_code, reason)`；未預期錯誤交由 Tornado 預設 500 handler。
- Service 層：定義領域例外 `DomainError`、`NotFoundError`、`ValidationError`、`ConflictError`，handler 轉換為 HTTPError。
- DB 層：transaction 失敗必須 rollback 並重新拋出；不得吞例外。
- 對外 API 回應統一：
  ```json
  {"ok": true, "data": ...}
  {"ok": false, "error": {"code": "...", "message": "..."}}
  ```
- 使用者輸入錯誤回 400；未授權 401/403；不存在 404；衝突 409。

---

## 5. 日誌規範

- 使用 `logging.getLogger(__name__)`；根設定於 `app.py`。
- 格式：`%(asctime)s %(levelname)s %(name)s %(message)s`（生產 JSON 格式）。
- 等級：DEBUG/INFO/WARNING/ERROR/CRITICAL。
- 必須記錄：登入成功/失敗、付款結果、合規決策、admin 操作、例外。
- 禁止記錄密碼、cookie secret、完整 token。
- Request ID：middleware 注入 `X-Request-ID` 並寫入 log context。

---

## 6. 安全性標準

### 6.1 設定
- `COOKIE_SECRET` 必須由 env 提供；缺失時啟動失敗（不使用預設弱值）。
- `DEBUG` 預設 False。
- Cookie：`secure=True`（生產）、`httponly=True`、`samesite="Lax"`、`expires_days` 設定。

### 6.2 認證/授權
- 密碼：bcrypt 或 argon2（cost factor ≥ 12）；禁止 SHA-256/MD5。
- 所有 admin 端點需 `@require_role("admin")`。
- 資源存取必須所有權檢查（buyer/seller/admin）。
- 登出使用 POST + xsrf。

### 6.3 資料庫
- 所有 SQL 參數化。
- 欄位更新白名單。
- 交易邊界明確；庫存/餘額更新使用條件更新或鎖。

### 6.4 輸入驗證
- 建立 `utils/validation.py`：`parse_int`, `parse_float`, `require_str`，範圍檢查。
- faith_discount ∈ [0,100]；price > 0；stock ≥ 0；qty ≥ 1；rating ∈ [1,5]。

### 6.5 Web
- xsrf_cookies=True 全域啟用；所有 POST form 含 `_xsrf`。
- Tornado template autoescape 啟用（預設）；避免未轉義輸出。
- 速率限制：登入/註冊/IP 維度。

---

## 7. 資料庫與 Migration

- 使用 Alembic 管理 schema；migration 檔納入 git。
- 啟動時執行 `alembic upgrade head`（或部署流程）。
- 索引：見 architecture-review §5.3。
- SQLite 開發環境啟用 WAL：`PRAGMA journal_mode=WAL`。
- 生產使用 PostgreSQL；連線池（min/max）。
- 備份：每日 dump + WAL archive。

---

## 8. 測試標準

- 框架：pytest；覆蓋率目標 ≥ 70%（核心服務 ≥ 90%）。
- 測試隔離：每個測試使用獨立 temp DB（如現有 test）。
- 必須測試：auth flow、compliance、order placement、inventory、authorization (IDOR)、input validation。
- 命名：`test_<module>_<behavior>`。
- CI：push/PR 自動跑 pytest + ruff + black --check。

---

## 9. Git / PR / Review

- 分支：`feature/<ticket>-<slug>`、`fix/<ticket>-<slug>`。
- Commit：Conventional Commits (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`)。
- PR 必須：描述、測試結果、風險評估；至少 1 位 reviewer approve。
- Architect 審查：跨模組/安全/DB 變更需 Architect approve。
- 禁止直接 push master。

---

## 10. API / 回應契約

- REST 路徑：`/api/v1/...`。
- JSON 欄位 `snake_case`。
- 分頁：`?page=&page_size=`，回應含 `total`。
- 錯誤碼：`INVALID_INPUT`、`UNAUTHORIZED`、`FORBIDDEN`、`NOT_FOUND`、`CONFLICT`、`INTERNAL_ERROR`。

---

## 11. 可觀測性

- 健康檢查：`/healthz`（DB 連線 + 基本狀態）。
- Metrics：請求計數/延遲/錯誤率（Prometheus 格式）。
- 告警：5xx 率、登入失敗峰值、DB 錯誤。

---

## 12. 變更管理

- 新增依賴需 justification + 安全審查。
- 設定變更需更新 `docs/` 與 README。
- 安全相關變更需 Architect + CEO 核准。

---

_本文件為 living document，隨專案演進更新。_
