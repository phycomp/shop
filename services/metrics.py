"""In-memory request metrics (count + latency) for the mall."""

import threading
import time

_lock = threading.Lock()
_data = {}  # path -> {"count": int, "total_ms": float, "statuses": {str: int}}


def record(path, status, duration_ms):
    with _lock:
        entry = _data.setdefault(path, {"count": 0, "total_ms": 0.0, "statuses": {}})
        entry["count"] += 1
        entry["total_ms"] += float(duration_ms)
        entry["statuses"][str(status)] = entry["statuses"].get(str(status), 0) + 1


def snapshot():
    with _lock:
        out = {}
        for path, entry in _data.items():
            count = entry["count"]
            out[path] = {
                "count": count,
                "total_ms": round(entry["total_ms"], 3),
                "avg_ms": round(entry["total_ms"] / count, 3) if count else 0.0,
                "statuses": dict(entry["statuses"]),
            }
        return out


def reset():
    with _lock:
        _data.clear()


def now_ms():
    return time.perf_counter() * 1000.0
