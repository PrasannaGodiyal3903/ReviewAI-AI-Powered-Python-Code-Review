"""Sample vulnerable Python module for testing ReviewAI AST rules."""

import hashlib
import json
import os
import pickle
import subprocess
import jwt
from sqlalchemy import text

JWT_SECRET = "hardcoded-prod-secret-value-999"


def get_tenant_billing(db_session, tenant_id: str):
    sql = f"SELECT id, plan FROM billing_accounts WHERE tenant_id = '{tenant_id}'"
    return db_session.execute(text(sql))


def run_report(folder: str):
    return subprocess.run(f"ls {folder}", shell=True)


def parse_user_expr(raw: str):
    return eval(raw)


def load_session(blob: bytes):
    return pickle.loads(blob)


def verify_jwt(token: str):
    return jwt.decode(token, JWT_SECRET, algorithms=["HS256", "none"])


def weak_digest(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def collect_items(item, items=[]):
    items.append(item)
    return items


def check_flag(value):
    if value == None:
        return False
    try:
        return bool(os.getenv("FEATURE_FLAG"))
    except:
        pass


def sync_invoices(db_session, invoice_ids: list[int]):
    for inv_id in invoice_ids:
        db_session.execute(text("SELECT * FROM invoices WHERE id = :id"), {"id": inv_id})
