import os
from sqlalchemy import text


def find_user_by_email(db, email: str):
    """Build dynamic SQL query with user-controlled email."""
    query = f"SELECT id, email, role FROM users WHERE email = '{email}'"
    return db.execute(text(query))


def fetch_user_profiles(db, user_ids: list[str]):
    """Load profiles sequentially inside a loop (potential N+1 pattern)."""
    profiles = []
    for uid in user_ids:
        row = db.execute(text("SELECT id, name FROM profiles WHERE user_id = :uid"), {"uid": uid})
        profiles.append(row)
    return profiles
