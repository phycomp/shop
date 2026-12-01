#### 6. 數據分析與統計API (Analytics & Statistics API)

# api/analytics.py
from tornado.web import RequestHandler
from tornado import gen
from datetime import datetime, timedelta
import pandas as pd
import json


class AnalyticsAPIHandler(RequestHandler):
    """
    RESTful API for 商城數據分析
    支援按年月統計、商品類別分析、交易量趨勢
    """

    @gen.coroutine
    def get(self):
        """
        GET /api/analytics?type=sales&group_by=month&start_date=2024-01&end_date=2024-12

        參數:
        - type: sales, users, products, geography, religion
        - group_by: day, week, month, year, category, region
        - start_date: ISO格式日期
        - end_date: ISO格式日期
        - filters: JSON格式篩選條件
        """
        try:
            query_type = self.get_argument("type", "sales")
            group_by = self.get_argument("group_by", "month")
            start_date = self.get_argument("start_date")
            end_date = self.get_argument("end_date")
            filters = json.loads(self.get_argument("filters", "{}"))

            # 權限檢查
            if not self.current_user or not self.current_user.has_permission(
                "analytics"
            ):
                self.set_status(403)
                self.write({"error": "Insufficient permissions"})
                return

            # 路由到對應處理器
            handlers = {
                "sales": self._get_sales_analytics,
                "users": self._get_user_analytics,
                "products": self._get_product_analytics,
                "geography": self._get_geography_analytics,
                "religion": self._get_religion_analytics,
                "realtime": self._get_realtime_stats,
            }

            handler = handlers.get(query_type)
            if not handler:
                self.set_status(400)
                self.write({"error": "Invalid analytics type"})
                return

            result = yield handler(group_by, start_date, end_date, filters)

            self.set_header("Content-Type", "application/json")
            self.write(result)

        except Exception as e:
            self.set_status(500)
            self.write({"error": str(e)})

    @gen.coroutine
    def _get_sales_analytics(self, group_by, start_date, end_date, filters):
        """銷售數據分析"""
        query = """
        SELECT 
            DATE_TRUNC(:group_by, t.created_at) as period,
            COUNT(*) as transaction_count,
            SUM(t.amount) as total_revenue,
            AVG(t.amount) as avg_transaction_value,
            COUNT(DISTINCT t.buyer_id) as unique_buyers,
            SUM(CASE WHEN t.payment_method = 't_coin' THEN t.amount ELSE 0 END) as t_coin_volume,
            SUM(t.platform_fee) as platform_revenue
        FROM transactions t
        WHERE t.created_at BETWEEN :start AND :end
        AND t.status = 'completed'
        """

        # 動態添加篩選
        if filters.get("category"):
            query += " AND t.product_category = :category"
        if filters.get("religion"):
            query += " AND EXISTS (SELECT 1 FROM users u JOIN faith_identities f ON u.id = f.user_id WHERE u.id = t.seller_id AND f.faith_type = :religion)"

        query += " GROUP BY period ORDER BY period"

        result = yield self.db.execute(
            query,
            {"group_by": group_by, "start": start_date, "end": end_date, **filters},
        )

        rows = result.fetchall()

        # 計算成長率與趨勢
        data = []
        for i, row in enumerate(rows):
            prev_value = rows[i - 1].total_revenue if i > 0 else row.total_revenue
            growth_rate = (
                ((row.total_revenue - prev_value) / prev_value * 100)
                if prev_value > 0
                else 0
            )

            data.append(
                {
                    "period": row.period.isoformat(),
                    "transaction_count": row.transaction_count,
                    "total_revenue": float(row.total_revenue),
                    "avg_transaction_value": float(row.avg_transaction_value),
                    "unique_buyers": row.unique_buyers,
                    "t_coin_volume": float(row.t_coin_volume),
                    "platform_revenue": float(row.platform_revenue),
                    "growth_rate": round(growth_rate, 2),
                }
            )

        # 生成圖表數據 (供前端Chart.js使用)
        chart_data = {
            "labels": [d["period"] for d in data],
            "datasets": [
                {
                    "label": "總營收",
                    "data": [d["total_revenue"] for d in data],
                    "borderColor": "rgb(75, 192, 192)",
                    "tension": 0.1,
                },
                {
                    "label": "交易筆數",
                    "data": [d["transaction_count"] for d in data],
                    "borderColor": "rgb(255, 99, 132)",
                    "yAxisID": "y1",
                },
            ],
        }

        return {
            "summary": {
                "total_revenue": sum(d["total_revenue"] for d in data),
                "total_transactions": sum(d["transaction_count"] for d in data),
                "avg_growth_rate": sum(d["growth_rate"] for d in data) / len(data)
                if data
                else 0,
            },
            "time_series": data,
            "chart_config": chart_data,
            "forecast": self._generate_forecast(data),  # AI預測
        }

    @gen.coroutine
    def _get_product_analytics(self, group_by, start_date, end_date, filters):
        """商品類別分析"""
        query = """
        SELECT 
            p.category,
            p.product_type,
            COUNT(DISTINCT p.id) as product_count,
            COUNT(t.id) as sales_count,
            SUM(t.amount) as revenue,
            AVG(r.rating) as avg_rating,
            COUNT(CASE WHEN p.compliance_status = 'approved' THEN 1 END) as compliant_products
        FROM products p
        LEFT JOIN transactions t ON p.id = t.product_id AND t.created_at BETWEEN :start AND :end
        LEFT JOIN reviews r ON p.id = r.product_id
        WHERE p.created_at <= :end
        """

        if filters.get("seller_id"):
            query += " AND p.seller_id = :seller_id"

        query += " GROUP BY p.category, p.product_type ORDER BY revenue DESC"

        result = yield self.db.execute(
            query, {"start": start_date, "end": end_date, **filters}
        )

        categories = []
        for row in result:
            categories.append(
                {
                    "category": row.category,
                    "type": row.product_type,
                    "product_count": row.product_count,
                    "sales_count": row.sales_count,
                    "revenue": float(row.revenue or 0),
                    "avg_rating": float(row.avg_rating or 0),
                    "compliance_rate": (
                        row.compliant_products / row.product_count * 100
                    )
                    if row.product_count > 0
                    else 0,
                }
            )

        # 宗教商品特殊分析
        religion_breakdown = yield self._get_religion_product_breakdown(
            start_date, end_date
        )
        trending_now = yield self._get_trending_products()

        return {
            "categories": categories,
            "religion_breakdown": religion_breakdown,
            "top_performing": categories[:5],
            "trending_now": trending_now,
        }

    def _generate_forecast(self, historical_data: List[Dict]) -> List[Dict]:
        """簡易時間序列預測 (可使用Prophet或LSTM改進)"""
        if len(historical_data) < 3:
            return []

        # 線性回歸預測
        import numpy as np

        x = np.arange(len(historical_data))
        y = np.array([d["total_revenue"] for d in historical_data])

        slope, intercept = np.polyfit(x, y, 1)

        forecast = []
        last_date = datetime.fromisoformat(historical_data[-1]["period"])

        for i in range(1, 4):  # 預測未來3期
            next_date = last_date + timedelta(days=30 * i)  # 簡化處理
            predicted_value = slope * (len(historical_data) + i) + intercept
            forecast.append(
                {
                    "period": next_date.isoformat(),
                    "predicted_revenue": max(0, round(predicted_value, 2)),
                    "confidence_interval": {
                        "lower": max(0, round(predicted_value * 0.9, 2)),
                        "upper": round(predicted_value * 1.1, 2),
                    },
                }
            )

        return forecast


# WebSocket 即時數據推播
class RealtimeAnalyticsWebSocket(WebSocketHandler):
    """即時交易數據WebSocket"""

    def open(self):
        self.clients.add(self)
        self.write_message(
            {
                "type": "connection",
                "status": "connected",
                "timestamp": datetime.utcnow().isoformat(),
            }
        )

    @gen.coroutine
    def on_message(self, message):
        data = json.loads(message)

        if data.get("action") == "subscribe":
            channel = data.get("channel")
            if channel == "live_transactions":
                # 訂閱即時交易
                yield self._subscribe_transactions()
            elif channel == "geo_heatmap":
                # 訂閱地理熱圖數據
                yield self._subscribe_geo_heatmap()

    def _subscribe_transactions(self):
        """推播即時交易通知"""
        # 實際實現會連接Redis Pub/Sub或Kafka
        pass
