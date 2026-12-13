"""Dual-backend persistence layer supporting SQLite (local default) and PostgreSQL (DATABASE_URL)."""

import json as _json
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


def _migration_v3_sqlite(tx: _Tx) -> None:
    u_cols = {r[1] for r in tx.fetchall("PRAGMA table_info(users)")}
    if "send_read_receipts" not in u_cols:
        tx.execute("ALTER TABLE users ADD COLUMN send_read_receipts INTEGER NOT NULL DEFAULT 1")
    if "send_typing" not in u_cols:
        tx.execute("ALTER TABLE users ADD COLUMN send_typing INTEGER NOT NULL DEFAULT 1")
    if "theme_pref" not in u_cols:
        tx.execute("ALTER TABLE users ADD COLUMN theme_pref TEXT NOT NULL DEFAULT 'system'")

    m_cols = {r[1] for r in tx.fetchall("PRAGMA table_info(messages)")}
    if "reply_to_id" not in m_cols:
        tx.execute("ALTER TABLE messages ADD COLUMN reply_to_id INTEGER REFERENCES messages(id) ON DELETE SET NULL")
    if "edited_at" not in m_cols:
        tx.execute("ALTER TABLE messages ADD COLUMN edited_at REAL")
    if "client_msg_id" not in m_cols:
        tx.execute("ALTER TABLE messages ADD COLUMN client_msg_id TEXT")

    tx.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_messages_client_msg ON messages (sender, client_msg_id) WHERE client_msg_id IS NOT NULL"
    )
    tx.execute(
        """
        CREATE TABLE IF NOT EXISTS message_receipts (
            message_id INTEGER NOT NULL REFERENCES messages (id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            delivered_at REAL,
            read_at REAL,
            PRIMARY KEY (message_id, user_id)
        )
        """
    )


def _migration_v3_postgres(tx: _Tx) -> None:
    statements = [
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS send_read_receipts BOOLEAN NOT NULL DEFAULT TRUE",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS send_typing BOOLEAN NOT NULL DEFAULT TRUE",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS theme_pref TEXT NOT NULL DEFAULT 'system'",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS reply_to_id INTEGER REFERENCES messages (id) ON DELETE SET NULL",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS edited_at DOUBLE PRECISION",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS client_msg_id TEXT",
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_messages_client_msg ON messages (sender, client_msg_id) WHERE client_msg_id IS NOT NULL",
        """
        CREATE TABLE IF NOT EXISTS message_receipts (
            message_id INTEGER NOT NULL REFERENCES messages (id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            delivered_at DOUBLE PRECISION,
            read_at DOUBLE PRECISION,
            PRIMARY KEY (message_id, user_id)
        )
        """,
    ]
    for stmt in statements:
        tx.execute(stmt)


def _migration_v4_sqlite(tx: _Tx) -> None:
    u_cols = {r[1] for r in tx.fetchall("PRAGMA table_info(users)")}
    if "status" not in u_cols:
        tx.execute("ALTER TABLE users ADD COLUMN status TEXT NOT NULL DEFAULT 'active'")
    if "suspended_until" not in u_cols:
        tx.execute("ALTER TABLE users ADD COLUMN suspended_until REAL")
    if "last_login_at" not in u_cols:
        tx.execute("ALTER TABLE users ADD COLUMN last_login_at REAL")
    if "last_login_ip" not in u_cols:
        tx.execute("ALTER TABLE users ADD COLUMN last_login_ip TEXT")
    if "failed_logins" not in u_cols:
        tx.execute("ALTER TABLE users ADD COLUMN failed_logins INTEGER NOT NULL DEFAULT 0")
    if "created_ip_hash" not in u_cols:
        tx.execute("ALTER TABLE users ADD COLUMN created_ip_hash TEXT")

    statements = [
        """
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reporter_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            target_user_id INTEGER REFERENCES users (id) ON DELETE SET NULL,
            target_room_id INTEGER REFERENCES rooms (id) ON DELETE SET NULL,
            kind TEXT NOT NULL,
            reason TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            snapshot_text TEXT,
            snapshot_sender TEXT,
            snapshot_at REAL,
            status TEXT NOT NULL DEFAULT 'open',
            handled_by INTEGER REFERENCES users (id) ON DELETE SET NULL,
            handled_at REAL,
            resolution TEXT,
            created_at REAL NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS admin_audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor_id INTEGER,
            actor_name TEXT NOT NULL,
            action TEXT NOT NULL,
            target_type TEXT NOT NULL,
            target_id TEXT NOT NULL DEFAULT '',
            target_name TEXT NOT NULL DEFAULT '',
            details TEXT NOT NULL DEFAULT '{}',
            ip_hash TEXT NOT NULL DEFAULT '',
            prev_hash TEXT NOT NULL,
            row_hash TEXT NOT NULL,
            created_at REAL NOT NULL
        )
        """,
        """
        CREATE TRIGGER IF NOT EXISTS trg_admin_audit_no_update
        BEFORE UPDATE ON admin_audit
        BEGIN
            SELECT RAISE(ABORT, 'admin_audit is append-only');
        END
        """,
        """
        CREATE TRIGGER IF NOT EXISTS trg_admin_audit_no_delete
        BEFORE DELETE ON admin_audit
        BEGIN
            SELECT RAISE(ABORT, 'admin_audit is append-only');
        END
        """,
        """
        CREATE TABLE IF NOT EXISTS system_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_by INTEGER,
            updated_at REAL NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS announcements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            author_id INTEGER REFERENCES users (id) ON DELETE SET NULL,
            text TEXT NOT NULL,
            level TEXT NOT NULL DEFAULT 'info',
            starts_at REAL NOT NULL,
            ends_at REAL,
            created_at REAL NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS ip_blocks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip_or_cidr TEXT NOT NULL,
            reason TEXT NOT NULL,
            created_by INTEGER REFERENCES users (id) ON DELETE SET NULL,
            expires_at REAL,
            created_at REAL NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS login_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username_key TEXT NOT NULL,
            ip_hash TEXT NOT NULL,
            success INTEGER NOT NULL,
            created_at REAL NOT NULL
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_login_attempts_user_ts ON login_attempts (username_key, created_at)",
        """
        CREATE TABLE IF NOT EXISTS password_resets (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            expires_at REAL NOT NULL,
            used_at REAL,
            created_by INTEGER REFERENCES users (id) ON DELETE SET NULL
        )
        """,
    ]
    for stmt in statements:
        tx.execute(stmt)
    _seed_default_system_settings(tx)


def _migration_v4_postgres(tx: _Tx) -> None:
    statements = [
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'active'",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS suspended_until DOUBLE PRECISION",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS last_login_at DOUBLE PRECISION",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS last_login_ip TEXT",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS failed_logins INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS created_ip_hash TEXT",
        """
        CREATE TABLE IF NOT EXISTS reports (
            id SERIAL PRIMARY KEY,
            reporter_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            target_user_id INTEGER REFERENCES users (id) ON DELETE SET NULL,
            target_room_id INTEGER REFERENCES rooms (id) ON DELETE SET NULL,
            kind TEXT NOT NULL,
            reason TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            snapshot_text TEXT,
            snapshot_sender TEXT,
            snapshot_at DOUBLE PRECISION,
            status TEXT NOT NULL DEFAULT 'open',
            handled_by INTEGER REFERENCES users (id) ON DELETE SET NULL,
            handled_at DOUBLE PRECISION,
            resolution TEXT,
            created_at DOUBLE PRECISION NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS admin_audit (
            id SERIAL PRIMARY KEY,
            actor_id INTEGER,
            actor_name TEXT NOT NULL,
            action TEXT NOT NULL,
            target_type TEXT NOT NULL,
            target_id TEXT NOT NULL DEFAULT '',
            target_name TEXT NOT NULL DEFAULT '',
            details TEXT NOT NULL DEFAULT '{}',
            ip_hash TEXT NOT NULL DEFAULT '',
            prev_hash TEXT NOT NULL,
            row_hash TEXT NOT NULL,
            created_at DOUBLE PRECISION NOT NULL
        )
        """,
        """
        CREATE OR REPLACE FUNCTION forbid_admin_audit_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'admin_audit is append-only';
        END;
        $$ LANGUAGE plpgsql
        """,
        "DROP TRIGGER IF EXISTS trg_admin_audit_no_update ON admin_audit",
        """
        CREATE TRIGGER trg_admin_audit_no_update
        BEFORE UPDATE OR DELETE ON admin_audit
        FOR EACH ROW EXECUTE FUNCTION forbid_admin_audit_mutation()
        """,
        """
        CREATE TABLE IF NOT EXISTS system_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_by INTEGER,
            updated_at DOUBLE PRECISION NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS announcements (
            id SERIAL PRIMARY KEY,
            author_id INTEGER REFERENCES users (id) ON DELETE SET NULL,
            text TEXT NOT NULL,
            level TEXT NOT NULL DEFAULT 'info',
            starts_at DOUBLE PRECISION NOT NULL,
            ends_at DOUBLE PRECISION,
            created_at DOUBLE PRECISION NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS ip_blocks (
            id SERIAL PRIMARY KEY,
            ip_or_cidr TEXT NOT NULL,
            reason TEXT NOT NULL,
            created_by INTEGER REFERENCES users (id) ON DELETE SET NULL,
            expires_at DOUBLE PRECISION,
            created_at DOUBLE PRECISION NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS login_attempts (
            id SERIAL PRIMARY KEY,
            username_key TEXT NOT NULL,
            ip_hash TEXT NOT NULL,
            success INTEGER NOT NULL,
            created_at DOUBLE PRECISION NOT NULL
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_login_attempts_user_ts ON login_attempts (username_key, created_at)",
        """
        CREATE TABLE IF NOT EXISTS password_resets (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            expires_at DOUBLE PRECISION NOT NULL,
            used_at DOUBLE PRECISION,
            created_by INTEGER REFERENCES users (id) ON DELETE SET NULL
        )
        """,
    ]
    for stmt in statements:
        tx.execute(stmt)
    _seed_default_system_settings(tx)


def _seed_default_system_settings(tx: _Tx) -> None:
    now = time.time()
    defaults = {
        "registration_open": True,
        "max_file_mb": 5,
        "rate_limit_per_sec": 5,
        "invite_default_hours": 24,
        "invite_max_uses": 20,
        "maintenance_mode": False,
        "maintenance_message": "",
    }
    for k, v in defaults.items():
        tx.execute(
            "INSERT INTO system_settings (key, value, updated_by, updated_at) VALUES (%s, %s, NULL, %s) ON CONFLICT DO NOTHING",
            (k, _json.dumps(v), now),
        )


MIGRATIONS = [
    (1, "core tables and indexes", _migration_v1_sqlite, _migration_v1_postgres),
    (
        2,
        "legacy column backfill and duplicate resolution",
        _migrate_sqlite_legacy_columns_and_duplicates,
        _migration_v2_postgres,
    ),
    (3, "replies, receipts, and ux settings", _migration_v3_sqlite, _migration_v3_postgres),
    (4, "admin panel, audit log, reports, security, and settings", _migration_v4_sqlite, _migration_v4_postgres),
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


# --- Messages, Replies, Receipts & Bans ---

def get_message_by_id(msg_id: int) -> dict | None:
    """Fetch a single message row by id."""
    row = database.fetchone(
        """
        SELECT m.id, m.room, m.sender, m.text, m.ts, m.reply_to_id, m.edited_at, m.client_msg_id,
               COALESCE(u.display_name, m.sender)
        FROM messages m
        LEFT JOIN users u ON u.username_key = LOWER(m.sender)
        WHERE m.id = %s
        LIMIT 1
        """,
        (msg_id,),
    )
    if row is None:
        return None
    return {
        "id": row[0],
        "room": row[1],
        "sender": row[2],
        "text": row[3],
        "ts": row[4],
        "reply_to_id": row[5],
        "edited_at": row[6],
        "client_msg_id": row[7],
        "display_name": row[8],
    }


def build_reply_quote(reply_to_id: int | None, expected_room: str) -> dict | None:
    """Resolve a reply target inside expected_room to {id, sender, display_name, snippet}."""
    if not reply_to_id:
        return None
    target = get_message_by_id(int(reply_to_id))
    if target is None or target["room"].lower() != expected_room.lower():
        return None
    return {
        "id": target["id"],
        "sender": target["sender"],
        "display_name": target["display_name"],
        "snippet": target["text"][:80],
    }


def save_message(
    room: str,
    sender: str,
    text: str,
    ts: float | None = None,
    reply_to_id: int | None = None,
    client_msg_id: str | None = None,
) -> dict:
    """Persist a chat message (deduplicating on sender + client_msg_id) and return its record."""
    timestamp = ts if ts is not None else time.time()
    cmsg = client_msg_id.strip() if isinstance(client_msg_id, str) and client_msg_id.strip() else None
    try:
        msg_id = database.insert_returning_id(
            """
            INSERT INTO messages (room, sender, text, ts, reply_to_id, client_msg_id)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (room, sender, text, timestamp, reply_to_id, cmsg),
        )
        return {
            "id": msg_id,
            "room": room,
            "sender": sender,
            "text": text,
            "ts": timestamp,
            "reply_to_id": reply_to_id,
            "edited_at": None,
            "client_msg_id": cmsg,
            "duplicate": False,
        }
    except UniqueViolation:
        if cmsg is not None:
            row = database.fetchone(
                "SELECT id, room, sender, text, ts, reply_to_id, edited_at, client_msg_id FROM messages WHERE sender = %s AND client_msg_id = %s LIMIT 1",
                (sender, cmsg),
            )
            if row is not None:
                return {
                    "id": row[0],
                    "room": row[1],
                    "sender": row[2],
                    "text": row[3],
                    "ts": row[4],
                    "reply_to_id": row[5],
                    "edited_at": row[6],
                    "client_msg_id": row[7],
                    "duplicate": True,
                }
        raise


def mark_message_delivered(message_id: int, user_id: int, ts: float | None = None) -> bool:
    """Mark a message delivered to user_id; return True if newly marked."""
    now = ts if ts is not None else time.time()
    with database.transaction() as tx:
        existing = tx.fetchone(
            "SELECT delivered_at FROM message_receipts WHERE message_id = %s AND user_id = %s",
            (message_id, user_id),
        )
        if existing is not None:
            if existing[0] is not None:
                return False
            tx.execute(
                "UPDATE message_receipts SET delivered_at = %s WHERE message_id = %s AND user_id = %s",
                (now, message_id, user_id),
            )
            return True
        tx.execute(
            "INSERT INTO message_receipts (message_id, user_id, delivered_at, read_at) VALUES (%s, %s, %s, NULL)",
            (message_id, user_id, now),
        )
        return True


def mark_messages_read_up_to(
    room: str, reader_id: int, reader_username: str, up_to_message_id: int, ts: float | None = None
) -> list[tuple[int, str]]:
    """Mark unread messages in room (id <= up_to_message_id) read by reader_id; return [(msg_id, sender)]."""
    now = ts if ts is not None else time.time()
    marked: list[tuple[int, str]] = []
    with database.transaction() as tx:
        rows = tx.fetchall(
            """
            SELECT m.id, m.sender
            FROM messages m
            LEFT JOIN message_receipts mr ON mr.message_id = m.id AND mr.user_id = %s
            WHERE m.room = %s
              AND m.id <= %s
              AND LOWER(m.sender) != LOWER(%s)
              AND (mr.read_at IS NULL)
            ORDER BY m.id ASC
            """,
            (reader_id, room, up_to_message_id, reader_username),
        )
        for msg_id, sender in rows:
            tx.execute(
                """
                INSERT INTO message_receipts (message_id, user_id, delivered_at, read_at)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (message_id, user_id) DO UPDATE
                SET delivered_at = COALESCE(message_receipts.delivered_at, EXCLUDED.delivered_at),
                    read_at = COALESCE(message_receipts.read_at, EXCLUDED.read_at)
                """,
                (msg_id, reader_id, now, now),
            )
            marked.append((msg_id, sender))
    return marked


def get_message_receipt_status(
    message_id: int, sender_username: str, is_group: bool, room_id: int | None = None
) -> dict:
    """Compute {status: 'sent'|'delivered'|'read', read_by: [...]} for a message."""
    rows = database.fetchall(
        """
        SELECT u.username, u.display_name, mr.delivered_at, mr.read_at, u.id
        FROM message_receipts mr
        JOIN users u ON u.id = mr.user_id
        WHERE mr.message_id = %s AND LOWER(u.username) != LOWER(%s)
        ORDER BY mr.read_at ASC
        """,
        (message_id, sender_username),
    )
    delivered_any = any(r[2] is not None for r in rows)
    read_by = [
        {"username": r[0], "display_name": r[1], "read_at": r[3]}
        for r in rows
        if r[3] is not None
    ]
    if is_group and room_id is not None:
        members = [
            m["id"]
            for m in get_room_members(room_id)
            if m["username"].lower() != sender_username.lower()
        ]
        read_ids = {r[4] for r in rows if r[3] is not None}
        all_read = bool(members) and all(mid in read_ids for mid in members)
        status = "read" if all_read else ("delivered" if delivered_any else "sent")
    else:
        status = "read" if read_by else ("delivered" if delivered_any else "sent")
    return {"status": status, "read_by": read_by}


def get_recent_messages(
    room: str,
    limit: int = 50,
    viewer_id: int | None = None,
    viewer_username: str = "",
    include_receipts: bool = True,
    is_group: bool = False,
    room_id: int | None = None,
) -> list[dict]:
    """Return the last `limit` messages for a room, ordered oldest to newest, with replies & receipts."""
    rows = database.fetchall(
        """
        SELECT m.id, m.room, m.sender, m.text, m.ts, m.reply_to_id, m.edited_at, m.client_msg_id
        FROM messages m
        WHERE m.room = %s
        ORDER BY m.id DESC
        LIMIT %s
        """,
        (room, limit),
    )
    rows.reverse()
    out: list[dict] = []
    for r in rows:
        item: dict[str, Any] = {
            "id": r[0],
            "room": r[1],
            "sender": r[2],
            "text": r[3],
            "ts": r[4],
            "reply_to_id": r[5],
            "edited_at": r[6],
            "client_msg_id": r[7],
            "reply_to": build_reply_quote(r[5], room) if r[5] else None,
        }
        if include_receipts and viewer_username and r[2].lower() == viewer_username.lower():
            rec = get_message_receipt_status(r[0], r[2], is_group=is_group, room_id=room_id)
            item["status"] = rec["status"]
            item["read_by"] = rec["read_by"]
        out.append(item)
    return out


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
        SELECT id, username, display_name, password_hash, role, find_mode, created_at,
               send_read_receipts, send_typing, theme_pref, status, suspended_until, last_login_at, failed_logins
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
        "send_read_receipts": bool(row[7]),
        "send_typing": bool(row[8]),
        "theme_pref": row[9] or "system",
        "status": row[10] or "active",
        "suspended_until": row[11],
        "last_login_at": row[12],
        "failed_logins": row[13] or 0,
    }


def get_user_by_id(user_id: int) -> dict | None:
    """Fetch public user fields by user ID."""
    row = database.fetchone(
        """
        SELECT id, username, display_name, role, find_mode,
               send_read_receipts, send_typing, theme_pref, status, suspended_until, last_login_at, failed_logins
        FROM users WHERE id = %s LIMIT 1
        """,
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
        "send_read_receipts": bool(row[5]),
        "send_typing": bool(row[6]),
        "theme_pref": row[7] or "system",
        "status": row[8] or "active",
        "suspended_until": row[9],
        "last_login_at": row[10],
        "failed_logins": row[11] or 0,
    }


def update_user_settings(
    user_id: int,
    display_name: str | None = None,
    find_mode: str | None = None,
    send_read_receipts: bool | None = None,
    send_typing: bool | None = None,
    theme_pref: str | None = None,
) -> dict | None:
    """Update a user's display_name, find_mode, privacy toggles, and/or theme_pref."""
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
        if send_read_receipts is not None:
            val = send_read_receipts if database.backend == "postgres" else int(bool(send_read_receipts))
            tx.execute(
                "UPDATE users SET send_read_receipts = %s WHERE id = %s",
                (val, user_id),
            )
        if send_typing is not None:
            val = send_typing if database.backend == "postgres" else int(bool(send_typing))
            tx.execute(
                "UPDATE users SET send_typing = %s WHERE id = %s",
                (val, user_id),
            )
        if theme_pref is not None:
            tx.execute(
                "UPDATE users SET theme_pref = %s WHERE id = %s",
                (theme_pref, user_id),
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
            SELECT u.id, u.username, u.display_name, u.role, u.find_mode, s.expires_at,
                   u.send_read_receipts, u.send_typing, u.theme_pref, u.status, u.suspended_until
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
        "send_read_receipts": bool(row[6]),
        "send_typing": bool(row[7]),
        "theme_pref": row[8] or "system",
        "status": row[9] or "active",
        "suspended_until": row[10],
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
