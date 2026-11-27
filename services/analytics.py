"""Analytics aggregation for charts."""

from models.db import get_conn, row_to_dict


def sales_by_month(year=None):
    conn = get_conn()
    q = """SELECT strftime('%Y-%m', created_at) as ym, COUNT(*) as orders, COALESCE(SUM(total),0) as revenue
           FROM orders WHERE status IN ('paid','shipped','completed')"""
    args = []
    if year:
        q += " AND strftime('%Y', created_at)=?"
        args.append(str(year))
    q += " GROUP BY ym ORDER BY ym"
    rows = conn.execute(q, args).fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]


def top_categories():
    conn = get_conn()
    rows = conn.execute("""SELECT p.category, COUNT(oi.id) as units, COALESCE(SUM(oi.qty*oi.unit_price),0) as revenue
        FROM order_items oi JOIN products p ON oi.product_id=p.id GROUP BY p.category ORDER BY revenue DESC""").fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]


def user_growth_by_month():
    conn = get_conn()
    rows = conn.execute("""SELECT strftime('%Y-%m', created_at) as ym, COUNT(*) as users
        FROM users GROUP BY ym ORDER BY ym""").fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]


def product_type_stats():
    conn = get_conn()
    rows = conn.execute(
        """SELECT product_type, COUNT(*) as n FROM products GROUP BY product_type"""
    ).fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]


# ---------------------------------------------------------------------------
# 年度盈利規劃
# ---------------------------------------------------------------------------
from config import FIXED_COST_MONTHLY, PAYMENT_FEE_RATE, PLATFORM_FEE_RATE  # noqa: E402


def monthly_profit(year=None):
    """以實際訂單推算月營收／平台費／支付費／毛利。

    注意：歷史訂單沒有成本欄位，platform_fee 為 0 時以 PLATFORM_FEE_RATE 估算，
    屬「假說」，需以財務資料回填後才能當實績。
    """
    rows = sales_by_month(year)
    out = []
    for r in rows:
        revenue = float(r.get("revenue") or 0)
        platform = float(r.get("platform_fee") or 0) or revenue * PLATFORM_FEE_RATE
        payment = revenue * PAYMENT_FEE_RATE
        gross = revenue - platform - payment
        out.append(
            {
                "ym": r.get("ym"),
                "orders": r.get("orders", 0),
                "revenue": round(revenue, 2),
                "platform_fee": round(platform, 2),
                "payment_fee": round(payment, 2),
                "gross_profit": round(gross, 2),
                "net_profit": round(gross - FIXED_COST_MONTHLY, 2),
            }
        )
    return out


def linear_forecast(points, months=3):
    """以最小平方法預測未來 N 期數值；資料不足時回傳 0。"""
    if not points:
        return [0.0] * months
    n = len(points)
    xs = list(range(n))
    mx = sum(xs) / n
    my = sum(points) / n
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return [round(my, 2)] * months
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, points)) / den
    intercept = my - slope * mx
    return [round(intercept + slope * (n + i), 2) for i in range(months)]


def revenue_plan(params):
    """依假設試算年度營收與損益（非實績）。"""
    gmv = float(params.get("gmv", 0) or 0)
    take = float(params.get("take_rate", PLATFORM_FEE_RATE) or 0)
    pfee = float(params.get("payment_fee_rate", PAYMENT_FEE_RATE) or 0)
    fixed = float(params.get("fixed_cost_monthly", FIXED_COST_MONTHLY) or 0)
    variable = float(params.get("variable_cost_monthly", 0) or 0)
    months = int(params.get("months", 12) or 12)

    monthly_revenue = gmv * take / months
    monthly_payment_fee = gmv * pfee / months
    monthly_total_cost = fixed + variable
    monthly_profit = monthly_revenue - monthly_payment_fee - monthly_total_cost
    margin = take - pfee
    break_even = round(monthly_total_cost / margin, 2) if margin > 0 else None

    rows = []
    for i in range(1, months + 1):
        rows.append(
            {
                "month": i,
                "gmv": round(gmv / months, 2),
                "revenue": round(monthly_revenue, 2),
                "payment_fee": round(monthly_payment_fee, 2),
                "cost": round(monthly_total_cost, 2),
                "profit": round(monthly_profit, 2),
                "cumulative_profit": round(monthly_profit * i, 2),
            }
        )

    return {
        "assumptions": {
            "gmv": gmv,
            "take_rate": take,
            "payment_fee_rate": pfee,
            "fixed_cost_monthly": fixed,
            "variable_cost_monthly": variable,
            "months": months,
        },
        "monthly": rows,
        "annual": {
            "gmv": round(gmv, 2),
            "revenue": round(monthly_revenue * months, 2),
            "payment_fee": round(monthly_payment_fee * months, 2),
            "cost": round(monthly_total_cost * months, 2),
            "profit": round(monthly_profit * months, 2),
            "break_even_monthly_gmv": break_even,
        },
        "evidence": "假說：所有參數為使用者輸入或環境預設，尚無官方/財務來源佐證；不得視為實績。",
    }
