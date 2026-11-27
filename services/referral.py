"""Referral / recommendation system."""

from models.referral import create_referral, list_referrals
from models.user import add_tcoin, get_user


def register_referral(referrer_code, new_user_id):
    from models.db import get_conn

    conn = get_conn()
    ref = conn.execute(
        "SELECT id FROM users WHERE referral_code=?", (referrer_code,)
    ).fetchone()
    conn.close()
    if not ref:
        return False
    referrer_id = ref["id"]
    if referrer_id == new_user_id:
        return False
    create_referral(referrer_id, new_user_id, reward=20)
    add_tcoin(referrer_id, 20, f"referral reward user={new_user_id}")
    return True


def recommended_products(user):
    """Simple recommendation: faithful users see faith-discounted items first."""
    from models.product import list_products

    prods = list_products(active_only=True)
    if user and user.get("faith_verified"):
        prods.sort(key=lambda p: (-(p.get("faith_discount") or 0), -p.get("id", 0)))
    else:
        prods.sort(key=lambda p: -p.get("id", 0))
    return prods[:12]
