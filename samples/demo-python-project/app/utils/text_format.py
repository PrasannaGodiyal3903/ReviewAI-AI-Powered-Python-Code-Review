"""Clean helper module with zero intentional issues."""


def normalize_slug(raw_value: str) -> str:
    """Normalize a human-readable title into a URL-safe lowercase slug."""
    cleaned = "-".join(part for part in raw_value.strip().lower().split() if part)
    return cleaned or "untitled"
