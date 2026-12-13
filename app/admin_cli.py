"""Terminal admin CLI sharing app/admin_service and app/audit with the web Admin Panel.

Usage:
    python -m app.admin_cli users list
    python -m app.admin_cli users search <query>
    python -m app.admin_cli ban <username> --reason "..."
    python -m app.admin_cli unban <username>
    python -m app.admin_cli announce "<text>" [--level info|warning|maintenance]
    python -m app.admin_cli audit tail [--limit 20]
"""

import argparse
from datetime import datetime, timezone
import sys

from app import admin_service, audit, db


def _cli_actor() -> dict:
    return {"id": None, "username": "cli_admin", "role": "owner"}


def main() -> int:
    parser = argparse.ArgumentParser(description="NetChat terminal admin CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_users = sub.add_parser("users", help="List or search users")
    p_users.add_argument("action", choices=["list", "search"])
    p_users.add_argument("query", nargs="?", default="")

    p_ban = sub.add_parser("ban", help="Ban a user")
    p_ban.add_argument("username")
    p_ban.add_argument("--reason", required=True)

    p_unban = sub.add_parser("unban", help="Unban a user")
    p_unban.add_argument("username")

    p_ann = sub.add_parser("announce", help="Create a system announcement")
    p_ann.add_argument("text")
    p_ann.add_argument("--level", default="info", choices=["info", "warning", "maintenance"])

    p_audit = sub.add_parser("audit", help="Inspect audit log")
    p_audit.add_argument("action", choices=["tail"])
    p_audit.add_argument("--limit", type=int, default=20)

    args = parser.parse_args()
    db.init_db()
    actor = _cli_actor()

    if args.cmd == "users":
        data = admin_service.list_users(q=args.query if args.action == "search" else "")
        for u in data["users"]:
            print(f"{u['id']:>4}  {u['username']:<20}  {u['role']:<10}  {u['status']:<10}  reports={u['report_count']}")
        return 0

    if args.cmd == "ban":
        u = db.get_user_by_username(args.username)
        if not u:
            print("User not found.", file=sys.stderr)
            return 1
        admin_service.ban_user(actor, u["id"], args.reason, ip="cli")
        print(f"Banned {u['username']}.")
        return 0

    if args.cmd == "unban":
        u = db.get_user_by_username(args.username)
        if not u:
            print("User not found.", file=sys.stderr)
            return 1
        admin_service.unban_user(actor, u["id"], ip="cli")
        print(f"Unbanned {u['username']}.")
        return 0

    if args.cmd == "announce":
        ann = admin_service.create_announcement(actor, args.text, level=args.level, ip="cli")
        print(f"Announcement #{ann['id']} ({ann['level']}) created.")
        return 0

    if args.cmd == "audit":
        data = audit.query_audit(page=1, page_size=args.limit)
        for e in data["entries"]:
            ts = datetime.fromtimestamp(e["created_at"], tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            print(f"#{e['id']} [{ts}] {e['actor_name']} -> {e['action']} ({e['target_type']}:{e['target_name']})")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
