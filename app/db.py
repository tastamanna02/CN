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
    """Create the users, sessions, bans, and messages tables if they do not exist."""
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE COLLATE NOCASE NOT NULL,
                    display_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    created_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    expires_at REAL NOT NULL,
                    created_at REAL NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
                )
                """
            )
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


def create_user(
    username: str, display_name: str, password_hash: str, role: str = "user"
) -> dict | None:
    """Insert a new user; return the user dict or None if username is taken."""
    now = time.time()
    with _db_lock:
        with _connect() as conn:
            try:
                cur = conn.execute(
                    """
                    INSERT INTO users (username, display_name, password_hash, role, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (username, display_name, password_hash, role, now),
                )
                conn.commit()
                user_id = cur.lastrowid
            except sqlite3.IntegrityError:
                return None
    return {
        "id": user_id,
        "username": username,
        "display_name": display_name,
        "role": role,
        "created_at": now,
    }


def get_user_by_username(username: str) -> dict | None:
    """Fetch a user row (including password_hash) by case-insensitive username."""
    with _db_lock:
        with _connect() as conn:
            cur = conn.execute(
                """
                SELECT id, username, display_name, password_hash, role, created_at
                FROM users
                WHERE username = ? COLLATE NOCASE
                LIMIT 1
                """,
                (username,),
            )
            row = cur.fetchone()
    if row is None:
        return None
    return {
        "id": row[0],
        "username": row[1],
        "display_name": row[2],
        "password_hash": row[3],
        "role": row[4],
        "created_at": row[5],
    }


def set_user_role(username: str, role: str) -> bool:
    """Update a user's role ('user' or 'admin'); return True if a row was updated."""
    with _db_lock:
        with _connect() as conn:
            cur = conn.execute(
                "UPDATE users SET role = ? WHERE username = ? COLLATE NOCASE",
                (role, username),
            )
            conn.commit()
            return cur.rowcount > 0


def create_session(token_hash: str, user_id: int, expires_at: float) -> None:
    """Store a hashed session token in SQLite."""
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (token_hash, user_id, expires_at, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (token_hash, user_id, expires_at, time.time()),
            )
            conn.commit()


def get_session_user(token_hash: str) -> dict | None:
    """Look up a non-expired session by token_hash and return the associated user."""
    now = time.time()
    with _db_lock:
        with _connect() as conn:
            cur = conn.execute(
                """
                SELECT u.id, u.username, u.display_name, u.role, s.expires_at
                FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = ?
                LIMIT 1
                """,
                (token_hash,),
            )
            row = cur.fetchone()
            if row is None:
                return None
            if row[4] <= now:
                conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
                conn.commit()
                return None
    return {
        "id": row[0],
        "username": row[1],
        "display_name": row[2],
        "role": row[3],
    }


def delete_session(token_hash: str) -> None:
    """Delete a session by its hashed token."""
    with _db_lock:
        with _connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
            conn.commit()
