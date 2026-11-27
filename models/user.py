"""User model helpers."""

import hashlib
import hmac
import secrets
import sqlite3

from config import ADMIN_USERNAMES
from models.db import get_conn, row_to_dict

PBKDF2_ITERATIONS = 200_000


def hash_password(pw, iterations=PBKDF2_ITERATIONS):
    """PBKDF2-HMAC-SHA256 + 隨機 salt（取代舊的無 salt SHA-256）。"""
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${dk.hex()}"


def verify_password(pw, stored):
    """回傳 (是否通過, 是否為舊格式)；舊格式供登入時自動升級。"""
    if not stored:
        return False, False
    if stored.startswith("pbkdf2_sha256$"):
        try:
            _, iterations, salt_hex, hash_hex = stored.split("$")
            dk = hashlib.pbkdf2_hmac(
                "sha256",
                pw.encode("utf-8"),
                bytes.fromhex(salt_hex),
                int(iterations),
            )
            return hmac.compare_digest(dk.hex(), hash_hex), False
        except (ValueError, TypeError):
            return False, False
    legacy = hashlib.sha256(pw.encode("utf-8")).hexdigest()
    return hmac.compare_digest(legacy, stored), True


def upgrade_password(user_id, pw):
    conn = get_conn()
    conn.execute(
        "UPDATE users SET password_hash=? WHERE id=?",
        (hash_password(pw), user_id),
    )
    conn.commit()
    conn.close()


def is_admin(user):
    """管理員：DB 旗標或 ADMIN_USERNAMES 名單。"""
    if not user:
        return False
    if user.get("is_admin"):
        return True
    return user.get("username") in ADMIN_USERNAMES


def create_user(username, password, email=None, faith_level="none"):
    conn = get_conn()
    try:
        code = secrets.token_hex(6)
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, email, faith_level, referral_code) VALUES (?,?,?,?,?)",
            (username, hash_password(password), email, faith_level, code),
        )
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def get_user_by_username(username):
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    conn.close()
    return row_to_dict(row)


def get_user(user_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    conn.close()
    return row_to_dict(row)


def verify_user(username, password):
    u = get_user_by_username(username)
    if not u:
        return None
    ok, legacy = verify_password(password, u["password_hash"])
    if not ok:
        return None
    if legacy:
        upgrade_password(u["id"], password)
    return u


def update_faith(user_id, faith_level, verified=False):
    conn = get_conn()
    conn.execute(
        "UPDATE users SET faith_level=?, faith_verified=? WHERE id=?",
        (faith_level, 1 if verified else 0, user_id),
    )
    conn.commit()
    conn.close()


def add_tcoin(user_id, amount, reason=""):
    conn = get_conn()
    conn.execute(
        "UPDATE users SET tcoin_balance = tcoin_balance + ? WHERE id=?",
        (amount, user_id),
    )
    conn.execute(
        "INSERT INTO transactions (user_id, action, amount, detail) VALUES (?,?,?,?)",
        (user_id, "tcoin_credit", amount, reason),
    )
    conn.commit()
    conn.close()


def is_faithful(user):
    return bool(user and user.get("faith_verified"))
