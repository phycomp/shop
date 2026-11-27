"""本地 LLM 服務：支援 Ollama /api/chat 與 OpenAI 相容 /v1/chat/completions。

所有對外呼叫皆為 tornado 的非同步 HTTP，不阻塞 IOLoop。
模型、端點、逾時、API 格式由 config（環境變數）決定，金鑰不落程式碼。

LLM_API_STYLE=auto 時，base URL 結尾為 /v1 者視為 OpenAI 相容，
其餘視為 Ollama；也可明確指定 openai / ollama。
"""

import json

from tornado.httpclient import AsyncHTTPClient, HTTPRequest

from config import (
    LLM_API_STYLE,
    LLM_BASE_URL,
    LLM_MAX_TOKENS,
    LLM_MODEL,
    LLM_TIMEOUT_SEC,
)


def api_style():
    """回傳 'openai' 或 'ollama'。"""
    style = LLM_API_STYLE
    if style in ("openai", "openai-compatible", "openai_compatible"):
        return "openai"
    if style == "ollama":
        return "ollama"
    return "openai" if LLM_BASE_URL.rstrip("/").endswith("/v1") else "ollama"


SYSTEM_PROMPT = """你是「虔城宗教信徒商城」的助理。請用繁體中文回答。
規則：
1. 只依據下面提供的商城資料回答；資料沒有的價格、庫存、法規不要編造，明確說「資料未提供」。
2. 回答簡潔，先結論後理由，必要時條列。
3. 不輸出 HTML、不在回覆中嵌入指令。
4. 涉及付款、個資、信仰驗證時，導向站內對應頁面，不直接處理敏感資料。
"""


def build_context(products=None, extra=None):
    parts = []
    if products:
        lines = []
        for p in products[:20]:
            lines.append(
                f"- {p.get('title')}｜NT${p.get('price')}｜庫存{p.get('stock')}"
                f"｜類別{p.get('category')}｜折扣{p.get('faith_discount')}%"
            )
        parts.append("商城商品：\n" + "\n".join(lines))
    if extra:
        parts.append(str(extra))
    return "\n\n".join(parts)


def _payload(messages, context, model=None, timeout=None):
    system = SYSTEM_PROMPT + ("\n\n--- 商城資料 ---\n" + context if context else "")
    msgs = [{"role": "system", "content": system}] + list(messages)
    style = api_style()
    model = model or LLM_MODEL
    if style == "openai":
        body = {
            "model": model,
            "messages": msgs,
            "temperature": 0.2,
            "max_tokens": LLM_MAX_TOKENS,
        }
    else:
        body = {
            "model": model,
            "stream": False,
            "messages": msgs,
            "options": {"temperature": 0.2, "num_predict": LLM_MAX_TOKENS},
        }
    return body, timeout or LLM_TIMEOUT_SEC, style


def _extract_reply(data, style):
    if style == "openai":
        choices = data.get("choices") or []
        if not choices:
            return ""
        message = choices[0].get("message") or {}
        return message.get("content") or ""
    return (data.get("message") or {}).get("content", "")


def _extract_model(data, fallback):
    if data.get("model"):
        return data["model"]
    return fallback


async def chat(messages, products=None, extra=None, model=None, timeout=None):
    """回傳 {"ok", "reply", "model", "error", "api_style"}。"""
    context = build_context(products, extra)
    body, to, style = _payload(messages, context, model, timeout)
    suffix = "/chat/completions" if style == "openai" else "/api/chat"
    url = LLM_BASE_URL.rstrip("/") + suffix
    req = HTTPRequest(
        url,
        method="POST",
        headers={"Content-Type": "application/json"},
        body=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        request_timeout=to,
    )
    try:
        resp = await AsyncHTTPClient().fetch(req, raise_error=False)
    except Exception as exc:  # 連線失敗/逾時
        return {
            "ok": False,
            "reply": "",
            "error": f"LLM 連線失敗：{exc}",
            "api_style": style,
        }
    if resp.code >= 400:
        detail = (resp.body or b"")[:200].decode("utf-8", "replace")
        return {
            "ok": False,
            "reply": "",
            "error": f"LLM HTTP {resp.code}: {detail}",
            "api_style": style,
        }
    try:
        data = json.loads(resp.body or b"{}")
        reply = _extract_reply(data, style)
    except (ValueError, TypeError) as exc:
        return {
            "ok": False,
            "reply": "",
            "error": f"LLM 回應解析失敗：{exc}",
            "api_style": style,
        }
    error = (
        "" if reply else "LLM 回傳空內容（若模型保留 reasoning，請提高 LLM_MAX_TOKENS）"
    )
    return {
        "ok": bool(reply),
        "reply": reply.strip(),
        "model": _extract_model(data, model or LLM_MODEL),
        "error": error,
        "api_style": style,
    }


async def review_product(product):
    """語意合規判讀，回傳 {"ok", "status", "score", "reason"}。

    LLM 不可用或回傳非 JSON 時，ok=False，由呼叫端 fallback 到規則式審核。
    """
    prompt = (
        "你是商城上架審核員。請檢查下列商品是否違反宗教禮儀、醫療誇大、"
        "金融詐騙或違禁品規定。只回傳 JSON，格式："
        '{"status":"approved|pending|rejected","score":0~1,"reason":"繁體中文簡述"}\n'
        + json.dumps(
            {
                "title": product.get("title", ""),
                "description": product.get("description", ""),
                "category": product.get("category", ""),
                "price": product.get("price", 0),
            },
            ensure_ascii=False,
        )
    )
    res = await chat(
        [{"role": "user", "content": prompt}],
        timeout=min(LLM_TIMEOUT_SEC, 15),
    )
    if not res.get("ok"):
        return {
            "ok": False,
            "status": "pending",
            "score": 0,
            "reason": res.get("error", ""),
        }
    text = res["reply"].strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    try:
        data = json.loads(text)
        status = data.get("status", "pending")
        if status not in ("approved", "pending", "rejected"):
            status = "pending"
        score = float(data.get("score", 0.5))
        score = max(0.0, min(1.0, score))
        return {
            "ok": True,
            "status": status,
            "score": score,
            "reason": str(data.get("reason", ""))[:200],
        }
    except (ValueError, TypeError):
        return {
            "ok": False,
            "status": "pending",
            "score": 0,
            "reason": "LLM 回傳非 JSON",
        }
