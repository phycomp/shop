# 部署與維運指南 - 虔城宗教信徒商城

## 本地開發

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env: set COOKIE_SECRET
python app.py  # http://localhost:8888
```

測試：

```bash
pytest tests/
```

健康檢查：

```bash
curl http://localhost:8888/health
curl http://localhost:8888/metrics
```

## Docker 部署

```bash
cp .env.example .env
# edit .env
docker compose up -d --build
docker compose ps
docker compose logs -f app
```

容器以非 root 使用者 `app` 執行，檔案系統 read-only，僅 `data/` 與 `/tmp` 可寫。

## 反向代理 (Nginx)

啟用 nginx profile：

```bash
docker compose --profile proxy up -d
```

TLS 憑證放入 `deploy/nginx/` 對應路徑後啟用設定檔中的 443 server block。

## 雲端部署

1. 建置映像：`docker build -t registry.example.com/qiancheng-mall:latest .`
2. 推送：`docker push registry.example.com/qiancheng-mall:latest`
3. 於雲端執行，掛載持久化 volume 至 `/app/data`，注入環境變數（COOKIE_SECRET、DEBUG=0）。
4. 設定健康檢查 `/health`。
5. 配置 Nginx/ALB TLS 與靜態檔快取。

## 資料庫維運

- 備份：`scripts/backup.sh`（每日 cron，保留 14 天）。
- 還原：`scripts/restore.sh <archive>`，還原後重啟服務。
- Migration：`python scripts/migrate.py`（placeholder，掃描 `migrations/*.sql`）。

Cron 範例：`deploy/cron/backup.crontab`

## 監控與日誌

- 結構化 JSON 日誌輸出至 stdout。
- 健康檢查：`GET /health`（含 DB 連線檢查）。
- 指標：`GET /metrics`（JSON 或 `?format=prometheus`）。

## 回滾

1. `docker compose down`
2. 還原前一版映像：`docker compose up -d` with previous tag，或 `git checkout <tag> && docker compose up -d --build`
3. 必要時用 `scripts/restore.sh` 還原資料庫。
4. 驗證 `/health` 與煙霧測試。

## 安全注意

- `COOKIE_SECRET`、`DB_PATH` 不得進版控。
- 容器非 root 執行。
- 生產環境 `DEBUG=0`。
- 靜態檔 volume 以 read-only 掛載。