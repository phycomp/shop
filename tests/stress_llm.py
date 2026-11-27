#!/usr/bin/env python3
"""本地 LLM 連線核實與壓力測試（純標準庫，無額外依賴）。

用法：
    python3 tests/stress_llm.py --levels 1,2,4 --requests 3
    python3 tests/stress_llm.py --only qiskit-granite --levels 1,4 --requests 4

輸出：docs/llm-stress-report.json（可用 --report 改路徑）
每個端點先做 /v1/models 與 /health 探測，再做並發 chat 請求；
對可達端點另以子程序驗證商城 services/llm.py 的 OpenAI 相容 adapter。
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

DEFAULT_ENDPOINTS = [
    {
        "name": "glm52",
        "base_url": "http://127.0.0.1:8000/v1",
        "model": "glm-5.2-colibri",
        "api": "openai",
        "max_tokens": 32,
    },
    {
        "name": "inkling-mini",
        "base_url": "http://127.0.0.1:8001/v1",
        "model": "inkling-mini",
        "api": "openai",
        "max_tokens": 256,
    },
    {
        "name": "qiskit-granite",
        "base_url": "http://127.0.0.1:8002/v1",
        "model": "qiskit-granite",
        "api": "openai",
        "max_tokens": 64,
    },
]


def http_json(url, payload=None, timeout=300):
    data = None
    headers = {"Content-Type": "application/json"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
            status = resp.status
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        status = exc.code
    except Exception as exc:  # 連線失敗/逾時
        return {
            "ok": False,
            "status": 0,
            "seconds": round(time.perf_counter() - started, 3),
            "error": f"{type(exc).__name__}: {exc}",
            "data": None,
        }
    seconds = time.perf_counter() - started
    try:
        parsed = json.loads(body) if body else None
    except ValueError:
        parsed = None
    return {
        "ok": 200 <= status < 300,
        "status": status,
        "seconds": round(seconds, 3),
        "error": "" if status < 400 else body[:300],
        "data": parsed,
    }


def probe(endpoint, timeout):
    base = endpoint["base_url"].rstrip("/")
    models_url = base + "/models"
    health_url = base.rsplit("/v1", 1)[0] + "/health"
    models = http_json(models_url, timeout=min(timeout, 10))
    health = http_json(health_url, timeout=min(timeout, 10))
    ids = []
    payload = models.get("data")
    if isinstance(payload, dict):
        ids = [m.get("id") for m in (payload.get("data") or [])]
    elif isinstance(payload, list):
        ids = [m.get("id") for m in payload]
    return {
        "models_status": models["status"],
        "models_ids": ids,
        "health_status": health["status"],
        "health_body": (health.get("data") or {})
        if health["ok"]
        else health.get("error", ""),
    }


def one_chat(endpoint, timeout, prompt="Reply with exactly: OK"):
    url = endpoint["base_url"].rstrip("/") + (
        "/chat/completions" if endpoint["api"] == "openai" else "/api/chat"
    )
    if endpoint["api"] == "openai":
        payload = {
            "model": endpoint["model"],
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": endpoint.get("max_tokens", 64),
            "temperature": 0,
        }
    else:
        payload = {
            "model": endpoint["model"],
            "stream": False,
            "messages": [{"role": "user", "content": prompt}],
            "options": {
                "temperature": 0,
                "num_predict": endpoint.get("max_tokens", 64),
            },
        }
    result = http_json(url, payload, timeout=timeout)
    data = result.get("data") or {}
    if result["ok"] and endpoint["api"] == "openai":
        choices = data.get("choices") or []
        text = (choices[0].get("message") or {}).get("content", "") if choices else ""
    elif result["ok"]:
        text = (data.get("message") or {}).get("content", "")
    else:
        text = ""
    usage = data.get("usage") or {}
    result["reply"] = str(text).strip()[:120]
    result["completion_tokens"] = usage.get("completion_tokens")
    return result


def run_level(endpoint, level, requests, timeout):
    started = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=level) as pool:
        results = list(pool.map(lambda _: one_chat(endpoint, timeout), range(requests)))
    wall = round(time.perf_counter() - started, 3)
    latencies = sorted(r["seconds"] for r in results)
    ok = sum(1 for r in results if r["ok"] and r["reply"])
    tokens = [r["completion_tokens"] for r in results if r.get("completion_tokens")]
    errors = [r["error"] or r["reply"] for r in results if not (r["ok"] and r["reply"])]
    q = lambda p: latencies[
        min(len(latencies) - 1, int(round((len(latencies) - 1) * p)))
    ]
    return {
        "concurrency": level,
        "requests": requests,
        "wall_seconds": wall,
        "success": ok,
        "failed": requests - ok,
        "success_rate": round(ok / requests, 3),
        "p50_seconds": q(0.5),
        "p95_seconds": q(0.95),
        "max_seconds": latencies[-1],
        "throughput_rps": round(requests / wall, 3) if wall else 0,
        "avg_completion_tokens": round(statistics.mean(tokens), 1) if tokens else None,
        "errors": errors[:5],
        "sample_reply": next((r["reply"] for r in results if r["reply"]), ""),
    }


def verify_mall_adapter(endpoint, timeout):
    """以子程序載入商城 services.llm，驗證 OpenAI 相容 adapter 能呼叫該端點。"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    code = (
        "import asyncio, json, os, sys\n"
        "sys.path.insert(0, os.getcwd())\n"
        "from services import llm\n"
        "r = asyncio.run(llm.chat([{'role':'user','content':'Reply with exactly: OK'}]))\n"
        "print(json.dumps(r, ensure_ascii=False))\n"
    )
    env = dict(os.environ)
    env.update(
        {
            "LLM_BASE_URL": endpoint["base_url"],
            "LLM_MODEL": endpoint["model"],
            "LLM_API_STYLE": endpoint["api"],
            "LLM_MAX_TOKENS": str(endpoint.get("max_tokens", 256)),
            "LLM_TIMEOUT_SEC": str(timeout),
            "APP_ENV": "development",
        }
    )
    try:
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout + 20,
        )
        if proc.returncode != 0:
            return {"ok": False, "error": (proc.stderr or proc.stdout)[-400:]}
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--levels", default="1,2,4")
    parser.add_argument("--requests", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--only", default="")
    parser.add_argument("--report", default="")
    parser.add_argument("--skip-mall", action="store_true")
    args = parser.parse_args()

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    report_path = args.report or os.path.join(root, "docs", "llm-stress-report.json")
    levels = [int(x) for x in args.levels.split(",") if x.strip()]
    endpoints = [
        e for e in DEFAULT_ENDPOINTS if not args.only or args.only in e["name"]
    ]
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "settings": {
            "levels": levels,
            "requests_per_level": args.requests,
            "timeout_seconds": args.timeout,
        },
        "endpoints": [],
    }
    for endpoint in endpoints:
        print(f"[probe] {endpoint['name']} {endpoint['base_url']}", flush=True)
        entry = dict(endpoint)
        entry["probe"] = probe(endpoint, args.timeout)
        chat = one_chat(endpoint, args.timeout)
        entry["smoke_chat"] = {
            "ok": chat["ok"] and bool(chat["reply"]),
            "status": chat["status"],
            "seconds": chat["seconds"],
            "reply": chat["reply"],
            "error": chat["error"],
        }
        if entry["smoke_chat"]["ok"]:
            entry["levels"] = [
                run_level(endpoint, level, args.requests, args.timeout)
                for level in levels
            ]
            if not args.skip_mall:
                entry["mall_adapter"] = verify_mall_adapter(endpoint, args.timeout)
        else:
            entry["levels"] = []
            entry["mall_adapter"] = {"ok": False, "error": "端點不可達，略過"}
        report["endpoints"].append(entry)
        print(
            f"[{endpoint['name']}] smoke={entry['smoke_chat']['ok']} "
            f"levels={len(entry['levels'])}",
            flush=True,
        )

    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(f"report={report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
