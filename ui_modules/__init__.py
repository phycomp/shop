"""Tornado UI Modules（tornadoUI）for 虔城宗教信徒商城。

每個 module 自帶模板；需要資源的 module 用 embedded_css / embedded_javascript
自我封裝，不依賴外部 CDN。
"""

import tornado.web

from config import LLM_MODEL
from models.db import get_conn
from services.payment import configured_providers


class ProductCard(tornado.web.UIModule):
    def render(self, product):
        return self.render_string("modules/product_card.html", product=product)


class NavBar(tornado.web.UIModule):
    def render(self, user):
        return self.render_string("modules/navbar.html", user=user)


class Flash(tornado.web.UIModule):
    def render(self, messages):
        return self.render_string("modules/flash.html", messages=messages)


class FaithBadge(tornado.web.UIModule):
    """信仰身份標記。"""

    def render(self, user):
        level = (user or {}).get("faith_level", "none")
        verified = bool((user or {}).get("faith_verified"))
        return self.render_string(
            "modules/faith_badge.html", level=level, verified=verified
        )


class CartBadge(tornado.web.UIModule):
    """購物車件數標記（直接查 DB，無需 handler 額外傳參）。"""

    def render(self, user):
        count = 0
        if user:
            conn = get_conn()
            row = conn.execute(
                "SELECT COALESCE(SUM(qty),0) AS n FROM cart WHERE user_id=?",
                (user.get("id"),),
            ).fetchone()
            conn.close()
            count = int(row["n"] if row else 0)
        return self.render_string("modules/cart_badge.html", count=count)


class PaymentSelector(tornado.web.UIModule):
    """付款方式選擇器；只列出已設定金鑰的 provider。"""

    def render(self, selected="mock"):
        providers = configured_providers()
        return self.render_string(
            "modules/payment_selector.html",
            providers=providers,
            selected=selected,
        )

    def embedded_css(self):
        return ".pay-opt{margin:.3rem 0}.pay-opt small{color:#888}"


class KpiCard(tornado.web.UIModule):
    """數值卡片，供年度盈利規劃使用。"""

    def render(self, label, value, note=""):
        return self.render_string(
            "modules/kpi_card.html", label=label, value=value, note=note
        )

    def embedded_css(self):
        return (
            ".kpi{display:inline-block;padding:1rem;margin:.4rem;"
            "border:1px solid #ddd;border-radius:8px;min-width:150px;"
            "vertical-align:top}.kpi b{display:block;font-size:1.4rem}"
            ".kpi small{color:#777}"
        )


class AiChat(tornado.web.UIModule):
    """本地 LLM 對話元件；JS 只打站內 API，不暴露模型端點。"""

    def render(self, model=None):
        return self.render_string("modules/ai_chat.html", model=model or LLM_MODEL)

    def embedded_css(self):
        return (
            ".aichat{border:1px solid #ddd;border-radius:8px;padding:1rem;"
            "max-width:760px}.aichat .log{height:320px;overflow:auto;"
            "background:#fafafa;padding:.6rem;border-radius:6px;white-space:pre-wrap}"
            ".aichat .row{display:flex;gap:.5rem;margin-top:.6rem}"
            ".aichat input{flex:1;padding:.5rem}.aichat .who{font-weight:600}"
        )

    def embedded_javascript(self):
        return """
        (function () {
          var box = document.getElementById('aichat-log');
          var input = document.getElementById('aichat-input');
          var send = document.getElementById('aichat-send');
          if (!box || !input || !send) return;
          var history = [];
          function append(who, text) {
            var d = document.createElement('div');
            var w = document.createElement('span');
            w.className = 'who'; w.textContent = who + '：';
            d.appendChild(w); d.appendChild(document.createTextNode(text));
            box.appendChild(d); box.scrollTop = box.scrollHeight;
          }
          send.addEventListener('click', async function () {
            var text = input.value.trim();
            if (!text) return;
            append('你', text); input.value = '';
            history.push({role: 'user', content: text});
            append('助理', '思考中…');
            try {
              var r = await fetch('/api/llm/chat', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({messages: history.slice(-8)})
              });
              var data = await r.json();
              box.removeChild(box.lastChild);
              append('助理', data.ok ? data.reply : ('錯誤：' + (data.error || r.status)));
              if (data.ok) history.push({role: 'assistant', content: data.reply});
            } catch (e) {
              box.removeChild(box.lastChild);
              append('助理', '連線失敗：' + e);
            }
          });
          input.addEventListener('keydown', function (e) {
            if (e.key === 'Enter') { e.preventDefault(); send.click(); }
          });
        })();
        """
