"""Pytest tests for real user accounts, scrypt hashing, sessions, bans, and admin role."""

import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from app import auth, db
from app.hub import ChatHub
from app.main import app


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    test_db = tmp_path / "test_auth.db"
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.reset_db(database_url="", db_path=None)
    db.init_db()
    with auth._failed_lock:
        auth._failed_attempts.clear()
    yield test_db
    db.reset_db(database_url="", db_path=None)


def test_register_login_and_scrypt_hash_storage(isolated_db):
    user = auth.register_account("Alice_01", "secret1234", "Alice Display")
    assert user["username"] == "Alice_01"
    assert user["display_name"] == "Alice Display"
    assert user["role"] == "user"

    # Inspect raw SQLite row: password must NEVER be stored in plaintext
    with sqlite3.connect(isolated_db) as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE username = ?", ("Alice_01",)
        ).fetchone()
    assert row is not None
    assert "secret1234" not in row[0]
    assert "$" in row[0]

    logged_in = auth.login_account("alice_01", "secret1234", client_ip="1.2.3.4")
    assert logged_in["username"] == "Alice_01"


def test_duplicate_username_case_insensitive_rejected():
    auth.register_account("BobUser", "password123")
    with pytest.raises(auth.AuthError) as exc:
        auth.register_account("bobuser", "password456")
    assert exc.value.message == "That username is taken"


def test_wrong_password_generic_message_and_rate_limit():
    auth.register_account("CarolUser", "validpass99")
    for _ in range(5):
        with pytest.raises(auth.AuthError) as exc:
            auth.login_account("CarolUser", "wrongpass", client_ip="9.9.9.9")
        assert exc.value.message == "Wrong username or password"

    # 6th attempt within 5 minutes hits rate limit
    with pytest.raises(auth.AuthError) as exc2:
        auth.login_account("CarolUser", "validpass99", client_ip="9.9.9.9")
    assert exc2.value.status_code == 429
    assert "Too many attempts" in exc2.value.message


def test_expired_or_tampered_session_rejected():
    u = auth.register_account("SessUser", "password123")
    token = auth.issue_session(u["id"])
    assert auth.get_user_from_token(token) is not None
    assert auth.get_user_from_token(token + "tampered") is None

    # Expired session
    db.create_session(auth.hash_token("expired_tok"), u["id"], time.time() - 10)
    assert auth.get_user_from_token("expired_tok") is None


def test_non_admin_refused_and_banned_user_blocked():
    client = TestClient(app)
    r = client.post("/api/register", json={"username": "NormalUser", "password": "password123"})
    assert r.status_code == 200
    assert client.get("/api/me").json()["role"] == "user"
    assert client.get("/api/stats").status_code == 403

    # Non-admin /kick refused in ChatHub
    hub = ChatHub()
    msgs = []
    conn = hub.add("NormalUser", "WS", lambda d: msgs.append(d.decode()), "127.0.0.1:1", is_admin=False)
    hub.dispatch(conn, {"type": "chat", "text": "/kick Someone"})
    assert any("Commands can only be executed by admin" in m for m in msgs)

    # Ban blocks login
    db.add_ban("NormalUser")
    r_login = client.post("/api/login", json={"username": "NormalUser", "password": "password123"})
    assert r_login.status_code == 403
    assert "banned" in r_login.json()["detail"].lower()


def test_make_admin_and_cookie_logout():
    client = TestClient(app)
    client.post("/api/register", json={"username": "PromoUser", "password": "password123"})
    assert db.set_user_role("PromoUser", "admin") is True
    assert client.get("/api/me").json()["role"] == "admin"
    assert client.get("/api/stats").status_code == 200

    client.post("/api/logout")
    assert client.get("/api/me").status_code == 401


def test_newest_login_replaces_old_session_and_other_users_unaffected():
    from app.hub import hub
    import json as _json

    c1 = TestClient(app)
    c2 = TestClient(app)
    c3 = TestClient(app)
    assert c1.post("/api/register", json={"username": "frozen01", "password": "password123"}).status_code == 200
    assert c2.post("/api/login", json={"username": "frozen01", "password": "password123"}).status_code == 200
    assert c3.post("/api/register", json={"username": "other02", "password": "password123"}).status_code == 200

    with c3.websocket_connect("/ws") as ws_other:
        hello_other = _json.loads(ws_other.receive_text())
        assert hello_other["type"] == "hello"

        with c1.websocket_connect("/ws") as ws1:
            hello1 = _json.loads(ws1.receive_text())
            assert hello1["type"] == "hello"

            with c2.websocket_connect("/ws") as ws2:
                hello2 = _json.loads(ws2.receive_text())
                assert hello2["type"] == "hello"

                # First connection receives signed_out_elsewhere and is closed
                msg1 = _json.loads(ws1.receive_text())
                assert msg1["type"] == "signed_out_elsewhere"
                assert "signed in on another device" in msg1["text"].lower()

                # Exactly one connection for frozen01 in hub, and other02 is unaffected
                frozen_conns = [c for c in hub.connections.values() if c.nickname.lower() == "frozen01"]
                other_conns = [c for c in hub.connections.values() if c.nickname.lower() == "other02"]
                assert len(frozen_conns) == 1
                assert len(other_conns) == 1


def test_ping_timeout_cleans_up_dead_client():
    import time
    from app.hub import hub

    closed = []
    conn = hub.add(
        "GhostUser",
        "TCP",
        lambda d: None,
        "127.0.0.1:9999",
        close=lambda: closed.append(True),
    )
    conn.last_pong = time.time() - 25.0
    hub.heartbeat_tick(timeout_sec=20.0)
    assert closed == [True]
    assert not hub.nickname_taken("GhostUser")

    # User can connect again cleanly
    conn2 = hub.add("GhostUser", "TCP", lambda d: None, "127.0.0.1:9998")
    assert conn2 is not None
    hub.remove(conn2.conn_id)


def test_logout_closes_live_connection_and_relogin_works():
    import json as _json
    from app.hub import hub

    c = TestClient(app)
    assert c.post("/api/register", json={"username": "LogoutUser", "password": "password123"}).status_code == 200
    with c.websocket_connect("/ws") as ws:
        hello = _json.loads(ws.receive_text())
        assert hello["type"] == "hello"
        assert hub.nickname_taken("LogoutUser")

        r = c.post("/api/logout")
        assert r.status_code == 200
        assert not hub.nickname_taken("LogoutUser")

    assert c.post("/api/login", json={"username": "LogoutUser", "password": "password123"}).status_code == 200
    with c.websocket_connect("/ws") as ws2:
        hello2 = _json.loads(ws2.receive_text())
        assert hello2["type"] == "hello"


def test_canonical_username_duplicates_and_lookalikes_rejected():
    client = TestClient(app)
    r1 = client.post("/api/register", json={"username": "tasnim", "password": "password123"})
    assert r1.status_code == 200

    for variant, expected_status in [("Tasnim", 409), (" TASNIM ", 409), ("tasn\u0131m", 400)]:
        r = client.post("/api/register", json={"username": variant, "password": "password123"})
        assert r.status_code == expected_status

    # Login works with any case or whitespace
    for login_variant in ("Tasnim", " tasnim ", "TASNIM"):
        c = TestClient(app)
        rl = c.post("/api/login", json={"username": login_variant, "password": "password123"})
        assert rl.status_code == 200


def test_concurrent_registrations_produce_exactly_one_account():
    import threading

    results = []
    lock = threading.Lock()
    barrier = threading.Barrier(2)

    def worker():
        c = TestClient(app)
        barrier.wait()
        r = c.post("/api/register", json={"username": "RaceUser", "password": "password123"})
        with lock:
            results.append(r.status_code)

    t1 = threading.Thread(target=worker)
    t2 = threading.Thread(target=worker)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert sorted(results) == [200, 409]


def test_reserved_invalid_and_banned_case_variants_rejected():
    client = TestClient(app)
    for reserved in ("admin", "ADMIN", "root", "system", "null", "me"):
        r = client.post("/api/register", json={"username": reserved, "password": "password123"})
        assert r.status_code == 400
        assert "not available" in r.json()["detail"].lower()

    for bad in ("a b", "a@b", "a.b", "ab", "alice\u00e9"):
        r = client.post("/api/register", json={"username": bad, "password": "password123"})
        assert r.status_code == 400

    # Banned name cannot be re-registered in another case
    db.add_ban("BannedCase")
    r_ban = client.post("/api/register", json={"username": "BANNEDCASE", "password": "password123"})
    assert r_ban.status_code == 400
    assert "not available" in r_ban.json()["detail"].lower()


def test_unique_index_and_safe_duplicate_migration(tmp_path, monkeypatch):
    import sqlite3

    legacy_db = tmp_path / "legacy.db"
    conn = sqlite3.connect(legacy_db)
    conn.execute(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            display_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            created_at REAL NOT NULL
        )
        """
    )
    conn.execute(
        "INSERT INTO users (username, display_name, password_hash, role, created_at) VALUES (?, ?, ?, 'user', 1.0)",
        ("Tasnim", "Tasnim 1", "h1"),
    )
    conn.execute(
        "INSERT INTO users (username, display_name, password_hash, role, created_at) VALUES (?, ?, ?, 'user', 2.0)",
        ("tasnim", "Tasnim 2", "h2"),
    )
    conn.commit()
    conn.close()

    monkeypatch.setattr(db, "DB_PATH", legacy_db)
    db.init_db()
    # Running init_db twice must be idempotent
    db.init_db()

    check = sqlite3.connect(legacy_db)
    idx = check.execute(
        "SELECT name FROM sqlite_master WHERE type='index' AND name='idx_users_username_key'"
    ).fetchone()
    assert idx is not None

    users = check.execute("SELECT id, username, username_key FROM users ORDER BY id").fetchall()
    assert len(users) == 2
    assert users[0][2] == "tasnim"
    assert users[1][1] == "tasnim_2" and users[1][2] == "tasnim_2"

    logs = check.execute("SELECT old_username, new_username, user_id FROM migration_log").fetchall()
    assert logs == [("tasnim", "tasnim_2", 2)]
    check.close()


def test_username_available_endpoint_and_tcp_register():
    client = TestClient(app)
    r_ok = client.get("/api/username-available?u=fresh_name")
    assert r_ok.status_code == 200
    assert r_ok.json()["available"] is True

    r_res = client.get("/api/username-available?u=admin")
    assert r_res.status_code == 200
    assert r_res.json()["available"] is False

    # TCP register path uses auth.register_account
    assert client.post("/api/register", json={"username": "tcp_dup", "password": "password123"}).status_code == 200
    try:
        auth.register_account("TCP_DUP", "password123")
        assert False, "Expected AuthError"
    except auth.AuthError as exc:
        assert exc.status_code == 409
