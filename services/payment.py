"""付款閘道抽象。

- mock：開發/測試用模擬成功。
- stripe / linepay / ecpay：需要環境變數金鑰；未設定時明確失敗，不再假裝成功。
- 所有真實呼叫皆為非同步，且支援 idempotency key。
"""

import hashlib
import hmac
import json
import time
import uuid
from urllib.parse import urlencode

from tornado.httpclient import AsyncHTTPClient, HTTPRequest

from config import (
    ECPAY_HASH_KEY,
    ECPAY_HASH_IV,
    ECPAY_MERCHANT_ID,
    LINEPAY_CHANNEL_ID,
    LINEPAY_CHANNEL_SECRET,
    STRIPE_SECRET_KEY,
    STRIPE_WEBHOOK_SECRET,
)


class PaymentResult:
    def __init__(self, ok, ref, message="", status="paid"):
        self.ok = ok
        self.ref = ref
        self.message = message
        self.status = status  # paid | pending | failed

    def as_dict(self):
        return {
            "ok": self.ok,
            "ref": self.ref,
            "message": self.message,
            "status": self.status,
        }


def configured_providers():
    return {
        "mock": True,
        "stripe": bool(STRIPE_SECRET_KEY),
        "linepay": bool(LINEPAY_CHANNEL_ID and LINEPAY_CHANNEL_SECRET),
        "ecpay": bool(ECPAY_MERCHANT_ID and ECPAY_HASH_KEY and ECPAY_HASH_IV),
    }


async def _fetch(req):
    try:
        return await AsyncHTTPClient().fetch(req, raise_error=False)
    except Exception as exc:
        return None, str(exc)


async def charge(provider, amount, buyer_id, order_id, idempotency_key=None):
    """建立付款。回傳 PaymentResult。"""
    provider = provider or "mock"
    amount = float(amount)

    if provider == "mock":
        return PaymentResult(True, f"MOCK-{uuid.uuid4().hex[:12]}", "模擬付款成功")

    caps = configured_providers()
    if not caps.get(provider):
        return PaymentResult(
            False, "", f"{provider} 尚未設定金鑰（環境變數未提供）", "failed"
        )

    idem = idempotency_key or f"order-{order_id}-{buyer_id}"

    if provider == "stripe":
        body = urlencode(
            {
                "amount": str(int(round(amount * 100))),
                "currency": "twd",
                "automatic_payment_methods[enabled]": "true",
                "metadata[order_id]": str(order_id),
                "metadata[buyer_id]": str(buyer_id),
            }
        ).encode()
        req = HTTPRequest(
            "https://api.stripe.com/v1/payment_intents",
            method="POST",
            headers={
                "Authorization": f"Bearer {STRIPE_SECRET_KEY}",
                "Content-Type": "application/x-www-form-urlencoded",
                "Idempotency-Key": idem,
            },
            body=body,
            request_timeout=20,
        )
        resp, err = await _fetch(req)
        if err:
            return PaymentResult(False, "", f"Stripe 連線失敗：{err}", "failed")
        if resp.code >= 400:
            return PaymentResult(False, "", f"Stripe HTTP {resp.code}", "failed")
        try:
            data = json.loads(resp.body or b"{}")
        except ValueError:
            return PaymentResult(False, "", "Stripe 回應解析失敗", "failed")
        return PaymentResult(
            True,
            data.get("id", ""),
            "Stripe PaymentIntent 已建立，等待 webhook 確認",
            "pending",
        )

    if provider == "linepay":
        body = json.dumps(
            {
                "amount": int(round(amount)),
                "currency": "TWD",
                "orderId": f"{order_id}-{idem[:8]}",
                "packages": [
                    {"id": "pkg1", "amount": int(round(amount)), "name": "虔城商城訂單"}
                ],
            }
        ).encode()
        nonce = uuid.uuid4().hex
        body_str = json.dumps(
            json.loads(body), separators=(",", ":"), ensure_ascii=False
        )
        sig = (
            hmac.new(
                LINEPAY_CHANNEL_SECRET.encode(),
                (
                    LINEPAY_CHANNEL_SECRET + "/v2/payments/request" + nonce + body_str
                ).encode(),
                hashlib.sha256,
            )
            .hexdigest()
            .upper()
        )
        req = HTTPRequest(
            "https://api-pay.line.me/v2/payments/request",
            method="POST",
            headers={
                "Content-Type": "application/json",
                "X-LINE-ChannelId": LINEPAY_CHANNEL_ID,
                "X-LINE-ChannelSecret": LINEPAY_CHANNEL_SECRET,
                "X-LINE-Nonce": nonce,
                "X-LINE-Signature": sig,
            },
            body=body,
            request_timeout=20,
        )
        resp, err = await _fetch(req)
        if err or resp is None or resp.code >= 400:
            return PaymentResult(
                False, "", f"LINE Pay 請求失敗：{err or resp.code}", "failed"
            )
        try:
            data = json.loads(resp.body or b"{}")
        except ValueError:
            return PaymentResult(False, "", "LINE Pay 回應解析失敗", "failed")
        info = (data.get("info") or {}) if isinstance(data, dict) else {}
        return PaymentResult(
            True,
            str(info.get("transactionId", "")),
            "LINE Pay 付款請求已建立",
            "pending",
        )

    # ECPAY 需要 CheckMacValue 與 HTML form 導流，此處明確標示未完整支援
    return PaymentResult(False, "", f"{provider} 導流付款尚未完成整合", "failed")


def verify_stripe_signature(payload: bytes, sig_header: str, tolerance=300):
    """驗證 Stripe webhook 簽章，避免偽造付款通知。"""
    if not STRIPE_WEBHOOK_SECRET or not sig_header:
        return False, None
    parts = dict(p.split("=", 1) for p in sig_header.split(",") if "=" in p)
    ts = parts.get("t", "")
    v1 = parts.get("v1", "")
    if not ts or not v1:
        return False, None
    try:
        if abs(int(ts) - int(time.time())) > tolerance:
            return False, ts
    except ValueError:
        return False, ts
    signed = f"{ts}.".encode() + payload
    expect = hmac.new(
        STRIPE_WEBHOOK_SECRET.encode(), signed, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expect, v1), ts
