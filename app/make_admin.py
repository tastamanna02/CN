"""CLI script to promote an existing user to the 'admin' role: python -m app.make_admin <username>."""

import sys

from app import db


def main() -> int:
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        print("Usage: python -m app.make_admin <username>")
        return 1

    username = sys.argv[1].strip()
    db.init_db()
    if db.set_user_role(username, "admin"):
        print(f"User '{username}' is now an admin.")
        return 0
    print(f"User '{username}' not found.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
