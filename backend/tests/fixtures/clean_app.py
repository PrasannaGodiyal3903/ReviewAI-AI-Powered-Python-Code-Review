"""Sample clean Python module that should trigger zero AST findings."""

import hashlib
import os
import subprocess
from sqlalchemy import text
import yaml


def get_secret_key() -> str:
    return os.getenv("JWT_SECRET", "")


def get_tenant_billing(db_session, tenant_id: str):
    stmt = text("SELECT id, plan FROM billing_accounts WHERE tenant_id = :tenant_id")
    return db_session.execute(stmt, {"tenant_id": tenant_id})


def list_folder_safe(folder: str):
    return subprocess.run(["ls", folder], shell=False, check=True)


def load_yaml_safe(raw_yaml: str):
    return yaml.safe_load(raw_yaml)


def strong_digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def collect_items(item: str, items: list[str] | None = None) -> list[str]:
    if items is None:
        items = []
    items.append(item)
    return items


def check_value(value: object) -> bool:
    if value is None:
        return False
    try:
        return bool(value)
    except ValueError:
        return False
