"""Copy existing NetChat SQLite data into PostgreSQL preserving IDs and relations.

Usage:
    python -m app.migrate_sqlite_to_postgres <sqlite_path> [--force]
"""

import argparse
import os
from pathlib import Path
import sqlite3
import sys

from app import db


def copy_sqlite_to_postgres(
    sqlite_path: Path, database_url: str, force: bool = False
) -> dict[str, int]:
    """Copy users, contacts, requests, blocks, rooms, members, invites, bans, and messages."""
    if not sqlite_path.exists():
        raise FileNotFoundError(f"SQLite file not found: {sqlite_path}")
    if not database_url.strip().startswith("postgres"):
        raise ValueError("DATABASE_URL must be set to a PostgreSQL connection string.")

    target = db.reset_db(database_url=database_url)
    if target.backend != "postgres":
        raise RuntimeError("Target database is not PostgreSQL.")
    db.init_db()

    src = sqlite3.connect(sqlite_path)
    counts: dict[str, int] = {}
    try:
        with target.transaction() as tx:
            existing = tx.fetchone("SELECT COUNT(*) FROM users")
            if existing and existing[0] > 0 and not force:
                raise RuntimeError(
                    "Target PostgreSQL database is not empty (pass --force to overwrite)."
                )
            if force:
                for tbl in (
                    "invites",
                    "room_members",
                    "rooms",
                    "blocks",
                    "contact_requests",
                    "contacts",
                    "sessions",
                    "messages",
                    "bans",
                    "users",
                ):
                    tx.execute(f"DELETE FROM {tbl}")

            users = src.execute(
                "SELECT id, username, COALESCE(NULLIF(username_key, ''), LOWER(username)), display_name, password_hash, role, COALESCE(find_mode, 'anyone_with_username'), created_at FROM users ORDER BY id"
            ).fetchall()
            for r in users:
                tx.execute(
                    "INSERT INTO users (id, username, username_key, display_name, password_hash, role, find_mode, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                    r,
                )
            counts["users"] = len(users)

            contacts = src.execute(
                "SELECT user_id, contact_id, created_at FROM contacts"
            ).fetchall()
            for r in contacts:
                tx.execute(
                    "INSERT INTO contacts (user_id, contact_id, created_at) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                    r,
                )
            counts["contacts"] = len(contacts)

            reqs = src.execute(
                "SELECT id, from_user, to_user, status, created_at FROM contact_requests ORDER BY id"
            ).fetchall()
            for r in reqs:
                tx.execute(
                    "INSERT INTO contact_requests (id, from_user, to_user, status, created_at) VALUES (%s, %s, %s, %s, %s)",
                    r,
                )
            counts["contact_requests"] = len(reqs)

            blocks = src.execute(
                "SELECT user_id, blocked_id, created_at FROM blocks"
            ).fetchall()
            for r in blocks:
                tx.execute(
                    "INSERT INTO blocks (user_id, blocked_id, created_at) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                    r,
                )
            counts["blocks"] = len(blocks)

            rooms = src.execute(
                "SELECT id, name, owner_id, visibility, description, created_at FROM rooms ORDER BY id"
            ).fetchall()
            for r in rooms:
                tx.execute(
                    "INSERT INTO rooms (id, name, owner_id, visibility, description, created_at) VALUES (%s, %s, %s, %s, %s, %s)",
                    r,
                )
            counts["rooms"] = len(rooms)

            members = src.execute(
                "SELECT room_id, user_id, role, joined_at FROM room_members"
            ).fetchall()
            for r in members:
                tx.execute(
                    "INSERT INTO room_members (room_id, user_id, role, joined_at) VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING",
                    r,
                )
            counts["room_members"] = len(members)

            invites = src.execute(
                "SELECT token_hash, kind, target_id, created_by, expires_at, max_uses, uses, revoked, created_at FROM invites"
            ).fetchall()
            for r in invites:
                tx.execute(
                    "INSERT INTO invites (token_hash, kind, target_id, created_by, expires_at, max_uses, uses, revoked, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
                    r,
                )
            counts["invites"] = len(invites)

            bans = src.execute("SELECT name, banned_at FROM bans").fetchall()
            for r in bans:
                tx.execute(
                    "INSERT INTO bans (name, banned_at) VALUES (%s, %s) ON CONFLICT (name) DO UPDATE SET banned_at = EXCLUDED.banned_at",
                    r,
                )
            counts["bans"] = len(bans)

            messages = src.execute(
                "SELECT id, room, sender, text, ts FROM messages ORDER BY id"
            ).fetchall()
            for r in messages:
                tx.execute(
                    "INSERT INTO messages (id, room, sender, text, ts) VALUES (%s, %s, %s, %s, %s)",
                    r,
                )
            counts["messages"] = len(messages)

            # Sync PostgreSQL SERIAL sequences after explicit ID inserts.
            for tbl in ("users", "contact_requests", "rooms", "messages"):
                tx.execute(
                    f"SELECT setval(pg_get_serial_sequence('{tbl}', 'id'), COALESCE((SELECT MAX(id) FROM {tbl}), 1), true)"
                )
    finally:
        src.close()

    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate SQLite NetChat DB to PostgreSQL.")
    parser.add_argument("sqlite_path", help="Path to source SQLite database (e.g. netchat.db)")
    parser.add_argument("--force", action="store_true", help="Overwrite non-empty target tables")
    args = parser.parse_args()

    url = os.getenv("DATABASE_URL", "").strip()
    try:
        counts = copy_sqlite_to_postgres(Path(args.sqlite_path), url, force=args.force)
    except Exception as exc:
        print(f"Migration failed: {exc}", file=sys.stderr)
        return 1

    print("Migration complete:")
    for k, v in counts.items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
