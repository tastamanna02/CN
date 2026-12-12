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
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.init_db()
    with auth._failed_lock:
        auth._failed_attempts.clear()
    yield test_db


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
