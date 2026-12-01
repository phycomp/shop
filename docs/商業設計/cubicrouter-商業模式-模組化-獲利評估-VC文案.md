# cubicrouter 商業模式 / 模組化 / 獲利評估 / VC 文案

> 所有營收、用戶、GMV、ARR 數字除非標註「實際」，否則為**規劃情境**。來源：`/home/sam/temp/model-marketplace/` 知識庫（3D模型商城完整規劃、OpenRouter 規模目標、做法決策備忘錄、cubicrouter spec）。日期基線：2026-11-29/30。

## 1. 定位

**cubicrouter** = OpenRouter 式 3D 模型聚合/路由平台。

- 買方：單一 API/UI 提交需求（圖片/文字/草圖）→ 多 provider 報價 → 選路 → 生成 → 驗證 → 交付。
- 供應商：本地引擎、外部 AI 3D API、創作者成品庫；標準化 `quote/generate/status` 介面接入。
- 平台價值：**驗證品質 + 路由 + failover + 結算**，不是堆未驗證模型數量。

## 2. 商業模式

| 軌道 | 模式 | 收費邏輯 | 階段 |
|---|---|---|---|
| 成品交易 | 市集抽成 | 20–30% take rate（規劃） | 既有商城延伸 |
| 路由按次 | 平台代墊/代收 | 5.5%（規劃，對標 OpenRouter） | Phase 1 |
| BYOK | 使用者自帶 key | 5% 平台費（規劃） | Phase 2 |
| 企業/私有 | 私有部署/專案 | 年約/專案費 | Phase 2+ |
| 增值服務 | 驗證、修復、渲染、授權 | 按次/訂閱 | 持續 |

**反目標**：不做自建基礎 3D 生成模型；不做通用 LLM router；不以「模型數量」作為唯一 KPI。

## 3. 接續開發 cubicrouter 服務（現況→下一步）

### 現況（已觀察到的實作/資產）

- `/home/sam/temp/model-marketplace/marketplace/`：FastAPI MVP，含 `providers.py`、`scoring.py`、`ledger.py`、`validation.py`、`app.py`；Phase 1 local/stub providers、mock ledger、驗證後交付、failover <=2。
- `/home/sam/temp/model-marketplace/docs/superpowers/specs/2026-11-29-openrouter-style-3d-routing-design.md`：設計 spec（做法丙：先甲後乙）。
- `/home/sam/商城/`：既有 Tornado 商城，有 3D 欄位/model-viewer/GLB 靜態資產管線。
- `/home/sam/渲染邏輯/Oloid/`：Oloid 產品資產、STL、影片、行銷文件。

### 下一步（按優先序）

1. **Provider Adapter 標準化**：定義 `quote() / generate() / status() / cancel()` 介面；local stub 與外部 API 共用同一契約。
2. **任務佇列與狀態機**：`queued -> quoting -> routing -> generating -> validating -> delivered/failed/refunded`；冪等 job id。
3. **驗證管線產品化**：沿用 `validate_asset.py`/trimesh/bpy 檢查（非空、glTF、面數、UV、SHA256）；FAIL 不交付。
4. **計費抽象層**：ledger 與 payment gateway 分離；mock -> Stripe/ECPay adapter；webhook 驗簽+冪等。
5. **Catalog/Commerce 整合**：路由交付物可一鍵入庫商城（帶 provenance、license、validation report）。
6. **觀測與評測**：provider 成功率、延遲、品質分、退款率、單次成本；route 決策可追溯。

## 4. 開發物件方向（Object Model）

| 物件 | 核心欄位 | 職責 |
|---|---|---|
| `Asset` | id, source, format, sha256, verts/faces, license, validation_report | 可交付資產 |
| `Provider` | id, type(local/high/byok), task, endpoint, reliability, avg_seconds, cost | 供應能力 |
| `Quote` | provider_id, price, est_seconds, quality_signal, reliability, score | 報價 |
| `RouteJob` | id, input, selected_provider, failover_count, status, budget_cap | 路由任務 |
| `ValidationReport` | job_id, checks, pass/fail, metrics, artifact_hash | 品質閘門 |
| `LedgerEntry` | job_id, gross, fee_rate, fee, provider_cost, net, status | 結算 |
| `Listing` | asset_id, seller_id, price, model_url, compliance_status | 商城商品 |

## 5. 模組化邊界

```
cubicrouter/
  ingest/            # 上傳、格式檢查、job 建立
  providers/         # registry, adapter, health, capability
  routing/           # quote normalize, scoring, policy, failover
  generation/        # local/external/byok execution
  validation/        # glb/gltf checks, QA report, artifact store
  billing/           # ledger, fee, refund, webhook adapters (mock-first)
  catalog/           # publish to mall, listing, license, provenance
  ops/               # metrics, logs, audit, replay
  api/               # FastAPI/Tornado facade
  ui/                # web upload/status/catalog
```

原則：模組間只透過明確 DTO/介面；billing 與 generation 不互相直呼內部實作；validation 是交付前強制閘門。

## 6. 獲利評估（規劃情境）

> 下表為知識庫規劃情境，不是實際財務結果。

### 6.1 商城三情境（既有規劃）

| 項目 | 保守 | 基準 | 樂觀 |
|---:|---:|---:|---:|
| GMV | $500,000 | $1,200,000 | $3,000,000 |
| 平台總營收 | $200,000 | $576,000 | $1,580,000 |
| 毛利率 | 70% | 76% | 80% |

假設：take rate 25%、訂閱滲透 15%、200 活躍創作者、5,000 資產（規劃假設）。

### 6.2 cubicrouter 雙軌（做法丙，規劃）

| 情境 | 12 個月平台營收（路由+成品） | 毛利率 | 備註 |
|---|---:|---:|---|
| 保守 | $63k | 70% | 驗證期 |
| 基準 | $630k | 75% | 雙軌成立 |
| 樂觀 | $6.3M | 80% | 主入口雛形 |

### 6.3 OpenRouter 對標（目標錨點，非承諾）

| 指標 | OpenRouter 公開錨點 | cubicrouter Year 3 目標情境 |
|---|---|---|
| 供應商/模型 | 70+ providers / 600+ models | 70+ providers / 500k 資產 |
| 用戶 | 8–10M | 2M |
| 年化營收 | ~$140M–160M | $30M 基準 / $140M 樂觀 |
| 手續費 | 5.5%/BYOK 5% | 5.5%/BYOK 5%（規劃） |

## 7. VC 文案（可直接改寫）

### 一句話

**cubicrouter 是 3D 模型的 OpenRouter：把分散的建模引擎、創作者資產與企業需求，透過路由、驗證與結算整合成單一可信入口。**

### 問題

3D 資產需求快速成長，但供給碎片化：AI 生成品質不穩、人工建模交付慢、檔案可用性難驗證。買方買到的是「檔案」，真正需要的是「可直接用、可驗證、可追溯」的資產。

### 解法

cubicrouter 提供單一 API/UI：需求輸入 → 多 provider 報價與評分 → 自動路由與 failover → 強制驗證 → 交付與結算。成品資產可沉澱進商城，形成供給飛輪。

### 為何現在

- AI 3D 生成成熟但品質參差，市場缺「品質閘門 + 路由層」。
- OpenRouter 已驗證聚合路由與 5.5% 手續費模式。
- 3D 內容在電商、遊戲、工業、教育、AR/VR 的需求持續擴張。

### 護城河

1. **驗證資料飛輪**：每次路由累積 provider 品質/延遲/失敗模式。
2. **雙邊網路效應**：供應商越多→路由越穩；交易越多→驗證越準。
3. **標準化介面**：provider adapter + validation report 形成接入成本。
4. **資料主權/私有部署**：企業敏感資產可本地/私有化。

### 商業模式

成品交易抽成 + 路由手續費（5.5%）+ BYOK（5%）+ 企業私有部署/增值服務。規劃毛利率 70–80%。

### 里程碑（建議對外表述）

- **已完成/PoC**：3D 資產 STL→GLB→商城上架→model-viewer→box 同步驗證；cubicrouter Phase 1 MVP（local/stub routing + scoring + mock ledger + validation）。
- **未來 6 個月**：10+ providers、標準化 adapter、真實任務佇列、支付沙箱、可追溯 validation report。
- **未來 12 個月**：雙軌計費上線、企業試點、區域擴張。

### 募資用途（範例）

| 用途 | 比例 | 產出 |
|---|---:|---|
| 產品/工程 | 45% | provider adapters、佇列、驗證、計費、API |
| 供應商/創作者拓展 | 25% | 10→30 providers、種子創作者 |
| GTM/BD | 20% | 設計/遊戲/電商/教育試點 |
| 合規/資安/營運 | 10% | 權限、審計、支付合規、SLA |

### 風險揭露（VC 會問，先講）

- 外部 API 成本波動與墊付風險 → BYOK + budget cap + failover。
- 生成品質不穩 → 強制 validation gate，不合格不交付。
- 供應商冷啟動 → 先 local/stub + 種子 provider + 成品庫補位。
- 金流/退款爭議 → 狀態機、冪等 webhook、審計日誌。
