"""Health check and metrics handlers."""

import json
import time

from handlers.base import BaseHandler
from models.db import get_conn
from services import metrics


class HealthHandler(BaseHandler):
    def get(self):
        db_ok = True
        db_error = None
        try:
            conn = get_conn()
            conn.execute("SELECT 1").fetchone()
            conn.close()
        except Exception as exc:  # noqa: BLE001  # pragma: no cover - defensive
            db_ok = False
            db_error = str(exc)
        payload = {
            "status": "ok" if db_ok else "degraded",
            "db": db_ok,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        if db_error:
            payload["db_error"] = db_error
        self.set_header("Content-Type", "application/json")
        self.write(json.dumps(payload, ensure_ascii=False))
        if not db_ok:
            self.set_status(503)


class MetricsHandler(BaseHandler):
    def get(self):
        fmt = self.get_argument("format", "json")
        snap = metrics.snapshot()
        if fmt == "prometheus":
            lines = []
            for path, data in snap.items():
                labels = 'path="{}"'.format(path.replace('"', '\\"'))
                lines.append(
                    f"qiancheng_http_requests_total{{{labels}}} {data['count']}"
                )
                lines.append(
                    f"qiancheng_http_request_duration_ms_sum{{{labels}}} {data['total_ms']}"
                )
                lines.append(
                    f"qiancheng_http_request_duration_ms_count{{{labels}}} {data['count']}"
                )
            self.set_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.write("\n".join(lines) + ("\n" if lines else ""))
            return
        self.set_header("Content-Type", "application/json")
        self.write(json.dumps(snap, ensure_ascii=False))
