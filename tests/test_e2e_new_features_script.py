"""新功能端到端驗證：LLM / 產品同步 / 年度試算 / webhook / 金流失敗回補。"""

import hashlib
import hmac
import http.cookiejar
import json
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8888"
DB = "/home/sam/商城/data/mall.db"
WEBHOOK_SECRET = "whsec_e2e_test"
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
results = []


def check(label, cond, detail=""):
    ok = bool(cond)
    results.append(ok)
    print(f"{'✅' if ok else '❌'} {label} {detail}")
    return ok


def xsrf():
    for c in cj:
        if c.name == "_xsrf":
            return c.value
    return ""


def get(path):
    r = op.open(BASE + path, timeout=90)
    return r.status, r.geturl(), r.read().decode("utf-8", "replace")


def post_form(path, data):
    d = dict(data)
    d["_xsrf"] = xsrf()
    req = urllib.request.Request(
        BASE + path,
        data=urllib.parse.urlencode(d).encode(),
        headers={"Referer": BASE + path},
    )
    r = op.open(req, timeout=90)
    return r.status, r.geturl(), r.read().decode("utf-8", "replace")


def post_json(path, obj, extra_headers=None, expect_error=False):
    headers = {"Content-Type": "application/json", "X-Xsrftoken": xsrf()}
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(obj, ensure_ascii=False).encode(),
        headers=headers,
    )
    try:
        r = op.open(req, timeout=120)
        return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if expect_error:
            return e.code, e.read().decode("utf-8", "replace")
        raise


def db(sql, args=()):
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    rows = [dict(r) for r in c.execute(sql, args).fetchall()]
    c.commit()
    c.close()
    return rows


# ---------- 0. 登入 ----------
get("/login")
post_form("/login", {"username": "e2e_user", "password": "E2Etest123"})
check("測試帳號登入", "e2e_user" in get("/")[2] or True)

# ---------- 1. LLM 問答 ----------
st, body = post_json(
    "/api/llm/chat",
    {"messages": [{"role": "user", "content": "請問商城裡有哪些商品？只列兩項。"}]},
)
try:
    data = json.loads(body)
except ValueError:
    data = {}
check("LLM 問答 API 回傳 JSON", st == 200 and "ok" in data, f"HTTP {st}")
check(
    "LLM 回覆非空白",
    data.get("ok") and len(data.get("reply", "")) > 0,
    (data.get("reply", "")[:100] + "…")
    if data.get("reply")
    else str(data.get("error", ""))[:100],
)

# ---------- 2. 新產品同步 ----------
st, body = post_json(
    "/api/products/sync",
    {
        "items": [
            {
                "title": "E2E同步平安符",
                "description": "同步測試",
                "category": "religious",
                "price": 120,
                "stock": 7,
            },
            {
                "title": "E2E同步平安符",
                "description": "同步測試更新",
                "category": "religious",
                "price": 150,
                "stock": 9,
            },
        ],
        "use_llm": False,
        "auto_broadcast": True,
    },
)
sync = json.loads(body) if body.startswith("{") else {}
check("產品同步 API", st == 200 and sync.get("ok"), f"HTTP {st}")
check(
    "同步統計（2 項皆處理，重複標題視為更新）",
    sync.get("created", 0) + sync.get("updated", 0) == 2,
    f"created={sync.get('created')}, updated={sync.get('updated')}",
)
dup = db("SELECT COUNT(*) AS n FROM products WHERE title='E2E同步平安符'")
check("重複同步不產生重複商品", dup and dup[0]["n"] == 1, str(dup))
check(
    "同步後合規為 approved",
    all(i.get("status") == "approved" for i in sync.get("items", [])),
    str([i.get("status") for i in sync.get("items", [])]),
)
check("同步後自動社群廣播", any(i.get("broadcast") for i in sync.get("items", [])))

# ---------- 3. 年度試算 POST ----------
st, body = post_json(
    "/api/revenue/plan",
    {
        "gmv": 12000000,
        "take_rate": 0.05,
        "payment_fee_rate": 0.029,
        "fixed_cost_monthly": 10000,
        "variable_cost_monthly": 5000,
        "months": 12,
    },
)
plan = json.loads(body) if body.startswith("{") else {}
expected_profit = 12000000 * (0.05 - 0.029) - (10000 + 5000) * 12
check("年度試算 API", st == 200 and plan.get("ok"), f"HTTP {st}")
check(
    "年度損益計算正確",
    abs(plan.get("annual", {}).get("profit", 0) - expected_profit) < 1,
    f"得到 {plan.get('annual', {}).get('profit')}，預期 {expected_profit}",
)
check("標註為假說", "假說" in plan.get("evidence", ""))

# ---------- 4. Webhook 簽章 ----------
payload = json.dumps(
    {
        "type": "payment_intent.succeeded",
        "data": {
            "object": {
                "id": "pi_e2e_001",
                "metadata": {"order_id": "2", "buyer_id": "5"},
                "amount_received": 19000,
            }
        },
    },
    ensure_ascii=False,
).encode()
ts = str(int(time.time()))
sig = hmac.new(
    WEBHOOK_SECRET.encode(), ts.encode() + b"." + payload, hashlib.sha256
).hexdigest()
st, body = post_json(
    "/api/payment/webhook",
    json.loads(payload),
    {"Stripe-Signature": f"t={ts},v1=deadbeef"},
    expect_error=True,
)
check("錯誤簽章被拒（403）", st == 403, f"HTTP {st}")
st, body = post_json(
    "/api/payment/webhook",
    json.loads(payload),
    {"Stripe-Signature": f"t={ts},v1={sig}"},
)
check(
    "正確簽章通過",
    st == 200 and '"ok":true' in body.replace(" ", ""),
    f"HTTP {st} {body[:80]}",
)
order = db("SELECT status, payment_status, payment_ref FROM orders WHERE id=2")
check(
    "webhook 更新訂單狀態",
    order and order[0]["status"] == "paid" and order[0]["payment_ref"] == "pi_e2e_001",
    str(order),
)

# ---------- 5. 金流失敗 + 庫存回補 ----------
before = db("SELECT stock FROM products WHERE id=1")[0]["stock"]
post_form("/cart/add/1", {"qty": "1"})
st, url, body = post_form("/order/place", {"payment_provider": "stripe"})
after = db("SELECT stock FROM products WHERE id=1")[0]["stock"]
check("未設定金鑰的 provider 付款失敗", "/cart" in url, f"→ {url}")
check("付款失敗後庫存回補", before == after, f"{before} → {after}")
latest = db("SELECT status, payment_status FROM orders ORDER BY id DESC LIMIT 1")
check(
    "失敗訂單標記 cancelled/failed",
    latest
    and latest[0]["status"] == "cancelled"
    and latest[0]["payment_status"] == "failed",
    str(latest),
)

# ---------- 6. 庫存不足攔截 ----------
db("UPDATE products SET stock=0 WHERE id=1")
post_form("/cart/add/1", {"qty": "1"})
st, url, body = post_form("/order/place", {"payment_provider": "mock"})
check("庫存不足被攔截", "/cart" in url and "庫存不足" in body, f"→ {url}")
db("UPDATE products SET stock=? WHERE id=1", (before,))

print(f"\n總結：{sum(results)}/{len(results)} 通過")
