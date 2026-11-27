# E2E 腳本

`test_e2e_*_script.py` 為手動端到端腳本，需先啟動伺服器（預設 http://127.0.0.1:8888）再執行：

```bash
python tests/test_e2e_flow_script.py
python tests/test_e2e_new_features_script.py
```

注意：腳本會建立商品/訂單資料，不應作為 pytest 自動收集的單元測試（故檔名保留 `_script.py` 後綴）。
