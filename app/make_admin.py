"""CLI script to promote an existing user to the 'admin' role: python -m app.make_admin <username>."""

import sys

from app import auth, db
from app.auth import AuthError


def main() -> int:
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        print("Usage: python -m app.make_admin <username>")
        return 1

    try:
        username = auth.normalize_username(sys.argv[1])
    except AuthError as exc:
        print(exc.message)
        return 1
    db.init_db()
    if db.set_user_role(username, "admin"):
        print(f"User '{username}' is now an admin.")
        return 0
    print(f"User '{username}' not found.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
