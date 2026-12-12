"""Seed demo accounts, contacts, and a private group for the NetChat video demo.

Requires ALLOW_SEED=1 in the environment and never modifies existing real accounts.
Run: ALLOW_SEED=1 python -m app.seed_demo
"""

import os
import sys
import time

from app import auth, db

DEMO_PASSWORD = "demo_password_123"


def main() -> int:
    if os.getenv("ALLOW_SEED", "").strip() != "1":
        print("Refused: set ALLOW_SEED=1 to run the demo seed script.")
        return 1

    db.init_db()
    demo_specs = [
        ("alice", "Alice Rahman"),
        ("bob", "Bob Karim"),
        ("rafi", "Rafi Hasan"),
    ]

    users_by_name: dict[str, dict] = {}
    for uname, dname in demo_specs:
        existing = db.get_user_by_username(uname)
        if existing is not None:
            print(f"[SKIP] Account '{uname}' already exists (left untouched).")
            users_by_name[uname] = existing
        else:
            created = auth.register_account(uname, DEMO_PASSWORD, dname)
            users_by_name[uname] = created
            print(f"[CREATE] Demo user '{uname}' ({dname})")

    alice = users_by_name["alice"]
    bob = users_by_name["bob"]
    rafi = users_by_name["rafi"]

    db.add_contact_pair(alice["id"], bob["id"])
    db.add_contact_pair(alice["id"], rafi["id"])
    print("[CONTACTS] Linked alice <-> bob and alice <-> rafi")

    room = db.get_room_by_name("Networking Lab")
    if room is None:
        room = db.create_room(
            "Networking Lab",
            alice["id"],
            visibility="private",
            description="Private university networking study group",
        )
        assert room is not None
        db.add_room_member(room["id"], bob["id"], role="member")
        db.add_room_member(room["id"], rafi["id"], role="member")
        now = time.time()
        db.save_message(room["name"], "alice", "Welcome to Networking Lab!", now - 120)
        db.save_message(room["name"], "bob", "Testing TCP + WebSocket framing here.", now - 60)
        db.save_message(room["name"], "rafi", "Sockets and AES-GCM look clean!", now - 15)
        print("[GROUP] Created private group 'Networking Lab' with sample messages")
    else:
        print("[SKIP] Group 'Networking Lab' already exists.")

    print(f"\nDemo ready! Shared password for new demo accounts: {DEMO_PASSWORD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
