"""Application configuration loaded from environment variables (.env)."""

import os
from dotenv import load_dotenv

load_dotenv()


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise RuntimeError(f"Configuration error: {name} must be an integer, got {raw!r}.") from exc


HOST: str = os.getenv("HOST", "0.0.0.0").strip() or "0.0.0.0"
# Prefer platform-assigned PORT (Render/Railway) over WEB_PORT, defaulting to 8000.
WEB_PORT: int = (
    _get_int("PORT", 8000) if os.getenv("PORT", "").strip() else _get_int("WEB_PORT", 8000)
)
TCP_PORT: int = _get_int("TCP_PORT", 55555)
TCP_BACKLOG: int = _get_int("TCP_BACKLOG", 5)
ENABLE_TCP: bool = os.getenv("ENABLE_TCP", "true").strip().lower() in (
    "1",
    "true",
    "yes",
    "on",
)
DB_PATH: str = os.getenv("DB_PATH", "netchat.db").strip() or "netchat.db"
DATABASE_URL: str = os.getenv("DATABASE_URL", "").strip()
STORE_IP: bool = os.getenv("STORE_IP", "false").strip().lower() in (
    "1",
    "true",
    "yes",
    "on",
)

# Optional username that automatically receives the 'admin' role on registration.
ADMIN_USERNAME: str = os.getenv("ADMIN_USERNAME", "").strip().lower()

MAX_MESSAGE_LEN: int = _get_int("MAX_MESSAGE_LEN", 500)
MAX_FILE_MB: int = _get_int("MAX_FILE_MB", 5)
RATE_LIMIT_PER_SEC: int = _get_int("RATE_LIMIT_PER_SEC", 5)
ENABLE_ENCRYPTION: bool = os.getenv("ENABLE_ENCRYPTION", "true").strip().lower() in (
    "1",
    "true",
    "yes",
    "on",
)
