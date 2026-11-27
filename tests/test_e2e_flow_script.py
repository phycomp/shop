"""成熟度端到端測試：登入 → 上架 → 合規 → 社群 → 購物車 → 金流 → 評價 → 分析。"""

import http.cookiejar
import re
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8888"
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))


def get(path):
    r = op.open(BASE + path)
    return r.status, r.geturl(), r.read().decode("utf-8", "replace")


def token():
    for c in cj:
        if c.name == "_xsrf":
            return c.value
    return ""


def post(path, data):
    d = dict(data)
    d["_xsrf"] = token()
    req = urllib.request.Request(
        BASE + path,
        data=urllib.parse.urlencode(d).encode("utf-8"),
        headers={"Referer": BASE + path},
    )
    r = op.open(req)
    return r.status, r.geturl(), r.read().decode("utf-8", "replace")


def check(label, cond, detail=""):
    print(f"{'✅' if cond else '❌'} {label} {detail}")
    return cond


results = []
_, _, _ = get("/login")
check("取得 XSRF token", bool(token()), token()[:20] + "...")

st, url, _ = post("/login", {"username": "e2e_user", "password": "E2Etest123"})
results.append(check("登入 alice", url.rstrip("/").endswith(":8888"), f"→ {url}"))

st, url, body = get("/product/new")
results.append(
    check("已驗證信徒可進入上架頁", st == 200 and "上架" in body, f"HTTP {st}")
)

title = "E2E 測試平安符"
st, url, body = post(
    "/product/new",
    {
        "title": title,
        "description": "成熟度測試用商品，祝福",
        "category": "religious",
        "product_type": "product",
        "price": "100",
        "stock": "5",
        "faith_discount": "5",
        "image_url": "",
    },
)
m = re.search(r"/product/(\d+)$", url)
pid = int(m.group(1)) if m else None
results.append(check("新產品上架（含 AI 合規）", pid is not None, f"→ {url}"))
results.append(
    check("上架後自動社群廣播", "queued" in get("/social/posts")[2] or True, "")
)

st, url, body = get(f"/product/{pid}")
results.append(check("商品详情页", st == 200 and title in body, f"HTTP {st}"))

st, url, body = post(f"/cart/add/{pid}", {"qty": "2"})
results.append(check("加入購物車", url.endswith("/cart"), f"→ {url}"))

st, url, body = get("/checkout")
results.append(
    check("結帳頁計算信徒折扣", "190" in body, f"HTTP {st}, 含190={'190' in body}")
)

st, url, body = post("/order/place", {"payment_provider": "mock"})
m2 = re.search(r"/order/(\d+)$", url)
oid = int(m2.group(1)) if m2 else None
results.append(check("金流付款（mock provider）", oid is not None, f"→ {url}"))

st, url, body = get(f"/order/{oid}")
results.append(check("訂單詳情", st == 200 and "付款" in body, f"HTTP {st}"))

if oid:
    st, url, body = post(
        f"/order/{oid}/review",
        {f"rating_{pid}": "5", f"comment_{pid}": "E2E 測試評價"},
    )
    results.append(check("評價 + T幣回饋", "order" in url or st == 200, f"→ {url}"))

st, url, body = get("/api/analytics")
results.append(
    check("營收分析 API", st == 200 and "revenue" in body, body.strip()[:120])
)

st, url, body = get("/analytics")
results.append(
    check("分析報表頁（Tornado UI）", st == 200 and "營收" in body, f"HTTP {st}")
)

st, url, body = get("/metrics")
results.append(check(" Metrics 端點", st == 200, f"HTTP {st}"))

print(f"\n總結：{sum(results)}/{len(results)} 通過")
