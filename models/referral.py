"""Referral helpers."""

from models.db import get_conn, row_to_dict


def create_referral(referrer_id, referred_id, reward=0):
    conn = get_conn()
    conn.execute(
        "INSERT INTO referrals (referrer_id, referred_id, reward_tcoin) VALUES (?,?,?)",
        (referrer_id, referred_id, reward),
    )
    conn.commit()
    conn.close()


def list_referrals(user_id):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM referrals WHERE referrer_id=? ORDER BY created_at DESC",
        (user_id,),
    ).fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]
