"""Dual-backend persistence layer supporting SQLite (local default) and PostgreSQL (DATABASE_URL)."""

from contextlib import contextmanager
import os
from pathlib import Path
import re
import sqlite3
import threading
import time
import unicodedata
from typing import Any, Iterator
import urllib.parse

try:
    import psycopg
    from psycopg_pool import ConnectionPool
except ImportError:  # pragma: no cover - optional when only SQLite is used
    psycopg = None  # type: ignore[assignment]
    ConnectionPool = None  # type: ignore[assignment,misc]

DB_PATH = Path(os.getenv("DB_PATH", "netchat.db").strip() or "netchat.db")
_ASCII_USERNAME_RE = re.compile(r"^[a-z0-9_]{3,20}$", re.ASCII)


class UniqueViolation(Exception):
    """App-level exception raised when a unique constraint is violated on either backend."""


def _canonical_key(raw: str) -> str:
    """Normalize a username or ban key via strip + NFKC + casefold."""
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


def _mask_postgres_host(url: str) -> str:
    try:
        parsed = urllib.parse.urlparse(url)
        return parsed.hostname or "unknown"
    except Exception:
        return "unknown"


def _is_unique_integrity_error(exc: Exception) -> bool:
    if isinstance(exc, sqlite3.IntegrityError):
        return True
    if psycopg is not None and isinstance(exc, psycopg.IntegrityError):
        return True
    return False


class _Tx:
    """Thin transaction wrapper normalizing placeholders and errors across SQLite & Postgres."""

    def __init__(self, conn: Any, backend: str) -> None:
        self._conn = conn
        self._backend = backend

    def _sql(self, query: str) -> str:
        if self._backend == "sqlite":
            return query.replace("%s", "?")
        return query

    def execute(self, query: str, params: tuple[Any, ...] = ()) -> Any:
        sql = self._sql(query)
        try:
            return self._conn.execute(sql, params)
        except Exception as exc:
            if _is_unique_integrity_error(exc):
                raise UniqueViolation(str(exc)) from exc
            raise

    def fetchone(self, query: str, params: tuple[Any, ...] = ()) -> tuple[Any, ...] | None:
        cur = self.execute(query, params)
        return cur.fetchone()

    def fetchall(self, query: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
        cur = self.execute(query, params)
        return cur.fetchall()

    def insert_returning_id(self, query: str, params: tuple[Any, ...] = ()) -> int:
        if self._backend == "postgres":
            row = self.fetchone(f"{query.rstrip().rstrip(';')} RETURNING id", params)
            assert row is not None
            return int(row[0])
        cur = self.execute(query, params)
        return int(cur.lastrowid)


class Database:
    """Thread-safe database abstraction for SQLite and PostgreSQL."""

    def __init__(
        self,
        database_url: str | None = None,
        db_path: Path | None = None,
    ) -> None:
        raw_url = (
            database_url
            if database_url is not None
            else os.getenv("DATABASE_URL", "")
        ).strip()
        self._explicit_path = db_path
        self._lock = threading.Lock()
        self._pool: Any = None

        if raw_url.startswith("postgres"):
            if psycopg is None or ConnectionPool is None:
                raise RuntimeError(
                    "PostgreSQL DATABASE_URL is set, but psycopg/psycopg_pool is not installed."
                )
            self.backend = "postgres"
            host = _mask_postgres_host(raw_url)
            print(f"database: postgres at {host}")
            self._pool = ConnectionPool(
                conninfo=raw_url,
                min_size=1,
                max_size=5,
                kwargs={"connect_timeout": 10},
                max_lifetime=300,
                check=ConnectionPool.check_connection,
                open=True,
            )
        else:
            self.backend = "sqlite"
            if os.getenv("RENDER"):
                print(
                    "WARNING: SQLite on Render is ephemeral; set DATABASE_URL to keep data"
                )

    def _sqlite_connect(self) -> sqlite3.Connection:
        path = self._explicit_path if self._explicit_path is not None else DB_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path, check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    @contextmanager
    def transaction(self) -> Iterator[_Tx]:
        if self.backend == "sqlite":
            with self._lock:
                conn = self._sqlite_connect()
                try:
                    tx = _Tx(conn, "sqlite")
                    yield tx
                    conn.commit()
                except Exception:
                    conn.rollback()
                    raise
                finally:
                    conn.close()
            return

        # PostgreSQL via ConnectionPool; retry once if an idle connection closed.
        last_exc: Exception | None = None
        for attempt in range(2):
            try:
                with self._pool.connection() as conn:
                    with conn.transaction():
                        yield _Tx(conn, "postgres")
                return
            except Exception as exc:
                if (
                    attempt == 0
                    and psycopg is not None
                    and isinstance(exc, psycopg.OperationalError)
                ):
                    last_exc = exc
                    continue
                raise
        if last_exc is not None:  # pragma: no cover
            raise last_exc

    def execute(self, query: str, params: tuple[Any, ...] = ()) -> int:
        with self.transaction() as tx:
            cur = tx.execute(query, params)
            return getattr(cur, "rowcount", 0) or 0

    def fetchone(self, query: str, params: tuple[Any, ...] = ()) -> tuple[Any, ...] | None:
        with self.transaction() as tx:
            return tx.fetchone(query, params)

    def fetchall(self, query: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
        with self.transaction() as tx:
            return tx.fetchall(query, params)

    def insert_returning_id(self, query: str, params: tuple[Any, ...] = ()) -> int:
        with self.transaction() as tx:
            return tx.insert_returning_id(query, params)

    def health_check(self) -> bool:
        with self.transaction() as tx:
            row = tx.fetchone("SELECT 1")
            return row is not None and row[0] == 1

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()
            self._pool = None


database = Database()


def reset_db(database_url: str | None = None, db_path: Path | None = None) -> Database:
    """Replace the module-level Database instance (useful for tests & re-open checks)."""
    global database
    database.close()
    database = Database(database_url=database_url, db_path=db_path)
    return database


def backend_name() -> str:
    return database.backend


def health_check() -> bool:
    return database.health_check()


# --- Versioned Migrations ---

def _migration_v1_sqlite(tx: _Tx) -> None:
    statements = [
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
        """,
        """
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            expires_at REAL NOT NULL,
            created_at REAL NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS bans (
            name TEXT PRIMARY KEY,
            banned_at REAL NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room TEXT NOT NULL,
            sender TEXT NOT NULL,
            text TEXT NOT NULL,
            ts REAL NOT NULL
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_messages_room_id ON messages (room, id)",
        """
        CREATE TABLE IF NOT EXISTS contacts (
            user_id INTEGER NOT NULL,
            contact_id INTEGER NOT NULL,
            created_at REAL NOT NULL,
            PRIMARY KEY (user_id, contact_id),
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (contact_id) REFERENCES users (id) ON DELETE CASCADE
        )
        """,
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
        """,
        """
        CREATE TABLE IF NOT EXISTS blocks (
            user_id INTEGER NOT NULL,
            blocked_id INTEGER NOT NULL,
            created_at REAL NOT NULL,
            PRIMARY KEY (user_id, blocked_id),
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (blocked_id) REFERENCES users (id) ON DELETE CASCADE
        )
        """,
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
        """,
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_rooms_name_lower ON rooms (LOWER(name))",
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
        """,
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
        """,
        """
        CREATE TABLE IF NOT EXISTS migration_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            old_username TEXT NOT NULL,
            new_username TEXT NOT NULL,
            user_id INTEGER NOT NULL,
            reason TEXT NOT NULL,
            migrated_at REAL NOT NULL
        )
        """,
    ]
    for stmt in statements:
        tx.execute(stmt)


def _migration_v1_postgres(tx: _Tx) -> None:
    statements = [
        """
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            username TEXT NOT NULL,
            username_key TEXT NOT NULL,
            display_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            find_mode TEXT NOT NULL DEFAULT 'anyone_with_username',
            created_at DOUBLE PRECISION NOT NULL
        )
        """,
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username_key ON users (username_key)",
        """
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            expires_at DOUBLE PRECISION NOT NULL,
            created_at DOUBLE PRECISION NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS bans (
            name TEXT PRIMARY KEY,
            banned_at DOUBLE PRECISION NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS messages (
            id SERIAL PRIMARY KEY,
            room TEXT NOT NULL,
            sender TEXT NOT NULL,
            text TEXT NOT NULL,
            ts DOUBLE PRECISION NOT NULL
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_messages_room_id ON messages (room, id)",
        """
        CREATE TABLE IF NOT EXISTS contacts (
            user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            contact_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            created_at DOUBLE PRECISION NOT NULL,
            PRIMARY KEY (user_id, contact_id)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS contact_requests (
            id SERIAL PRIMARY KEY,
            from_user INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            to_user INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at DOUBLE PRECISION NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS blocks (
            user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            blocked_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            created_at DOUBLE PRECISION NOT NULL,
            PRIMARY KEY (user_id, blocked_id)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS rooms (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            owner_id INTEGER REFERENCES users (id) ON DELETE SET NULL,
            visibility TEXT NOT NULL DEFAULT 'private',
            description TEXT NOT NULL DEFAULT '',
            created_at DOUBLE PRECISION NOT NULL
        )
        """,
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_rooms_name_lower ON rooms (LOWER(name))",
        """
        CREATE TABLE IF NOT EXISTS room_members (
            room_id INTEGER NOT NULL REFERENCES rooms (id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            role TEXT NOT NULL DEFAULT 'member',
            joined_at DOUBLE PRECISION NOT NULL,
            PRIMARY KEY (room_id, user_id)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS invites (
            token_hash TEXT PRIMARY KEY,
            kind TEXT NOT NULL,
            target_id INTEGER NOT NULL,
            created_by INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            expires_at DOUBLE PRECISION NOT NULL,
            max_uses INTEGER NOT NULL DEFAULT 20,
            uses INTEGER NOT NULL DEFAULT 0,
            revoked INTEGER NOT NULL DEFAULT 0,
            created_at DOUBLE PRECISION NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS migration_log (
            id SERIAL PRIMARY KEY,
            old_username TEXT NOT NULL,
            new_username TEXT NOT NULL,
            user_id INTEGER NOT NULL,
            reason TEXT NOT NULL,
            migrated_at DOUBLE PRECISION NOT NULL
        )
        """,
    ]
    for stmt in statements:
        tx.execute(stmt)


def _migrate_sqlite_legacy_columns_and_duplicates(tx: _Tx) -> None:
    """Backfill find_mode, username_key, resolve duplicates, and migrate legacy rooms on SQLite."""
    cols = {r[1] for r in tx.fetchall("PRAGMA table_info(users)")}
    if "find_mode" not in cols:
        tx.execute(
            "ALTER TABLE users ADD COLUMN find_mode TEXT NOT NULL DEFAULT 'anyone_with_username'"
        )
    if "username_key" not in cols:
        tx.execute(
            "ALTER TABLE users ADD COLUMN username_key TEXT NOT NULL DEFAULT ''"
        )

    rows = tx.fetchall("SELECT id, username, username_key FROM users ORDER BY id ASC")
    seen: set[str] = set()
    now = time.time()
    renamed_report: list[str] = []

    for uid, uname, ukey in rows:
        base = _migration_base_key(uname)
        if base not in seen:
            seen.add(base)
            if ukey != base:
                tx.execute(
                    "UPDATE users SET username_key = %s WHERE id = %s",
                    (base, uid),
                )
            continue

        n = 2
        while True:
            suffix = f"_{n}"
            candidate = f"{base[:20 - len(suffix)]}{suffix}"
            if candidate not in seen:
                break
            n += 1
        seen.add(candidate)
        tx.execute(
            "UPDATE users SET username = %s, username_key = %s WHERE id = %s",
            (candidate, candidate, uid),
        )
        tx.execute(
            "INSERT INTO migration_log (old_username, new_username, user_id, reason, migrated_at) VALUES (%s, %s, %s, %s, %s)",
            (uname, candidate, uid, "duplicate_username_key", now),
        )
        renamed_report.append(f"id={uid}: '{uname}' -> '{candidate}'")

    if renamed_report:
        print("[MIGRATION] Resolved duplicate usernames:", "; ".join(renamed_report))

    tx.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username_key ON users(username_key)"
    )

    # Migrate legacy message rooms into private rooms for actual senders only.
    room_rows = tx.fetchall(
        "SELECT DISTINCT room FROM messages WHERE room NOT LIKE 'dm:%' AND TRIM(room) != ''"
    )
    for (room_name,) in room_rows:
        existing = tx.fetchone(
            "SELECT id FROM rooms WHERE LOWER(name) = LOWER(%s)", (room_name,)
        )
        if existing is None:
            room_id = tx.insert_returning_id(
                "INSERT INTO rooms (name, owner_id, visibility, description, created_at) VALUES (%s, NULL, 'private', '', %s)",
                (room_name, now),
            )
        else:
            room_id = existing[0]

        senders = tx.fetchall(
            "SELECT DISTINCT sender FROM messages WHERE room = %s", (room_name,)
        )
        for (sender_name,) in senders:
            u = tx.fetchone(
                "SELECT id FROM users WHERE username_key = %s OR LOWER(username) = LOWER(%s) LIMIT 1",
                (_canonical_key(sender_name), sender_name),
            )
            if u:
                tx.execute(
                    "INSERT INTO room_members (room_id, user_id, role, joined_at) VALUES (%s, %s, 'member', %s) ON CONFLICT DO NOTHING",
                    (room_id, u[0], now),
                )


def _migration_v2_postgres(tx: _Tx) -> None:
    # Fresh PostgreSQL schemas already have all columns and unique indexes from v1.
    return


MIGRATIONS = [
    (1, "core tables and indexes", _migration_v1_sqlite, _migration_v1_postgres),
    (
        2,
        "legacy column backfill and duplicate resolution",
        _migrate_sqlite_legacy_columns_and_duplicates,
        _migration_v2_postgres,
    ),
]


def init_db() -> None:
    """Run versioned idempotent migrations inside a transaction."""
    with database.transaction() as tx:
        if database.backend == "postgres":
            tx.execute("SELECT pg_advisory_xact_lock(948271)")
        tx.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at DOUBLE PRECISION NOT NULL
            )
            """
        )
        applied = {r[0] for r in tx.fetchall("SELECT version FROM schema_migrations")}
        for version, _desc, sqlite_fn, pg_fn in MIGRATIONS:
            if version in applied:
                continue
            if database.backend == "postgres":
                pg_fn(tx)
            else:
                sqlite_fn(tx)
            tx.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (%s, %s)",
                (version, time.time()),
            )


# --- Messages & Bans ---

def save_message(room: str, sender: str, text: str, ts: float | None = None) -> None:
    """Persist a chat message for a room."""
    timestamp = ts if ts is not None else time.time()
    database.execute(
        "INSERT INTO messages (room, sender, text, ts) VALUES (%s, %s, %s, %s)",
        (room, sender, text, timestamp),
    )


def get_recent_messages(room: str, limit: int = 50) -> list[dict]:
    """Return the last `limit` messages for a room, ordered oldest to newest."""
    rows = database.fetchall(
        """
        SELECT room, sender, text, ts
        FROM messages
        WHERE room = %s
        ORDER BY id DESC
        LIMIT %s
        """,
        (room, limit),
    )
    rows.reverse()
    return [
        {"room": r[0], "sender": r[1], "text": r[2], "ts": r[3]}
        for r in rows
    ]


def add_ban(name: str) -> None:
    """Persist a banned nickname (canonicalized) in SQLite or PostgreSQL."""
    normalized = _canonical_key(name)
    if not normalized:
        return
    database.execute(
        """
        INSERT INTO bans (name, banned_at) VALUES (%s, %s)
        ON CONFLICT (name) DO UPDATE SET banned_at = EXCLUDED.banned_at
        """,
        (normalized, time.time()),
    )


def is_banned(name: str) -> bool:
    """Return True if the given canonicalized nickname is in the bans table."""
    normalized = _canonical_key(name)
    if not normalized:
        return False
    row = database.fetchone(
        "SELECT 1 FROM bans WHERE name = %s LIMIT 1", (normalized,)
    )
    return row is not None


def list_bans() -> list[dict]:
    """Return all banned nicknames and timestamps, newest first."""
    rows = database.fetchall("SELECT name, banned_at FROM bans ORDER BY banned_at DESC")
    return [{"name": r[0], "banned_at": r[1]} for r in rows]


# --- Users & Sessions ---

def create_user(
    username: str,
    display_name: str,
    password_hash: str,
    role: str = "user",
    username_key: str | None = None,
) -> dict | None:
    """Insert a new user in a single transaction; return None on UniqueViolation."""
    now = time.time()
    ukey = _canonical_key(username_key or username)
    if not _ASCII_USERNAME_RE.match(ukey):
        return None
    try:
        user_id = database.insert_returning_id(
            """
            INSERT INTO users (username, username_key, display_name, password_hash, role, created_at)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (username, ukey, display_name, password_hash, role, now),
        )
    except UniqueViolation:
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
    row = database.fetchone(
        """
        SELECT id, username, display_name, password_hash, role, find_mode, created_at
        FROM users
        WHERE username_key = %s
        LIMIT 1
        """,
        (ukey,),
    )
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
    row = database.fetchone(
        "SELECT id, username, display_name, role, find_mode FROM users WHERE id = %s LIMIT 1",
        (user_id,),
    )
    if row is None:
        return None
    return {
        "id": row[0],
        "username": row[1],
        "display_name": row[2],
        "role": row[3],
        "find_mode": row[4],
    }


def update_user_settings(
    user_id: int, display_name: str | None = None, find_mode: str | None = None
) -> dict | None:
    """Update a user's display_name and/or find_mode."""
    with database.transaction() as tx:
        if display_name is not None:
            tx.execute(
                "UPDATE users SET display_name = %s WHERE id = %s",
                (display_name, user_id),
            )
        if find_mode is not None:
            tx.execute(
                "UPDATE users SET find_mode = %s WHERE id = %s",
                (find_mode, user_id),
            )
    return get_user_by_id(user_id)


def set_user_role(username: str, role: str) -> bool:
    """Update a user's role ('user' or 'admin'); return True if a row was updated."""
    ukey = _canonical_key(username)
    if not _ASCII_USERNAME_RE.match(ukey):
        return False
    count = database.execute(
        "UPDATE users SET role = %s WHERE username_key = %s",
        (role, ukey),
    )
    return count > 0


def create_session(token_hash: str, user_id: int, expires_at: float) -> None:
    """Store a hashed session token."""
    database.execute(
        """
        INSERT INTO sessions (token_hash, user_id, expires_at, created_at)
        VALUES (%s, %s, %s, %s)
        """,
        (token_hash, user_id, expires_at, time.time()),
    )


def get_session_user(token_hash: str) -> dict | None:
    """Look up a non-expired session by token_hash and return the associated user."""
    now = time.time()
    with database.transaction() as tx:
        row = tx.fetchone(
            """
            SELECT u.id, u.username, u.display_name, u.role, u.find_mode, s.expires_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = %s
            LIMIT 1
            """,
            (token_hash,),
        )
        if row is None:
            return None
        if row[5] <= now:
            tx.execute("DELETE FROM sessions WHERE token_hash = %s", (token_hash,))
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
    database.execute("DELETE FROM sessions WHERE token_hash = %s", (token_hash,))


# --- Contacts, Requests, and Blocks ---

def dm_room_key(user_a: str, user_b: str) -> str:
    """Canonical sorted room key for a two-person private conversation."""
    a, b = sorted([_canonical_key(user_a), _canonical_key(user_b)])
    return f"dm:{a}:{b}"


def are_contacts(user_id_a: int, user_id_b: int) -> bool:
    """Return True if two users are accepted contacts."""
    row = database.fetchone(
        "SELECT 1 FROM contacts WHERE user_id = %s AND contact_id = %s LIMIT 1",
        (user_id_a, user_id_b),
    )
    return row is not None


def add_contact_pair(user_id_a: int, user_id_b: int) -> None:
    """Store bidirectional contact rows for two users."""
    now = time.time()
    with database.transaction() as tx:
        tx.execute(
            "INSERT INTO contacts (user_id, contact_id, created_at) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
            (user_id_a, user_id_b, now),
        )
        tx.execute(
            "INSERT INTO contacts (user_id, contact_id, created_at) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
            (user_id_b, user_id_a, now),
        )


def remove_contact_pair(user_id_a: int, user_id_b: int) -> None:
    """Remove bidirectional contact rows."""
    database.execute(
        "DELETE FROM contacts WHERE (user_id = %s AND contact_id = %s) OR (user_id = %s AND contact_id = %s)",
        (user_id_a, user_id_b, user_id_b, user_id_a),
    )


def get_contacts(user_id: int) -> list[dict]:
    """Return accepted contacts for user_id (username, display_name, created_at)."""
    rows = database.fetchall(
        """
        SELECT u.id, u.username, u.display_name, c.created_at
        FROM contacts c
        JOIN users u ON u.id = c.contact_id
        WHERE c.user_id = %s
        ORDER BY LOWER(u.display_name)
        """,
        (user_id,),
    )
    return [
        {"id": r[0], "username": r[1], "display_name": r[2], "created_at": r[3]}
        for r in rows
    ]


def is_blocked_either(user_id_a: int, user_id_b: int) -> bool:
    """Return True if either user has blocked the other."""
    row = database.fetchone(
        """
        SELECT 1 FROM blocks
        WHERE (user_id = %s AND blocked_id = %s) OR (user_id = %s AND blocked_id = %s)
        LIMIT 1
        """,
        (user_id_a, user_id_b, user_id_b, user_id_a),
    )
    return row is not None


def add_block(user_id: int, blocked_id: int) -> None:
    """Block a user (and remove any pending contact requests)."""
    with database.transaction() as tx:
        tx.execute(
            "INSERT INTO blocks (user_id, blocked_id, created_at) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
            (user_id, blocked_id, time.time()),
        )
        tx.execute(
            """
            UPDATE contact_requests SET status = 'declined'
            WHERE status = 'pending' AND ((from_user = %s AND to_user = %s) OR (from_user = %s AND to_user = %s))
            """,
            (user_id, blocked_id, blocked_id, user_id),
        )


def remove_block(user_id: int, blocked_id: int) -> None:
    """Unblock a user."""
    database.execute(
        "DELETE FROM blocks WHERE user_id = %s AND blocked_id = %s",
        (user_id, blocked_id),
    )


def get_blocked_users(user_id: int) -> list[dict]:
    """Return list of users blocked by user_id."""
    rows = database.fetchall(
        """
        SELECT u.id, u.username, u.display_name, b.created_at
        FROM blocks b
        JOIN users u ON u.id = b.blocked_id
        WHERE b.user_id = %s
        ORDER BY b.created_at DESC
        """,
        (user_id,),
    )
    return [{"id": r[0], "username": r[1], "display_name": r[2], "created_at": r[3]} for r in rows]


def create_contact_request(from_user: int, to_user: int) -> tuple[str, dict]:
    """Create a pending contact request or auto-accept if reciprocal pending request exists."""
    now = time.time()
    with database.transaction() as tx:
        c_exists = tx.fetchone(
            "SELECT 1 FROM contacts WHERE user_id = %s AND contact_id = %s",
            (from_user, to_user),
        )
        if c_exists:
            return "already_contacts", {}

        recip = tx.fetchone(
            "SELECT id FROM contact_requests WHERE from_user = %s AND to_user = %s AND status = 'pending'",
            (to_user, from_user),
        )
        if recip:
            req_id = recip[0]
            tx.execute("UPDATE contact_requests SET status = 'accepted' WHERE id = %s", (req_id,))
            tx.execute(
                "INSERT INTO contacts (user_id, contact_id, created_at) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                (from_user, to_user, now),
            )
            tx.execute(
                "INSERT INTO contacts (user_id, contact_id, created_at) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                (to_user, from_user, now),
            )
            return "auto_accepted", {"id": req_id, "from_user": to_user, "to_user": from_user, "status": "accepted"}

        dup = tx.fetchone(
            "SELECT id FROM contact_requests WHERE from_user = %s AND to_user = %s AND status = 'pending'",
            (from_user, to_user),
        )
        if dup:
            return "already_pending", {"id": dup[0], "from_user": from_user, "to_user": to_user, "status": "pending"}

        req_id = tx.insert_returning_id(
            "INSERT INTO contact_requests (from_user, to_user, status, created_at) VALUES (%s, %s, 'pending', %s)",
            (from_user, to_user, now),
        )
        return "created", {"id": req_id, "from_user": from_user, "to_user": to_user, "status": "pending", "created_at": now}


def get_requests_for_user(user_id: int) -> dict:
    """Return pending incoming and outgoing contact requests for user_id."""
    with database.transaction() as tx:
        inc = tx.fetchall(
            """
            SELECT r.id, u.username, u.display_name, r.created_at
            FROM contact_requests r
            JOIN users u ON u.id = r.from_user
            WHERE r.to_user = %s AND r.status = 'pending'
            ORDER BY r.created_at DESC
            """,
            (user_id,),
        )
        out = tx.fetchall(
            """
            SELECT r.id, u.username, u.display_name, r.created_at
            FROM contact_requests r
            JOIN users u ON u.id = r.to_user
            WHERE r.from_user = %s AND r.status = 'pending'
            ORDER BY r.created_at DESC
            """,
            (user_id,),
        )
    return {
        "incoming": [{"id": r[0], "username": r[1], "display_name": r[2], "created_at": r[3]} for r in inc],
        "outgoing": [{"id": r[0], "username": r[1], "display_name": r[2], "created_at": r[3]} for r in out],
    }


def resolve_contact_request(req_id: int, actor_id: int, action: str) -> dict | None:
    """Accept, decline, or cancel a pending contact request. Returns request info or None."""
    with database.transaction() as tx:
        row = tx.fetchone(
            "SELECT id, from_user, to_user, status FROM contact_requests WHERE id = %s",
            (req_id,),
        )
        if row is None or row[3] != "pending":
            return None
        _, from_u, to_u, _ = row
        if action in ("accept", "decline") and to_u != actor_id:
            return None
        if action == "cancel" and from_u != actor_id:
            return None

        new_status = {"accept": "accepted", "decline": "declined", "cancel": "cancelled"}[action]
        tx.execute("UPDATE contact_requests SET status = %s WHERE id = %s", (new_status, req_id))
        if action == "accept":
            now = time.time()
            tx.execute(
                "INSERT INTO contacts (user_id, contact_id, created_at) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                (from_u, to_u, now),
            )
            tx.execute(
                "INSERT INTO contacts (user_id, contact_id, created_at) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                (to_u, from_u, now),
            )
    return {"id": req_id, "from_user": from_u, "to_user": to_u, "status": new_status}


# --- Rooms, Members, and Invites ---

def create_room(name: str, owner_id: int, visibility: str = "private", description: str = "") -> dict | None:
    """Create a private or public room and add the creator as 'owner'."""
    now = time.time()
    vis = "public" if visibility == "public" else "private"
    try:
        with database.transaction() as tx:
            room_id = tx.insert_returning_id(
                "INSERT INTO rooms (name, owner_id, visibility, description, created_at) VALUES (%s, %s, %s, %s, %s)",
                (name, owner_id, vis, description, now),
            )
            tx.execute(
                "INSERT INTO room_members (room_id, user_id, role, joined_at) VALUES (%s, %s, 'owner', %s)",
                (room_id, owner_id, now),
            )
    except UniqueViolation:
        return None
    return {"id": room_id, "name": name, "owner_id": owner_id, "visibility": vis, "description": description, "created_at": now}


def get_room_by_id(room_id: int) -> dict | None:
    row = database.fetchone(
        "SELECT id, name, owner_id, visibility, description, created_at FROM rooms WHERE id = %s",
        (room_id,),
    )
    if row is None:
        return None
    return {"id": row[0], "name": row[1], "owner_id": row[2], "visibility": row[3], "description": row[4], "created_at": row[5]}


def get_room_by_name(name: str) -> dict | None:
    row = database.fetchone(
        "SELECT id, name, owner_id, visibility, description, created_at FROM rooms WHERE LOWER(name) = LOWER(%s)",
        (name,),
    )
    if row is None:
        return None
    return {"id": row[0], "name": row[1], "owner_id": row[2], "visibility": row[3], "description": row[4], "created_at": row[5]}


def get_user_rooms(user_id: int) -> list[dict]:
    """Return only rooms where user_id is a member."""
    rows = database.fetchall(
        """
        SELECT r.id, r.name, r.visibility, r.description, rm.role,
               (SELECT COUNT(*) FROM room_members WHERE room_id = r.id) AS member_count
        FROM room_members rm
        JOIN rooms r ON r.id = rm.room_id
        WHERE rm.user_id = %s
        ORDER BY LOWER(r.name)
        """,
        (user_id,),
    )
    return [
        {"id": r[0], "name": r[1], "visibility": r[2], "description": r[3], "my_role": r[4], "member_count": r[5]}
        for r in rows
    ]


def get_public_rooms() -> list[dict]:
    """Return only visibility='public' rooms for Explore."""
    rows = database.fetchall(
        """
        SELECT r.id, r.name, r.description,
               (SELECT COUNT(*) FROM room_members WHERE room_id = r.id) AS member_count
        FROM rooms r
        WHERE r.visibility = 'public'
        ORDER BY member_count DESC, LOWER(r.name)
        """
    )
    return [{"id": r[0], "name": r[1], "description": r[2], "member_count": r[3]} for r in rows]


def get_room_member_role(room_id: int, user_id: int) -> str | None:
    row = database.fetchone(
        "SELECT role FROM room_members WHERE room_id = %s AND user_id = %s",
        (room_id, user_id),
    )
    return row[0] if row else None


def get_room_members(room_id: int) -> list[dict]:
    rows = database.fetchall(
        """
        SELECT u.id, u.username, u.display_name, rm.role, rm.joined_at
        FROM room_members rm
        JOIN users u ON u.id = rm.user_id
        WHERE rm.room_id = %s
        ORDER BY CASE rm.role WHEN 'owner' THEN 0 WHEN 'admin' THEN 1 ELSE 2 END, LOWER(u.username)
        """,
        (room_id,),
    )
    return [
        {"id": r[0], "username": r[1], "display_name": r[2], "role": r[3], "joined_at": r[4]}
        for r in rows
    ]


def add_room_member(room_id: int, user_id: int, role: str = "member") -> bool:
    count = database.execute(
        "INSERT INTO room_members (room_id, user_id, role, joined_at) VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING",
        (room_id, user_id, role, time.time()),
    )
    return count > 0


def remove_room_member(room_id: int, user_id: int) -> str:
    """Remove a user from a room; transfer ownership if owner leaves, or delete room if empty."""
    with database.transaction() as tx:
        tx.execute("DELETE FROM room_members WHERE room_id = %s AND user_id = %s", (room_id, user_id))
        remaining = tx.fetchall(
            """
            SELECT user_id, role FROM room_members
            WHERE room_id = %s
            ORDER BY CASE role WHEN 'owner' THEN 0 WHEN 'admin' THEN 1 ELSE 2 END, joined_at ASC
            """,
            (room_id,),
        )
        if not remaining:
            tx.execute("DELETE FROM rooms WHERE id = %s", (room_id,))
            tx.execute("DELETE FROM invites WHERE kind = 'room' AND target_id = %s", (room_id,))
            return "deleted"

        room_row = tx.fetchone("SELECT owner_id FROM rooms WHERE id = %s", (room_id,))
        if room_row and room_row[0] == user_id:
            new_owner_id = remaining[0][0]
            tx.execute("UPDATE rooms SET owner_id = %s WHERE id = %s", (new_owner_id, room_id))
            tx.execute("UPDATE room_members SET role = 'owner' WHERE room_id = %s AND user_id = %s", (room_id, new_owner_id))
        return "left"


def create_invite(
    token_hash: str,
    kind: str,
    target_id: int,
    created_by: int,
    expires_at: float,
    max_uses: int = 20,
) -> None:
    database.execute(
        """
        INSERT INTO invites (token_hash, kind, target_id, created_by, expires_at, max_uses, uses, revoked, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, 0, 0, %s)
        """,
        (token_hash, kind, target_id, created_by, expires_at, max_uses, time.time()),
    )


def revoke_user_invites(kind: str, target_id: int, created_by: int) -> None:
    database.execute(
        "UPDATE invites SET revoked = 1 WHERE kind = %s AND target_id = %s AND created_by = %s",
        (kind, target_id, created_by),
    )


def revoke_invite_by_hash(token_hash: str, actor_id: int) -> bool:
    count = database.execute(
        "UPDATE invites SET revoked = 1 WHERE token_hash = %s AND created_by = %s",
        (token_hash, actor_id),
    )
    return count > 0


def get_invite_by_hash(token_hash: str) -> dict | None:
    row = database.fetchone(
        """
        SELECT token_hash, kind, target_id, created_by, expires_at, max_uses, uses, revoked, created_at
        FROM invites WHERE token_hash = %s LIMIT 1
        """,
        (token_hash,),
    )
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
    database.execute("UPDATE invites SET uses = uses + 1 WHERE token_hash = %s", (token_hash,))
