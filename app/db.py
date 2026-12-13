"""SQLite persistence for server-side bans."""

import os
import re
import sqlite3
import threading
import time
import unicodedata
from pathlib import Path

DB_PATH = Path(os.getenv("DB_PATH", "netchat.db").strip() or "netchat.db")
_db_lock = threading.Lock()
_ASCII_USERNAME_RE = re.compile(r"^[a-z0-9_]{3,20}$", re.ASCII)


def _canonical_key(raw: str) -> str:
    """Normalize a username/ban key via strip + NFKC + casefold."""
    if not isinstance(raw, str):
        return ""
    return unicodedata.normalize("NFKC", raw.strip()).casefold()


def _migration_base_key(raw: str) -> str:
    """Produce a valid ASCII [a-z0-9_]{3,20} key for legacy rows during migration."""
    key = _canonical_key(raw)
    if _ASCII_USERNAME_RE.match(key):
        return key
    sanitized = re.sub(r"[^a-z0-9_]", "_", key)[:20]
    while len(sanitized) < 3:
        sanitized += "_"
    return sanitized


def _migrate_usernames_and_unique_index(conn: sqlite3.Connection) -> None:
    """Populate username_key, resolve any duplicates safely, and create UNIQUE index."""
    rows = conn.execute(
        "SELECT id, username, username_key FROM users ORDER BY id ASC"
    ).fetchall()
    seen: set[str] = set()
    now = time.time()
    renamed_report: list[str] = []

    for uid, uname, ukey in rows:
        base = _migration_base_key(uname)
        if base not in seen:
            seen.add(base)
            if ukey != base:
                conn.execute(
                    "UPDATE users SET username_key = ? WHERE id = ?",
                    (base, uid),
                )
            continue

        # Duplicate detected: keep oldest account unchanged, rename later duplicate.
        n = 2
        while True:
            suffix = f"_{n}"
            candidate = f"{base[:20 - len(suffix)]}{suffix}"
            if candidate not in seen:
                break
            n += 1
        seen.add(candidate)
        conn.execute(
            "UPDATE users SET username = ?, username_key = ? WHERE id = ?",
            (candidate, candidate, uid),
        )
        conn.execute(
            "INSERT INTO migration_log (old_username, new_username, user_id, reason, migrated_at) VALUES (?, ?, ?, ?, ?)",
            (uname, candidate, uid, "duplicate_username_key", now),
        )
        renamed_report.append(f"id={uid}: '{uname}' -> '{candidate}'")

    if renamed_report:
        print("[MIGRATION] Resolved duplicate usernames:", "; ".join(renamed_report))

    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username_key ON users(username_key)"
    )


def _connect() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def init_db() -> None:
    """Create tables and safely migrate existing NetChat databases without data loss."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE COLLATE NOCASE NOT NULL,
                    username_key TEXT NOT NULL DEFAULT '',
                    display_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    find_mode TEXT NOT NULL DEFAULT 'anyone_with_username',
                    created_at REAL NOT NULL
                )
                """
            )
            # Safe migration for existing users table lacking find_mode or username_key
            cols = {r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
            if "find_mode" not in cols:
                conn.execute(
                    "ALTER TABLE users ADD COLUMN find_mode TEXT NOT NULL DEFAULT 'anyone_with_username'"
                )
            if "username_key" not in cols:
                conn.execute(
                    "ALTER TABLE users ADD COLUMN username_key TEXT NOT NULL DEFAULT ''"
                )

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS migration_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    old_username TEXT NOT NULL,
                    new_username TEXT NOT NULL,
                    user_id INTEGER NOT NULL,
                    reason TEXT NOT NULL,
                    migrated_at REAL NOT NULL
                )
                """
            )
            _migrate_usernames_and_unique_index(conn)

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
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS contacts (
                    user_id INTEGER NOT NULL,
                    contact_id INTEGER NOT NULL,
                    created_at REAL NOT NULL,
                    PRIMARY KEY (user_id, contact_id),
                    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
                    FOREIGN KEY (contact_id) REFERENCES users (id) ON DELETE CASCADE
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS contact_requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    from_user INTEGER NOT NULL,
                    to_user INTEGER NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at REAL NOT NULL,
                    FOREIGN KEY (from_user) REFERENCES users (id) ON DELETE CASCADE,
                    FOREIGN KEY (to_user) REFERENCES users (id) ON DELETE CASCADE
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS blocks (
                    user_id INTEGER NOT NULL,
                    blocked_id INTEGER NOT NULL,
                    created_at REAL NOT NULL,
                    PRIMARY KEY (user_id, blocked_id),
                    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
                    FOREIGN KEY (blocked_id) REFERENCES users (id) ON DELETE CASCADE
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS rooms (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE COLLATE NOCASE NOT NULL,
                    owner_id INTEGER,
                    visibility TEXT NOT NULL DEFAULT 'private',
                    description TEXT NOT NULL DEFAULT '',
                    created_at REAL NOT NULL,
                    FOREIGN KEY (owner_id) REFERENCES users (id) ON DELETE SET NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS room_members (
                    room_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    role TEXT NOT NULL DEFAULT 'member',
                    joined_at REAL NOT NULL,
                    PRIMARY KEY (room_id, user_id),
                    FOREIGN KEY (room_id) REFERENCES rooms (id) ON DELETE CASCADE,
                    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS invites (
                    token_hash TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    target_id INTEGER NOT NULL,
                    created_by INTEGER NOT NULL,
                    expires_at REAL NOT NULL,
                    max_uses INTEGER NOT NULL DEFAULT 20,
                    uses INTEGER NOT NULL DEFAULT 0,
                    revoked INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL,
                    FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE CASCADE
                )
                """
            )

            # Migrate existing rooms from messages (private by default, members = users who sent a message)
            _migrate_legacy_rooms(conn)
            conn.commit()


def _migrate_legacy_rooms(conn: sqlite3.Connection) -> None:
    """Ensure legacy message rooms exist as private rooms with only prior senders as members."""
    now = time.time()
    room_rows = conn.execute(
        "SELECT DISTINCT room FROM messages WHERE room NOT LIKE 'dm:%'"
    ).fetchall()
    for (room_name,) in room_rows:
        existing = conn.execute(
            "SELECT id FROM rooms WHERE name = ? COLLATE NOCASE", (room_name,)
        ).fetchone()
        if existing is None:
            cur = conn.execute(
                "INSERT INTO rooms (name, owner_id, visibility, description, created_at) VALUES (?, NULL, 'private', '', ?)",
                (room_name, now),
            )
            room_id = cur.lastrowid
        else:
            room_id = existing[0]

        senders = conn.execute(
            "SELECT DISTINCT sender FROM messages WHERE room = ?", (room_name,)
        ).fetchall()
        for (sender_name,) in senders:
            u = conn.execute(
                "SELECT id FROM users WHERE username = ? COLLATE NOCASE", (sender_name,)
            ).fetchone()
            if u is not None:
                conn.execute(
                    "INSERT OR IGNORE INTO room_members (room_id, user_id, role, joined_at) VALUES (?, ?, 'member', ?)",
                    (room_id, u[0], now),
                )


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
    """Persist a banned nickname (canonicalized) in SQLite."""
    normalized = _canonical_key(name)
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
    """Return True if the given canonicalized nickname is in the SQLite bans table."""
    normalized = _canonical_key(name)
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
    username: str,
    display_name: str,
    password_hash: str,
    role: str = "user",
    username_key: str | None = None,
) -> dict | None:
    """Insert a new user in a single transaction; return None on IntegrityError."""
    now = time.time()
    ukey = _canonical_key(username_key or username)
    if not _ASCII_USERNAME_RE.match(ukey):
        return None
    with _db_lock:
        with _connect() as conn:
            try:
                cur = conn.execute(
                    """
                    INSERT INTO users (username, username_key, display_name, password_hash, role, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (username, ukey, display_name, password_hash, role, now),
                )
                conn.commit()
                user_id = cur.lastrowid
            except sqlite3.IntegrityError:
                return None
    return {
        "id": user_id,
        "username": username,
        "username_key": ukey,
        "display_name": display_name,
        "role": role,
        "find_mode": "anyone_with_username",
        "created_at": now,
    }


def get_user_by_username(username: str) -> dict | None:
    """Fetch a user row (including password_hash) by canonical username_key."""
    ukey = _canonical_key(username)
    if not _ASCII_USERNAME_RE.match(ukey):
        return None
    with _db_lock:
        with _connect() as conn:
            cur = conn.execute(
                """
                SELECT id, username, display_name, password_hash, role, find_mode, created_at
                FROM users
                WHERE username_key = ?
                LIMIT 1
                """,
                (ukey,),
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
        "find_mode": row[5],
        "created_at": row[6],
    }


def get_user_by_id(user_id: int) -> dict | None:
    """Fetch public user fields by user ID."""
    with _db_lock:
        with _connect() as conn:
            row = conn.execute(
                "SELECT id, username, display_name, role, find_mode FROM users WHERE id = ? LIMIT 1",
                (user_id,),
            ).fetchone()
    if row is None:
        return None
    return {
        "id": row[0],
        "username": row[1],
        "display_name": row[2],
        "role": row[3],
        "find_mode": row[4],
    }


def update_user_settings(user_id: int, display_name: str | None = None, find_mode: str | None = None) -> dict | None:
    """Update a user's display_name and/or find_mode."""
    with _db_lock:
        with _connect() as conn:
            if display_name is not None:
                conn.execute("UPDATE users SET display_name = ? WHERE id = ?", (display_name, user_id))
            if find_mode is not None:
                conn.execute("UPDATE users SET find_mode = ? WHERE id = ?", (find_mode, user_id))
            conn.commit()
    return get_user_by_id(user_id)


def set_user_role(username: str, role: str) -> bool:
    """Update a user's role ('user' or 'admin'); return True if a row was updated."""
    ukey = _canonical_key(username)
    if not _ASCII_USERNAME_RE.match(ukey):
        return False
    with _db_lock:
        with _connect() as conn:
            cur = conn.execute(
                "UPDATE users SET role = ? WHERE username_key = ?",
                (role, ukey),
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
                SELECT u.id, u.username, u.display_name, u.role, u.find_mode, s.expires_at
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
            if row[5] <= now:
                conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
                conn.commit()
                return None
    return {
        "id": row[0],
        "username": row[1],
        "display_name": row[2],
        "role": row[3],
        "find_mode": row[4],
    }


def delete_session(token_hash: str) -> None:
    """Delete a session by its hashed token."""
    with _db_lock:
        with _connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
            conn.commit()


# --- Contacts, Requests, and Blocks ---

def dm_room_key(user_a: str, user_b: str) -> str:
    """Canonical sorted room key for a two-person private conversation."""
    a, b = sorted([user_a.strip().lower(), user_b.strip().lower()])
    return f"dm:{a}:{b}"


def are_contacts(user_id_a: int, user_id_b: int) -> bool:
    """Return True if two users are accepted contacts."""
    with _db_lock:
        with _connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM contacts WHERE user_id = ? AND contact_id = ? LIMIT 1",
                (user_id_a, user_id_b),
            ).fetchone()
            return row is not None


def add_contact_pair(user_id_a: int, user_id_b: int) -> None:
    """Store bidirectional contact rows for two users."""
    now = time.time()
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO contacts (user_id, contact_id, created_at) VALUES (?, ?, ?)",
                (user_id_a, user_id_b, now),
            )
            conn.execute(
                "INSERT OR IGNORE INTO contacts (user_id, contact_id, created_at) VALUES (?, ?, ?)",
                (user_id_b, user_id_a, now),
            )
            conn.commit()


def remove_contact_pair(user_id_a: int, user_id_b: int) -> None:
    """Remove bidirectional contact rows."""
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                "DELETE FROM contacts WHERE (user_id = ? AND contact_id = ?) OR (user_id = ? AND contact_id = ?)",
                (user_id_a, user_id_b, user_id_b, user_id_a),
            )
            conn.commit()


def get_contacts(user_id: int) -> list[dict]:
    """Return accepted contacts for user_id (username, display_name, created_at)."""
    with _db_lock:
        with _connect() as conn:
            rows = conn.execute(
                """
                SELECT u.id, u.username, u.display_name, c.created_at
                FROM contacts c
                JOIN users u ON u.id = c.contact_id
                WHERE c.user_id = ?
                ORDER BY u.display_name COLLATE NOCASE
                """,
                (user_id,),
            ).fetchall()
    return [
        {"id": r[0], "username": r[1], "display_name": r[2], "created_at": r[3]}
        for r in rows
    ]


def is_blocked_either(user_id_a: int, user_id_b: int) -> bool:
    """Return True if either user has blocked the other."""
    with _db_lock:
        with _connect() as conn:
            row = conn.execute(
                """
                SELECT 1 FROM blocks
                WHERE (user_id = ? AND blocked_id = ?) OR (user_id = ? AND blocked_id = ?)
                LIMIT 1
                """,
                (user_id_a, user_id_b, user_id_b, user_id_a),
            ).fetchone()
            return row is not None


def add_block(user_id: int, blocked_id: int) -> None:
    """Block a user (and remove any pending contact requests)."""
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO blocks (user_id, blocked_id, created_at) VALUES (?, ?, ?)",
                (user_id, blocked_id, time.time()),
            )
            conn.execute(
                """
                UPDATE contact_requests SET status = 'declined'
                WHERE status = 'pending' AND ((from_user = ? AND to_user = ?) OR (from_user = ? AND to_user = ?))
                """,
                (user_id, blocked_id, blocked_id, user_id),
            )
            conn.commit()


def remove_block(user_id: int, blocked_id: int) -> None:
    """Unblock a user."""
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                "DELETE FROM blocks WHERE user_id = ? AND blocked_id = ?",
                (user_id, blocked_id),
            )
            conn.commit()


def get_blocked_users(user_id: int) -> list[dict]:
    """Return list of users blocked by user_id."""
    with _db_lock:
        with _connect() as conn:
            rows = conn.execute(
                """
                SELECT u.id, u.username, u.display_name, b.created_at
                FROM blocks b
                JOIN users u ON u.id = b.blocked_id
                WHERE b.user_id = ?
                ORDER BY b.created_at DESC
                """,
                (user_id,),
            ).fetchall()
    return [{"id": r[0], "username": r[1], "display_name": r[2], "created_at": r[3]} for r in rows]


def create_contact_request(from_user: int, to_user: int) -> tuple[str, dict]:
    """Create a pending contact request or auto-accept if reciprocal pending request exists.

    Returns (outcome, request_dict) where outcome is 'created' | 'auto_accepted' | 'already_pending' | 'already_contacts'.
    """
    now = time.time()
    with _db_lock:
        with _connect() as conn:
            c_exists = conn.execute(
                "SELECT 1 FROM contacts WHERE user_id = ? AND contact_id = ?",
                (from_user, to_user),
            ).fetchone()
            if c_exists:
                return "already_contacts", {}

            # Reciprocal pending request -> auto-accept!
            recip = conn.execute(
                "SELECT id FROM contact_requests WHERE from_user = ? AND to_user = ? AND status = 'pending'",
                (to_user, from_user),
            ).fetchone()
            if recip:
                req_id = recip[0]
                conn.execute("UPDATE contact_requests SET status = 'accepted' WHERE id = ?", (req_id,))
                conn.execute(
                    "INSERT OR IGNORE INTO contacts (user_id, contact_id, created_at) VALUES (?, ?, ?)",
                    (from_user, to_user, now),
                )
                conn.execute(
                    "INSERT OR IGNORE INTO contacts (user_id, contact_id, created_at) VALUES (?, ?, ?)",
                    (to_user, from_user, now),
                )
                conn.commit()
                return "auto_accepted", {"id": req_id, "from_user": to_user, "to_user": from_user, "status": "accepted"}

            # Existing outgoing pending request
            dup = conn.execute(
                "SELECT id FROM contact_requests WHERE from_user = ? AND to_user = ? AND status = 'pending'",
                (from_user, to_user),
            ).fetchone()
            if dup:
                return "already_pending", {"id": dup[0], "from_user": from_user, "to_user": to_user, "status": "pending"}

            cur = conn.execute(
                "INSERT INTO contact_requests (from_user, to_user, status, created_at) VALUES (?, ?, 'pending', ?)",
                (from_user, to_user, now),
            )
            conn.commit()
            return "created", {"id": cur.lastrowid, "from_user": from_user, "to_user": to_user, "status": "pending", "created_at": now}


def get_requests_for_user(user_id: int) -> dict:
    """Return pending incoming and outgoing contact requests for user_id."""
    with _db_lock:
        with _connect() as conn:
            inc = conn.execute(
                """
                SELECT r.id, u.username, u.display_name, r.created_at
                FROM contact_requests r
                JOIN users u ON u.id = r.from_user
                WHERE r.to_user = ? AND r.status = 'pending'
                ORDER BY r.created_at DESC
                """,
                (user_id,),
            ).fetchall()
            out = conn.execute(
                """
                SELECT r.id, u.username, u.display_name, r.created_at
                FROM contact_requests r
                JOIN users u ON u.id = r.to_user
                WHERE r.from_user = ? AND r.status = 'pending'
                ORDER BY r.created_at DESC
                """,
                (user_id,),
            ).fetchall()
    return {
        "incoming": [{"id": r[0], "username": r[1], "display_name": r[2], "created_at": r[3]} for r in inc],
        "outgoing": [{"id": r[0], "username": r[1], "display_name": r[2], "created_at": r[3]} for r in out],
    }


def resolve_contact_request(req_id: int, actor_id: int, action: str) -> dict | None:
    """Accept, decline, or cancel a pending contact request. Returns request info or None."""
    with _db_lock:
        with _connect() as conn:
            row = conn.execute(
                "SELECT id, from_user, to_user, status FROM contact_requests WHERE id = ?",
                (req_id,),
            ).fetchone()
            if row is None or row[3] != "pending":
                return None
            _, from_u, to_u, _ = row
            if action in ("accept", "decline") and to_u != actor_id:
                return None
            if action == "cancel" and from_u != actor_id:
                return None

            new_status = {"accept": "accepted", "decline": "declined", "cancel": "cancelled"}[action]
            conn.execute("UPDATE contact_requests SET status = ? WHERE id = ?", (new_status, req_id))
            if action == "accept":
                now = time.time()
                conn.execute(
                    "INSERT OR IGNORE INTO contacts (user_id, contact_id, created_at) VALUES (?, ?, ?)",
                    (from_u, to_u, now),
                )
                conn.execute(
                    "INSERT OR IGNORE INTO contacts (user_id, contact_id, created_at) VALUES (?, ?, ?)",
                    (to_u, from_u, now),
                )
            conn.commit()
    return {"id": req_id, "from_user": from_u, "to_user": to_u, "status": new_status}


# --- Rooms, Members, and Invites ---

def create_room(name: str, owner_id: int, visibility: str = "private", description: str = "") -> dict | None:
    """Create a private or public room and add the creator as 'owner'."""
    now = time.time()
    vis = "public" if visibility == "public" else "private"
    with _db_lock:
        with _connect() as conn:
            try:
                cur = conn.execute(
                    "INSERT INTO rooms (name, owner_id, visibility, description, created_at) VALUES (?, ?, ?, ?, ?)",
                    (name, owner_id, vis, description, now),
                )
                room_id = cur.lastrowid
                conn.execute(
                    "INSERT INTO room_members (room_id, user_id, role, joined_at) VALUES (?, ?, 'owner', ?)",
                    (room_id, owner_id, now),
                )
                conn.commit()
            except sqlite3.IntegrityError:
                return None
    return {"id": room_id, "name": name, "owner_id": owner_id, "visibility": vis, "description": description, "created_at": now}


def get_room_by_id(room_id: int) -> dict | None:
    with _db_lock:
        with _connect() as conn:
            row = conn.execute(
                "SELECT id, name, owner_id, visibility, description, created_at FROM rooms WHERE id = ?",
                (room_id,),
            ).fetchone()
    if row is None:
        return None
    return {"id": row[0], "name": row[1], "owner_id": row[2], "visibility": row[3], "description": row[4], "created_at": row[5]}


def get_room_by_name(name: str) -> dict | None:
    with _db_lock:
        with _connect() as conn:
            row = conn.execute(
                "SELECT id, name, owner_id, visibility, description, created_at FROM rooms WHERE name = ? COLLATE NOCASE",
                (name,),
            ).fetchone()
    if row is None:
        return None
    return {"id": row[0], "name": row[1], "owner_id": row[2], "visibility": row[3], "description": row[4], "created_at": row[5]}


def get_user_rooms(user_id: int) -> list[dict]:
    """Return only rooms where user_id is a member."""
    with _db_lock:
        with _connect() as conn:
            rows = conn.execute(
                """
                SELECT r.id, r.name, r.visibility, r.description, rm.role,
                       (SELECT COUNT(*) FROM room_members WHERE room_id = r.id) AS member_count
                FROM room_members rm
                JOIN rooms r ON r.id = rm.room_id
                WHERE rm.user_id = ?
                ORDER BY r.name COLLATE NOCASE
                """,
                (user_id,),
            ).fetchall()
    return [
        {"id": r[0], "name": r[1], "visibility": r[2], "description": r[3], "my_role": r[4], "member_count": r[5]}
        for r in rows
    ]


def get_public_rooms() -> list[dict]:
    """Return only visibility='public' rooms for Explore."""
    with _db_lock:
        with _connect() as conn:
            rows = conn.execute(
                """
                SELECT r.id, r.name, r.description,
                       (SELECT COUNT(*) FROM room_members WHERE room_id = r.id) AS member_count
                FROM rooms r
                WHERE r.visibility = 'public'
                ORDER BY member_count DESC, r.name COLLATE NOCASE
                """
            ).fetchall()
    return [{"id": r[0], "name": r[1], "description": r[2], "member_count": r[3]} for r in rows]


def get_room_member_role(room_id: int, user_id: int) -> str | None:
    with _db_lock:
        with _connect() as conn:
            row = conn.execute(
                "SELECT role FROM room_members WHERE room_id = ? AND user_id = ?",
                (room_id, user_id),
            ).fetchone()
    return row[0] if row else None


def get_room_members(room_id: int) -> list[dict]:
    with _db_lock:
        with _connect() as conn:
            rows = conn.execute(
                """
                SELECT u.id, u.username, u.display_name, rm.role, rm.joined_at
                FROM room_members rm
                JOIN users u ON u.id = rm.user_id
                WHERE rm.room_id = ?
                ORDER BY CASE rm.role WHEN 'owner' THEN 0 WHEN 'admin' THEN 1 ELSE 2 END, u.username COLLATE NOCASE
                """,
                (room_id,),
            ).fetchall()
    return [
        {"id": r[0], "username": r[1], "display_name": r[2], "role": r[3], "joined_at": r[4]}
        for r in rows
    ]


def add_room_member(room_id: int, user_id: int, role: str = "member") -> bool:
    with _db_lock:
        with _connect() as conn:
            cur = conn.execute(
                "INSERT OR IGNORE INTO room_members (room_id, user_id, role, joined_at) VALUES (?, ?, ?, ?)",
                (room_id, user_id, role, time.time()),
            )
            conn.commit()
            return cur.rowcount > 0


def remove_room_member(room_id: int, user_id: int) -> str:
    """Remove a user from a room; transfer ownership if owner leaves, or delete room if empty."""
    with _db_lock:
        with _connect() as conn:
            conn.execute("DELETE FROM room_members WHERE room_id = ? AND user_id = ?", (room_id, user_id))
            remaining = conn.execute(
                """
                SELECT user_id, role FROM room_members
                WHERE room_id = ?
                ORDER BY CASE role WHEN 'owner' THEN 0 WHEN 'admin' THEN 1 ELSE 2 END, joined_at ASC
                """,
                (room_id,),
            ).fetchall()
            if not remaining:
                conn.execute("DELETE FROM rooms WHERE id = ?", (room_id,))
                conn.execute("DELETE FROM invites WHERE kind = 'room' AND target_id = ?", (room_id,))
                conn.commit()
                return "deleted"

            room_row = conn.execute("SELECT owner_id FROM rooms WHERE id = ?", (room_id,)).fetchone()
            if room_row and room_row[0] == user_id:
                new_owner_id = remaining[0][0]
                conn.execute("UPDATE rooms SET owner_id = ? WHERE id = ?", (new_owner_id, room_id))
                conn.execute("UPDATE room_members SET role = 'owner' WHERE room_id = ? AND user_id = ?", (room_id, new_owner_id))
            conn.commit()
            return "left"


def create_invite(
    token_hash: str,
    kind: str,
    target_id: int,
    created_by: int,
    expires_at: float,
    max_uses: int = 20,
) -> None:
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO invites (token_hash, kind, target_id, created_by, expires_at, max_uses, uses, revoked, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 0, 0, ?)
                """,
                (token_hash, kind, target_id, created_by, expires_at, max_uses, time.time()),
            )
            conn.commit()


def revoke_user_invites(kind: str, target_id: int, created_by: int) -> None:
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                "UPDATE invites SET revoked = 1 WHERE kind = ? AND target_id = ? AND created_by = ?",
                (kind, target_id, created_by),
            )
            conn.commit()


def revoke_invite_by_hash(token_hash: str, actor_id: int) -> bool:
    with _db_lock:
        with _connect() as conn:
            cur = conn.execute(
                "UPDATE invites SET revoked = 1 WHERE token_hash = ? AND created_by = ?",
                (token_hash, actor_id),
            )
            conn.commit()
            return cur.rowcount > 0


def get_invite_by_hash(token_hash: str) -> dict | None:
    with _db_lock:
        with _connect() as conn:
            row = conn.execute(
                """
                SELECT token_hash, kind, target_id, created_by, expires_at, max_uses, uses, revoked, created_at
                FROM invites WHERE token_hash = ? LIMIT 1
                """,
                (token_hash,),
            ).fetchone()
    if row is None:
        return None
    return {
        "token_hash": row[0],
        "kind": row[1],
        "target_id": row[2],
        "created_by": row[3],
        "expires_at": row[4],
        "max_uses": row[5],
        "uses": row[6],
        "revoked": bool(row[7]),
        "created_at": row[8],
    }


def increment_invite_use(token_hash: str) -> None:
    with _db_lock:
        with _connect() as conn:
            conn.execute("UPDATE invites SET uses = uses + 1 WHERE token_hash = ?", (token_hash,))
            conn.commit()
