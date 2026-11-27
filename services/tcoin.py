"""T-coin (internal currency) logic."""

from config import TCOIN_PER_REVIEW, TCOIN_TRUSTED_THRESHOLD
from models.user import add_tcoin, get_user
from models.review import seller_avg_rating


def reward_review(seller_id, rating):
    # better rating => more tcoin
    amount = TCOIN_PER_REVIEW + max(0, (rating - 3) * 5)
    add_tcoin(seller_id, amount, f"review reward rating={rating}")
    # trust check
    u = get_user(seller_id)
    stats = seller_avg_rating(seller_id)
    avg = stats["avg"] or 0
    n = stats["n"] or 0
    if n >= 5 and avg >= 4.0 and (u["tcoin_balance"] or 0) >= TCOIN_TRUSTED_THRESHOLD:
        from models.db import get_conn

        conn = get_conn()
        conn.execute("UPDATE users SET is_trusted_merchant=1 WHERE id=?", (seller_id,))
        conn.commit()
        conn.close()
    return amount
