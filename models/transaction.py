"""Audit/transaction log helpers."""

import json
from models.db import get_conn, row_to_dict


def log_audit(actor_id, entity_type, entity_id, action, before=None, after=None):
    conn = get_conn()
    conn.execute(
        "INSERT INTO audit_log (actor_id, entity_type, entity_id, action, before_state, after_state) VALUES (?,?,?,?,?,?)",
        (
            actor_id,
            entity_type,
            entity_id,
            action,
            json.dumps(before) if before is not None else None,
            json.dumps(after) if after is not None else None,
        ),
    )
    conn.commit()
    conn.close()


def log_transaction(order_id, user_id, action, amount=None, detail=None):
    conn = get_conn()
    conn.execute(
        "INSERT INTO transactions (order_id, user_id, action, amount, detail) VALUES (?,?,?,?,?)",
        (order_id, user_id, action, amount, detail),
    )
    conn.commit()
    conn.close()


def list_audit(entity_type=None, entity_id=None, limit=100):
    conn = get_conn()
    q = "SELECT * FROM audit_log WHERE 1=1"
    args = []
    if entity_type:
        q += " AND entity_type=?"
        args.append(entity_type)
    if entity_id:
        q += " AND entity_id=?"
        args.append(entity_id)
    rows = conn.execute(
        q + " ORDER BY created_at DESC LIMIT ?", args + [limit]
    ).fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]
