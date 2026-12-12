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
    """Create the bans and messages tables if they do not already exist."""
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
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    room TEXT NOT NULL,
                    sender TEXT NOT NULL,
                    text TEXT NOT NULL,
                    ts REAL NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_messages_room_id ON messages (room, id)"
            )
            conn.commit()


def save_message(room: str, sender: str, text: str, ts: float | None = None) -> None:
    """Persist a room chat message in SQLite."""
    timestamp = ts if ts is not None else time.time()
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                "INSERT INTO messages (room, sender, text, ts) VALUES (?, ?, ?, ?)",
                (room, sender, text, timestamp),
            )
            conn.commit()


def get_recent_messages(room: str, limit: int = 50) -> list[dict]:
    """Return the last `limit` messages for a room, ordered oldest to newest."""
    with _db_lock:
        with _connect() as conn:
            cur = conn.execute(
                """
                SELECT room, sender, text, ts
                FROM messages
                WHERE room = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (room, limit),
            )
            rows = cur.fetchall()
    rows.reverse()
    return [
        {"room": r[0], "sender": r[1], "text": r[2], "ts": r[3]}
        for r in rows
    ]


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


def list_bans() -> list[dict]:
    """Return all banned nicknames and timestamps, newest first."""
    with _db_lock:
        with _connect() as conn:
            cur = conn.execute(
                "SELECT name, banned_at FROM bans ORDER BY banned_at DESC"
            )
            rows = cur.fetchall()
    return [{"name": r[0], "banned_at": r[1]} for r in rows]
