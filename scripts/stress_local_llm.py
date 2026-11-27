#!/usr/bin/env python3
"""商城 → 本地 qiskit-granite 壓力測試（Python 標準庫）。

透過商城 POST /api/llm/chat（而非直接打 LLM 8002）執行併發梯度，
收集延遲、HTTP 狀態、成功率和測試期間的資源／日誌證據，輸出 JSON 報告。
重跑範例：
    python3 scripts/stress_local_llm.py --output docs/llm-stress-mall-local.json
只讀取服務，不修改 app.py / services/llm.py / .env，也不包含任何秘密值。
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import re
import statistics
import subprocess
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta

PROMPT = "只回覆 OK"
PAYLOAD = {"messages": [{"role": "user", "content": PROMPT}]}
DEFAULT_BASE = "http://127.0.0.1:8888"
DEFAULT_OUTPUT = "/home/sam/商城/docs/llm-stress-mall-local.json"
DEFAULT_APP_LOG = "/home/sam/商城/logs/app-local-llm.log"
DEFAULT_LLM_LOG = "/home/sam/opencode-work/quantum-llm/serve-local-mall.log"

LOG_PATTERNS = {
    "http_500": re.compile(
        r"HTTP/1\.[01]\s*500\b|\b500\s+Internal Server Error\b|\bstatus[=:]\s*500\b"
    ),
    "traceback": re.compile(r"TRACEBACK", re.IGNORECASE),
    "connection_error": re.compile(
        r"connection\s*(refused|reset|aborted|error)|broken\s*pipe|"
        r"connectionerror|timed?\s*out|timeout|errno\s*111",
        re.IGNORECASE,
    ),
}
SECRET_PATTERNS = [
    re.compile(
        r"(?i)(cookie|_xsrf|token|secret|api[_-]?key|password)\s*[=:]\s*[^\s,;]+"
    ),
    re.compile(r"\b[0-9a-fA-F]{32,}\b"),
]


def now_iso() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def redact(text: str) -> str:
    out = str(text)
    for pattern in SECRET_PATTERNS:
        out = pattern.sub("[REDACTED]", out)
    return out[:400]


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 4)
    pos = (len(ordered) - 1) * p
    low = int(pos)
    high = min(low + 1, len(ordered) - 1)
    value = ordered[low] + (ordered[high] - ordered[low]) * (pos - low)
    return round(value, 4)


def latency_stats(values: list[float]) -> dict:
    if not values:
        return {k: None for k in ("min", "avg", "p50", "p95", "p99", "max")}
    return {
        "min": round(min(values), 4),
        "avg": round(statistics.fmean(values), 4),
        "p50": percentile(values, 0.50),
        "p95": percentile(values, 0.95),
        "p99": percentile(values, 0.99),
        "max": round(max(values), 4),
    }


def discover_pids() -> dict:
    """從 /proc 找 llama-server(--port 8002) 與商城 app.py 的 PID。"""
    result = {"llm": None, "app": None}
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            with open(f"/proc/{entry}/cmdline", "rb") as fh:
                cmd = fh.read().replace(b"\x00", b" ").decode("utf-8", "replace")
            cwd = os.readlink(f"/proc/{entry}/cwd")
        except (OSError, PermissionError):
            continue
        if result["llm"] is None and "llama-server" in cmd and "--port 8002" in cmd:
            result["llm"] = int(entry)
        first = os.path.basename(cmd.strip().split(" ")[0]) if cmd.strip() else ""
        if (
            result["app"] is None
            and first.startswith("python")
            and "app.py" in cmd
            and cwd == "/home/sam/商城"
        ):
            result["app"] = int(entry)
    return result


def rss_kb(pid: int | None) -> int | None:
    if pid is None:
        return None
    try:
        out = subprocess.run(
            ["ps", "-o", "rss=", "-p", str(pid)],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        ).stdout.strip()
        return int(out.splitlines()[-1].strip()) if out else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def vram_mib() -> int | None:
    if not any(
        os.access(os.path.join(p, "nvidia-smi"), os.X_OK)
        for p in os.environ.get("PATH", "").split(os.pathsep)
        if p
    ):
        return None
    try:
        out = (
            subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=memory.used",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=15,
                check=True,
            )
            .stdout.strip()
            .splitlines()
        )
        return int(out[0].strip()) if out else None
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


def snapshot(pids: dict) -> dict:
    llm_rss = rss_kb(pids["llm"])
    app_rss = rss_kb(pids["app"])
    return {
        "at": now_iso(),
        "llm_pid": pids["llm"],
        "llm_rss_kb": llm_rss,
        "llm_rss_mib": round(llm_rss / 1024, 1) if llm_rss is not None else None,
        "app_pid": pids["app"],
        "app_rss_kb": app_rss,
        "app_rss_mib": round(app_rss / 1024, 1) if app_rss is not None else None,
        "gpu_vram_used_mib": vram_mib(),
    }


class Sampler(threading.Thread):
    """背景取樣 RSS／VRAM，記錄尖峰值；失敗安靜略過。"""

    def __init__(self, pids: dict, interval: float = 1.0):
        super().__init__(daemon=True)
        self.pids = pids
        self.interval = interval
        self.stop_event = threading.Event()
        self.samples: list[dict] = []

    def run(self):
        while not self.stop_event.wait(self.interval):
            self.samples.append(snapshot(self.pids))

    def stop(self):
        self.stop_event.set()
        self.join(timeout=5)

    def peaks(self) -> dict:
        def peak(key):
            vals = [s[key] for s in self.samples if s[key] is not None]
            return max(vals) if vals else None

        return {
            "sample_count": len(self.samples),
            "sample_interval_sec": self.interval,
            "llm_rss_peak_mib": peak("llm_rss_mib"),
            "app_rss_peak_mib": peak("app_rss_mib"),
            "gpu_vram_peak_mib": peak("gpu_vram_used_mib"),
        }


def get_xsrf(base_url: str, timeout: float) -> str:
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    with opener.open(f"{base_url}/login", timeout=timeout) as resp:
        if resp.status != 200:
            raise RuntimeError(f"GET /login 失敗：HTTP {resp.status}")
    for cookie in jar:
        if cookie.name == "_xsrf":
            return cookie.value
    raise RuntimeError("GET /login 未取得 _xsrf cookie")


def http_get_status(base_url: str, path: str, timeout: float) -> int | None:
    try:
        with urllib.request.urlopen(f"{base_url}{path}", timeout=timeout) as resp:
            return resp.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except (urllib.error.URLError, OSError):
        return None


def post_chat(base_url: str, token: str, timeout: float) -> dict:
    body = json.dumps(PAYLOAD, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/api/llm/chat",
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-XSRFToken": token,
            "Cookie": f"_xsrf={token}",
            "User-Agent": "mall-local-llm-stress/1.0",
        },
    )
    started = time.perf_counter()
    result = {
        "status": None,
        "seconds": 0.0,
        "ok": False,
        "reply_nonempty": False,
        "error": "",
        "body_keys": [],
    }
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        status = exc.code
        raw = exc.read().decode("utf-8", "replace")
    except Exception as exc:  # URLError / socket.timeout / OSError 等如實記錄
        result["seconds"] = round(time.perf_counter() - started, 4)
        result["error"] = redact(f"{type(exc).__name__}: {exc}")
        return result
    result["seconds"] = round(time.perf_counter() - started, 4)
    result["status"] = status
    try:
        data = json.loads(raw)
        result["body_keys"] = sorted(data.keys()) if isinstance(data, dict) else []
        result["ok"] = bool(
            isinstance(data, dict) and data.get("ok") is True and status == 200
        )
        reply = data.get("reply") if isinstance(data, dict) else None
        result["reply_nonempty"] = bool(isinstance(reply, str) and reply.strip())
        if not result["ok"]:
            error = data.get("error") if isinstance(data, dict) else raw
            result["error"] = redact(error) if error else "HTTP 非 200 或 ok!=true"
    except ValueError:
        result["error"] = "回應非 JSON：" + redact(raw[:200])
    return result


def run_level(
    base_url: str,
    token: str,
    label: str,
    concurrency: int,
    requests: int,
    timeout: float,
    pids: dict,
) -> dict:
    before = snapshot(pids)
    sampler = Sampler(pids)
    sampler.start()
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [
            pool.submit(post_chat, base_url, token, timeout) for _ in range(requests)
        ]
        results = [f.result() for f in as_completed(futures)]
    wall = time.perf_counter() - started
    sampler.stop()
    after = snapshot(pids)

    latencies = [r["seconds"] for r in results]
    statuses = Counter(str(r["status"]) for r in results)
    successes = sum(1 for r in results if r["ok"] and r["reply_nonempty"])
    failures = len(results) - successes
    errors = Counter(r["error"] for r in results if r["error"])
    replies = [r for r in results if r["ok"] and r["reply_nonempty"]]
    return {
        "label": label,
        "concurrency": concurrency,
        "requests": requests,
        "wall_seconds": round(wall, 4),
        "throughput_rps": round(requests / wall, 3) if wall else None,
        "success": successes,
        "failed": failures,
        "ok_ratio": round(successes / requests, 4) if requests else None,
        "http_status_counts": dict(sorted(statuses.items())),
        "reply_nonempty_count": sum(1 for r in results if r["reply_nonempty"]),
        "latency_seconds": {
            **latency_stats(latencies),
            "per_request": [round(x, 4) for x in latencies],
        },
        "errors": [{"message": msg, "count": n} for msg, n in errors.most_common(10)],
        "sample_reply": redact(replies[0].get("reply", "")) if replies else None,
        "resources": {
            "before": before,
            "after": after,
            "during_peaks": sampler.peaks(),
        },
    }


def line_count(path: str) -> int:
    try:
        with open(path, "rb") as fh:
            return sum(1 for _ in fh)
    except OSError:
        return 0


def inspect_logs(path: str, start_line: int, end_line: int) -> dict:
    findings = dict.fromkeys(LOG_PATTERNS, 0)
    samples: list[str] = []
    if start_line >= end_line:
        return {
            "path": path,
            "start_line": start_line,
            "end_line": end_line,
            "new_lines": 0,
            "counts": findings,
            "samples": samples,
        }
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for idx, line in enumerate(fh, 1):
            if idx < start_line:
                continue
            if idx > end_line:
                break
            for name, pattern in LOG_PATTERNS.items():
                if pattern.search(line):
                    findings[name] += 1
                    if len(samples) < 10:
                        samples.append(redact(line.strip()))
    return {
        "path": path,
        "start_line": start_line,
        "end_line": end_line,
        "new_lines": end_line - start_line,
        "counts": findings,
        "samples": samples,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=DEFAULT_BASE)
    parser.add_argument(
        "--levels", default="1,2,4,8", help="併發梯度，逗號分隔；例如 1,2,4,8,16"
    )
    parser.add_argument(
        "--requests-per-slot", type=int, default=8, help="每級請求數 = 併發數 × 此值"
    )
    parser.add_argument(
        "--timeout", type=float, default=180.0, help="單筆請求 timeout（秒）"
    )
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    parser.add_argument("--app-log", default=DEFAULT_APP_LOG)
    parser.add_argument("--llm-log", default=DEFAULT_LLM_LOG)
    parser.add_argument(
        "--cooldown-retest",
        action="store_true",
        help="梯度後冷卻 10 秒，以最大併發重測一級（另標記，不取代原結果）",
    )
    args = parser.parse_args()
    levels = [int(x) for x in args.levels.split(",") if x.strip()]
    if not levels or any(n < 1 for n in levels):
        parser.error("--levels 必須是正的整數")

    app_log_lines = line_count(args.app_log)
    llm_log_lines = line_count(args.llm_log)
    pids = discover_pids()
    token = get_xsrf(args.base_url, args.timeout)
    status = {
        "health": http_get_status(args.base_url, "/health", args.timeout),
        "llm_status": http_get_status(args.base_url, "/api/llm/status", args.timeout),
    }
    if status["health"] != 200 or status["llm_status"] != 200:
        raise SystemExit(f"服務未就绪，拒絕測試：{status}")

    print(
        f"梯度 {levels}；每級請求數 = 併發 × {args.requests_per_slot}；"
        f"PID llm={pids['llm']} app={pids['app']}"
    )
    results = []
    for concurrency in levels:
        count = concurrency * args.requests_per_slot
        level = run_level(
            args.base_url,
            token,
            f"concurrency-{concurrency}",
            concurrency,
            count,
            args.timeout,
            pids,
        )
        results.append(level)
        lat = level["latency_seconds"]
        print(
            f"[{level['label']}] {level['success']}/{level['requests']} ok；"
            f"p50={lat['p50']}s p95={lat['p95']}s p99={lat['p99']}s "
            f"max={lat['max']}s wall={level['wall_seconds']}s"
        )

    if args.cooldown_retest:
        print("冷卻 10 秒後以最大併發重測…")
        time.sleep(10)
        count = max(levels) * args.requests_per_slot
        results.append(
            run_level(
                args.base_url,
                token,
                "cooldown-retest",
                max(levels),
                count,
                args.timeout,
                pids,
            )
        )

    log_check = {
        "app_log": inspect_logs(args.app_log, app_log_lines, line_count(args.app_log)),
        "llm_log": inspect_logs(args.llm_log, llm_log_lines, line_count(args.llm_log)),
    }
    total_requests = sum(r["requests"] for r in results)
    total_success = sum(r["success"] for r in results)
    latencies = [t for r in results for t in r["latency_seconds"]["per_request"]]
    baseline = next(
        (r["latency_seconds"]["p50"] for r in results if r["concurrency"] == 1), None
    )
    last = results[-1] if results else None
    log_hits = sum(
        v["counts"][k]
        for v in log_check.values()
        for k in ("http_500", "traceback", "connection_error")
    )
    summary = {
        "total_requests": total_requests,
        "total_success": total_success,
        "total_failed": total_requests - total_success,
        "overall_ok_ratio": round(total_success / total_requests, 4)
        if total_requests
        else None,
        "all_levels_ok": all(r["failed"] == 0 for r in results),
        "global_latency_seconds": latency_stats(latencies),
        "p50_ratio_last_over_concurrency_1": (
            round(last["latency_seconds"]["p50"] / baseline, 3)
            if baseline and last and last["concurrency"] != 1 and baseline > 0
            else None
        ),
        "log_error_hits": log_hits,
    }
    report = {
        "tested_at": now_iso(),
        "target": "透過商城 /api/llm/chat → 本地 qiskit-granite（llama.cpp llama-server 8002）",
        "config": {
            "mall_base_url": args.base_url,
            "endpoint": "POST /api/llm/chat",
            "upstream": "http://127.0.0.1:8002/v1（由商城設定讀取，未直接請求）",
            "model": "qiskit-granite",
            "api_style": "openai",
            "max_tokens": 128,
            "xsrf_required": True,
            "xsrf_source": "GET /login → cookie _xsrf → header X-XSRFToken",
            "payload_shape": "messages[{role,content}]",
            "prompt": PROMPT,
            "timeout_seconds_per_request": args.timeout,
            "levels": levels,
            "requests_per_slot": args.requests_per_slot,
            "preflight": status,
            "secret_values_included": False,
        },
        "levels": results,
        "resources": {
            "pids": pids,
            "note": "RSS 取自 ps -o rss=；VRAM 取自 nvidia-smi memory.used，無 nvidia-smi 時為 null。尖峰值為背景取樣。app PID 為 python3 app.py 本體，不含啟動用 bash wrapper。",
            "final": snapshot(pids),
        },
        "log_check": log_check,
        "summary": summary,
        "conclusion": (
            "全部梯度成功、無錯誤日誌命中：商城→本地 LLM 路徑在測試梯度內可用。"
            if summary["all_levels_ok"] and log_hits == 0
            else "測試期間出現失敗或錯誤日誌命中，詳見 levels.errors 與 log_check；不自動重跑掩蓋。"
        ),
        "caveats": [
            "此測試只量測可用性與延遲，不代表回答正確；domain 正確性另見 docs/llm-domain-crosscheck.json（3/5）。",
            "POST /api/llm/chat 需要 XSRF；token 只在記憶體中使用，未寫入報告。",
            "llama-server 以 -np 1 啟動，較高併發會在單一 slot 排隊，吞吐不代表多實例能力。",
            "本機 8002/8888 設定僅供本機驗證，不影響 box 部署（box 仍用 11434，且無 Ollama）。",
            "未包含 COOKIE_SECRET、API key、token 或任何秘密值；.env 未讀取內容。",
        ],
    }
    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(f"報告已輸出：{args.output}；總計 {total_success}/{total_requests} 成功")


if __name__ == "__main__":
    main()
