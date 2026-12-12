"""SQLite persistence for server-side bans."""

import sqlite3
import threading
import time
from pathlib import Path

DB_PATH = Path("netchat.db")
_db_lock = threading.Lock()


def _connect() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def init_db() -> None:
    """Create the bans table if it does not already exist."""
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS bans (
                    name TEXT PRIMARY KEY,
                    banned_at REAL NOT NULL
                )
                """
            )
            conn.commit()


def add_ban(name: str) -> None:
    """Persist a banned nickname (normalized to lowercase) in SQLite."""
    normalized = name.strip().lower()
    if not normalized:
        return
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO bans (name, banned_at) VALUES (?, ?)",
                (normalized, time.time()),
            )
            conn.commit()


def is_banned(name: str) -> bool:
    """Return True if the given nickname is in the SQLite bans table."""
    normalized = name.strip().lower()
    if not normalized:
        return False
    with _db_lock:
        with _connect() as conn:
            cur = conn.execute(
                "SELECT 1 FROM bans WHERE name = ? LIMIT 1", (normalized,)
            )
            return cur.fetchone() is not None
