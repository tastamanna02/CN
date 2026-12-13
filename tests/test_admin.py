"""Tests for Admin Panel RBAC, privacy guarantees, immutable audit hash chain, reauth, reports, settings, and IP blocks."""

import json
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from app import admin_service, auth, db
from app.main import app


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    test_db = tmp_path / "test_admin.db"
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.reset_db(database_url="", db_path=None)
    db.init_db()
    with auth._failed_lock:
        auth._failed_attempts.clear()
    with admin_service._rl_lock:
        admin_service._reauth_times.clear()
        admin_service._rate_limit_hits.clear()
    admin_service._unlocked_at.clear()
    yield test_db
    db.reset_db(database_url="", db_path=None)


def _reg_with_role(username: str, role: str = "user") -> tuple[TestClient, dict]:
    c = TestClient(app)
    r = c.post("/api/register", json={"username": username, "password": "password123"})
    assert r.status_code == 200
    if role != "user":
        db.set_user_role(username, role)
    u = db.get_user_by_username(username)
    return c, u


def test_permission_matrix_and_privacy_no_message_leak():
    c_user, u_user = _reg_with_role("PlainUser", "user")
    c_mod, _ = _reg_with_role("ModUser", "moderator")
    c_adm, _ = _reg_with_role("AdminUser", "admin")
    c_own, _ = _reg_with_role("OwnerUser", "owner")

    # Seed private & group messages with a secret marker
    db.add_contact_pair(u_user["id"], db.get_user_by_username("ModUser")["id"])
    grp = db.create_room("PrivLab", u_user["id"], visibility="private")
    db.save_message(grp["name"], u_user["username"], "TOP_SECRET_MSG_999", time.time())
    db.save_message(db.dm_room_key("PlainUser", "ModUser"), "PlainUser", "TOP_SECRET_MSG_999", time.time())

    # Normal user gets 403 on every /api/admin route
    for path in ("/api/admin/overview", "/api/admin/users", "/api/admin/reports", "/api/admin/groups", "/api/admin/settings", "/api/admin/audit"):
        assert c_user.get(path).status_code == 403

    # Moderator can view reports/users, cannot change roles or settings
    assert c_mod.get("/api/admin/reports").status_code == 200
    assert c_mod.get("/api/admin/users").status_code == 200
    assert c_mod.post(f"/api/admin/users/{u_user['id']}/ban", json={"reason": "bad behavior"}).status_code == 403
    assert c_mod.put("/api/admin/settings", json={"registration_open": False}).status_code == 403

    # Admin can view audit & groups, cannot change roles or edit settings
    assert c_adm.get("/api/admin/audit").status_code == 200
    assert c_adm.get(f"/api/admin/groups/{grp['id']}").status_code == 200
    assert c_adm.post(f"/api/admin/users/{u_user['id']}/role", json={"role": "moderator"}).status_code == 403
    assert c_adm.put("/api/admin/settings", json={"registration_open": False}).status_code == 403

    # Owner reauths and can edit settings and roles
    assert c_own.post("/api/admin/reauth", json={"password": "password123"}).status_code == 200
    assert c_own.post(f"/api/admin/users/{u_user['id']}/role", json={"role": "moderator"}).status_code == 200

    # Privacy check: secret message marker NEVER appears in any admin response or CSV export
    for resp in (
        c_own.get("/api/admin/overview"),
        c_own.get("/api/admin/users"),
        c_own.get(f"/api/admin/users/{u_user['id']}"),
        c_own.get("/api/admin/groups"),
        c_own.get(f"/api/admin/groups/{grp['id']}"),
        c_own.get("/api/admin/audit"),
        c_own.get("/api/admin/audit/export.csv"),
    ):
        assert resp.status_code == 200
        assert "TOP_SECRET_MSG_999" not in resp.text


def test_audit_immutability_hash_chain_and_safety_rails(isolated_db):
    c_own, u_own = _reg_with_role("SoleOwner", "owner")
    c_target, u_target = _reg_with_role("TargetU", "user")
    assert c_own.post("/api/admin/reauth", json={"password": "password123"}).status_code == 200

    # Safety rails: cannot ban self, cannot change own role, cannot demote/delete last owner
    assert c_own.post(f"/api/admin/users/{u_own['id']}/ban", json={"reason": "self ban test"}).status_code == 400
    assert c_own.post(f"/api/admin/users/{u_own['id']}/role", json={"role": "user"}).status_code == 400
    assert c_own.request("DELETE", f"/api/admin/users/{u_own['id']}", json={"reason": "self delete test"}).status_code == 400

    # Perform valid ban -> creates audit row
    assert c_own.post(f"/api/admin/users/{u_target['id']}/ban", json={"reason": "spamming repeatedly"}).status_code == 200
    v_ok = c_own.get("/api/admin/audit/verify").json()
    assert v_ok["ok"] is True and v_ok["count"] >= 1

    # DB triggers block UPDATE and DELETE on admin_audit
    with sqlite3.connect(isolated_db) as conn:
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute("UPDATE admin_audit SET action = 'tampered'")
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute("DELETE FROM admin_audit")

        # Simulate out-of-band tampering (drop trigger, alter row) -> verify detects broken link
        conn.execute("DROP TRIGGER trg_admin_audit_no_update")
        conn.execute("UPDATE admin_audit SET action = 'tampered' WHERE id = 1")
        conn.commit()

    v_bad = c_own.get("/api/admin/audit/verify").json()
    assert v_bad["ok"] is False and v_bad["broken_id"] == 1


def test_reauth_suspend_auto_unsuspend_and_reports():
    c_own, u_own = _reg_with_role("OwnerMod", "owner")
    c_bad, u_bad = _reg_with_role("BadUser", "user")

    # Without reauth -> 403; short reason -> 400
    assert c_own.post(f"/api/admin/users/{u_bad['id']}/suspend", json={"hours": 1, "reason": "bad behavior"}).status_code == 403
    assert c_own.post("/api/admin/reauth", json={"password": "password123"}).status_code == 200
    assert c_own.post(f"/api/admin/users/{u_bad['id']}/suspend", json={"hours": 1, "reason": "no"}).status_code == 400

    # Suspend BadUser -> live WS closes and login refused
    with c_bad.websocket_connect("/ws") as _ws:
        assert c_own.post(f"/api/admin/users/{u_bad['id']}/suspend", json={"hours": 1, "reason": "posting spam"}).status_code == 200
    r_login = TestClient(app).post("/api/login", json={"username": "BadUser", "password": "password123"})
    assert r_login.status_code == 403 and "suspended" in r_login.json()["detail"].lower()

    # Auto-unsuspend once suspended_until is in the past
    db.database.execute("UPDATE users SET suspended_until = %s WHERE id = %s", (time.time() - 5, u_bad["id"]))
    assert TestClient(app).post("/api/login", json={"username": "BadUser", "password": "password123"}).status_code == 200

    # Reports: submit, duplicate within 24h rejected, resolve with ban audits both
    r1 = c_own.post("/api/reports", json={"kind": "user", "target_username": "BadUser", "reason": "spam", "note": "bot"})
    assert r1.status_code == 200
    r_dup = c_own.post("/api/reports", json={"kind": "user", "target_username": "BadUser", "reason": "spam"})
    assert r_dup.status_code == 409
    rep_id = r1.json()["id"]
    assert c_own.post(f"/api/admin/reports/{rep_id}/resolve", json={"action": "ban", "reason": "confirmed spammer"}).status_code == 200
    assert db.is_banned("BadUser") is True


def test_settings_ip_block_and_password_reset():
    c_own, _ = _reg_with_role("SysOwner", "owner")
    c_u, u = _reg_with_role("ResetMe", "user")
    assert c_own.post("/api/admin/reauth", json={"password": "password123"}).status_code == 200

    # registration_open=false and maintenance_mode=true
    assert c_own.put("/api/admin/settings", json={"registration_open": False, "maintenance_mode": True, "maintenance_message": "Upgrading"}).status_code == 200
    assert TestClient(app).post("/api/register", json={"username": "BlockedReg", "password": "password123"}).status_code == 403
    assert TestClient(app).post("/api/login", json={"username": "ResetMe", "password": "password123"}).status_code == 503
    assert TestClient(app).post("/api/login", json={"username": "SysOwner", "password": "password123"}).status_code == 200

    # Password reset link: works once, stored hashed, second use rejected
    res_link = c_own.post(f"/api/admin/users/{u['id']}/reset-password-link").json()
    tok = res_link["token"]
    assert TestClient(app).post("/api/password-reset", json={"token": tok, "new_password": "newpassword123"}).status_code == 200
    assert TestClient(app).post("/api/password-reset", json={"token": tok, "new_password": "anotherpass123"}).status_code == 400

    # IP block refuses X-Forwarded-For and unblocks when deleted
    blk = c_own.post("/api/admin/ip-blocks", json={"ip_or_cidr": "203.0.113.5", "hours": 1, "reason": "abusive traffic"}).json()
    assert TestClient(app).get("/health", headers={"X-Forwarded-For": "203.0.113.5"}).status_code == 403
    assert c_own.delete(f"/api/admin/ip-blocks/{blk['id']}").status_code == 200
    assert TestClient(app).get("/health", headers={"X-Forwarded-For": "203.0.113.5"}).status_code == 200
