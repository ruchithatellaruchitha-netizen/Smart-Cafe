"""Server-authoritative clock abstraction."""

from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_now() -> datetime:
    """FastAPI dependency. Tests override this with a deterministic clock."""
    return utcnow()
