"""Pytest tests for privacy-first contacts, private rooms, invites, blocks, and migration."""

import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from app import auth, db
from app.hub import ChatHub
from app.main import app


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    test_db = tmp_path / "test_privacy.db"
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.reset_db(database_url="", db_path=None)
    db.init_db()
    with auth._failed_lock:
        auth._failed_attempts.clear()
    with auth._action_lock:
        auth._action_history.clear()
    yield test_db
    db.reset_db(database_url="", db_path=None)


def _reg(client: TestClient, username: str, password: str = "password123") -> None:
    r = client.post("/api/register", json={"username": username, "password": password})
    assert r.status_code == 200


def test_new_account_starts_empty_and_no_global_leaks():
    c1 = TestClient(app)
    c2 = TestClient(app)
    _reg(c1, "user_one")
    _reg(c2, "user_two")

    assert c1.get("/api/contacts").json()["contacts"] == []
    assert c1.get("/api/rooms").json()["rooms"] == []
    assert c1.get("/api/requests").json() == {"incoming": [], "outgoing": []}
    assert "user_two" not in c1.get("/api/status").text


def test_exact_lookup_and_invite_only_hides_existence():
    c1 = TestClient(app)
    c2 = TestClient(app)
    _reg(c1, "Searcher")
    _reg(c2, "TargetUser")

    # Partial username returns nothing
    assert c1.get("/api/users/lookup?username=Target").status_code == 404
    # Exact match works
    r = c1.get("/api/users/lookup?username=targetuser")
    assert r.status_code == 200 and r.json()["username"] == "TargetUser"

    # Switch TargetUser to invite_only -> exact same generic 404
    c2.patch("/api/me/settings", json={"find_mode": "invite_only"})
    r_hidden = c1.get("/api/users/lookup?username=TargetUser")
    r_missing = c1.get("/api/users/lookup?username=DoesNotExist99")
    assert r_hidden.status_code == 404 and r_missing.status_code == 404
    assert r_hidden.json()["detail"] == r_missing.json()["detail"] == "No user found"


def test_pm_requires_accepted_contact_and_respects_blocks():
    c1 = TestClient(app)
    c2 = TestClient(app)
    _reg(c1, "AliceP")
    _reg(c2, "BobP")

    u1 = db.get_user_by_username("AliceP")
    u2 = db.get_user_by_username("BobP")
    hub = ChatHub()
    a_msgs, b_msgs = [], []
    ca = hub.add("AliceP", "WS", lambda d: a_msgs.append(d.decode()), "127.0.0.1:1", user_id=u1["id"])
    cb = hub.add("BobP", "WS", lambda d: b_msgs.append(d.decode()), "127.0.0.1:2", user_id=u2["id"])

    # Non-contacts -> rejected
    hub.dispatch(ca, {"type": "chat", "to": "BobP", "text": "hello"})
    assert b_msgs == [] and any("accepted contacts" in m for m in a_msgs)

    # Request + accept -> works
    req = c1.post("/api/requests", json={"username": "BobP"}).json()["request"]
    c2.post(f"/api/requests/{req['id']}/accept")
    b_msgs.clear()
    hub.dispatch(ca, {"type": "chat", "to": "BobP", "text": "hi friend"})
    assert any("hi friend" in m for m in b_msgs)

    # Block -> rejected again
    c2.post("/api/blocks", json={"username": "AliceP"})
    a_msgs.clear()
    b_msgs.clear()
    hub.dispatch(ca, {"type": "chat", "to": "BobP", "text": "blocked?"})
    assert b_msgs == [] and any("blocked" in m.lower() for m in a_msgs)


def test_non_member_cannot_read_or_receive_group_messages():
    c1 = TestClient(app)
    c2 = TestClient(app)
    _reg(c1, "OwnerU")
    _reg(c2, "OutsiderU")

    room = c1.post("/api/rooms", json={"name": "SecretLab", "visibility": "private"}).json()["room"]
    assert c2.get(f"/api/rooms/{room['id']}/members").status_code == 403
    assert c2.get(f"/api/rooms/{room['id']}/messages").status_code == 403

    u1 = db.get_user_by_username("OwnerU")
    u2 = db.get_user_by_username("OutsiderU")
    hub = ChatHub()
    m1, m2 = [], []
    c_own = hub.add("OwnerU", "WS", lambda d: m1.append(d.decode()), "127.0.0.1:1", user_id=u1["id"])
    c_out = hub.add("OutsiderU", "WS", lambda d: m2.append(d.decode()), "127.0.0.1:2", user_id=u2["id"])

    hub.dispatch(c_own, {"type": "chat", "room": "SecretLab", "text": "top secret"})
    assert any("top secret" in m for m in m1)
    assert m2 == []

    # Outsider cannot send to SecretLab either
    hub.dispatch(c_out, {"type": "chat", "room": "SecretLab", "text": "intrude"})
    assert any("not a member" in m for m in m2)


def test_invite_hash_storage_expiry_revocation_and_max_uses(isolated_db):
    c1 = TestClient(app)
    c2 = TestClient(app)
    _reg(c1, "InviterU")
    _reg(c2, "RedeemerU")

    inv = c1.post("/api/invites/user").json()
    raw_token = inv["token"]

    # Raw token must NOT be stored in SQLite
    with sqlite3.connect(isolated_db) as conn:
        rows = conn.execute("SELECT token_hash FROM invites").fetchall()
    assert len(rows) == 1 and rows[0][0] != raw_token
    assert rows[0][0] == auth.hash_token(raw_token)

    # Reset link revokes the old token
    inv2 = c1.post("/api/invites/user").json()
    assert c2.post("/api/invites/redeem", json={"token": raw_token}).status_code == 400

    # Expired invite rejected
    u1 = db.get_user_by_username("InviterU")
    db.create_invite(auth.hash_token("exp_tok"), "user", u1["id"], u1["id"], time.time() - 5, max_uses=5)
    assert c2.post("/api/invites/redeem", json={"token": "exp_tok"}).status_code == 400

    # Max uses exhausted rejected
    db.create_invite(auth.hash_token("one_use"), "user", u1["id"], u1["id"], time.time() + 60, max_uses=1)
    assert c2.post("/api/invites/redeem", json={"token": "one_use"}).status_code == 200
    assert c2.post("/api/invites/redeem", json={"token": "one_use"}).status_code == 400
    assert inv2["token"] != raw_token


def test_admin_api_does_not_expose_message_content():
    c_adm = TestClient(app)
    _reg(c_adm, "AdminU")
    db.set_user_role("AdminU", "admin")
    db.save_message("SecretRoom", "Alice", "sensitive-message-body", time.time())
    stats = c_adm.get("/api/stats").json()
    assert "sensitive-message-body" not in str(stats)


def test_migration_preserves_users_messages_without_auto_membership(tmp_path, monkeypatch):
    legacy_db = tmp_path / "legacy.db"
    with sqlite3.connect(legacy_db) as conn:
        conn.execute(
            "CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE COLLATE NOCASE, display_name TEXT, password_hash TEXT, role TEXT DEFAULT 'user', created_at REAL)"
        )
        conn.execute(
            "CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, room TEXT, sender TEXT, text TEXT, ts REAL)"
        )
        conn.execute("INSERT INTO users (username, display_name, password_hash, role, created_at) VALUES ('old_sender', 'Old', 'h', 'user', 1.0)")
        conn.execute("INSERT INTO users (username, display_name, password_hash, role, created_at) VALUES ('old_lurker', 'Lurker', 'h', 'user', 1.0)")
        conn.execute("INSERT INTO messages (room, sender, text, ts) VALUES ('general', 'old_sender', 'legacy msg', 2.0)")
        conn.commit()

    monkeypatch.setattr(db, "DB_PATH", legacy_db)
    db.init_db()

    sender = db.get_user_by_username("old_sender")
    lurker = db.get_user_by_username("old_lurker")
    assert sender is not None and lurker is not None
    assert len(db.get_user_rooms(sender["id"])) == 1
    assert db.get_user_rooms(sender["id"])[0]["visibility"] == "private"
    assert db.get_user_rooms(lurker["id"]) == []
    assert db.get_recent_messages("general", 10)[0]["text"] == "legacy msg"
