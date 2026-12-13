"""CLI script to promote an existing user: python -m app.make_admin <username> [--role owner|admin|moderator]."""

import argparse

from app import auth, db
from app.auth import AuthError
from app.permissions import ROLES


def main() -> int:
    parser = argparse.ArgumentParser(description="Assign a role to a NetChat user.")
    parser.add_argument("username", help="Target username")
    parser.add_argument("--role", default="admin", choices=ROLES, help="Role to assign (default: admin)")
    args = parser.parse_args()

    try:
        username = auth.normalize_username(args.username)
    except AuthError as exc:
        print(exc.message)
        return 1
    db.init_db()
    if db.set_user_role(username, args.role):
        print(f"User '{username}' is now '{args.role}'.")
        return 0
    print(f"User '{username}' not found.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
