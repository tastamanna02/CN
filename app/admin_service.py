"""Shared admin, moderation, security, settings, and reporting services."""

from datetime import datetime, timezone
import ipaddress
import json
import secrets
import threading
import time
from typing import Any

from fastapi import HTTPException

from app import audit, config, db, netstats, protocol
from app.hub import hub
from app.permissions import ADMIN_ROLES, ROLES

_START_TIME = time.time()
_rate_limit_hits: list[dict[str, Any]] = []
_rl_lock = threading.Lock()
_reauth_times: dict[str, float] = {}  # session token_hash -> monotonic timestamp
_REAUTH_TTL_SEC = 300.0  # 5 minutes

# Unlocked usernames (manual admin unlock overrides recent failed attempts until next failure)
_unlocked_at: dict[str, float] = {}


def record_rate_limit_hit(kind: str, actor: str, ip: str = "") -> None:
    with _rl_lock:
        _rate_limit_hits.append(
            {
                "kind": kind,
                "actor": actor,
                "ip_hash": audit.hash_ip(ip),
                "ts": time.time(),
            }
        )
        if len(_rate_limit_hits) > 200:
            del _rate_limit_hits[:-200]


def get_rate_limit_hits(hours: int = 24) -> list[dict[str, Any]]:
    cutoff = time.time() - hours * 3600
    with _rl_lock:
        return [h for h in reversed(_rate_limit_hits) if h["ts"] >= cutoff]


def mark_reauth(token_hash: str) -> None:
    with _rl_lock:
        _reauth_times[token_hash] = time.monotonic()


def has_recent_reauth(token_hash: str | None) -> bool:
    if not token_hash:
        return False
    with _rl_lock:
        ts = _reauth_times.get(token_hash)
    return ts is not None and (time.monotonic() - ts) <= _REAUTH_TTL_SEC


# --- System Settings ---

_DEFAULT_SETTINGS: dict[str, Any] = {
    "registration_open": True,
    "max_file_mb": 5,
    "rate_limit_per_sec": 5,
    "invite_default_hours": 24,
    "invite_max_uses": 20,
    "maintenance_mode": False,
    "maintenance_message": "",
}


def get_all_settings() -> dict[str, Any]:
    rows = db.database.fetchall("SELECT key, value FROM system_settings")
    result = dict(_DEFAULT_SETTINGS)
    for k, v_raw in rows:
        try:
            result[k] = json.loads(v_raw)
        except Exception:
            pass
    return result


def get_setting(key: str, default: Any = None) -> Any:
    row = db.database.fetchone("SELECT value FROM system_settings WHERE key = %s", (key,))
    if row is None:
        return _DEFAULT_SETTINGS.get(key, default)
    try:
        return json.loads(row[0])
    except Exception:
        return _DEFAULT_SETTINGS.get(key, default)


def update_settings(actor: dict, updates: dict[str, Any], ip: str = "") -> dict[str, Any]:
    current = get_all_settings()
    validated: dict[str, Any] = {}
    if "registration_open" in updates:
        validated["registration_open"] = bool(updates["registration_open"])
    if "max_file_mb" in updates:
        val = int(updates["max_file_mb"])
        if not (1 <= val <= 100):
            raise HTTPException(status_code=400, detail="max_file_mb must be 1..100")
        validated["max_file_mb"] = val
    if "rate_limit_per_sec" in updates:
        val = int(updates["rate_limit_per_sec"])
        if not (1 <= val <= 100):
            raise HTTPException(status_code=400, detail="rate_limit_per_sec must be 1..100")
        validated["rate_limit_per_sec"] = val
    if "invite_default_hours" in updates:
        val = int(updates["invite_default_hours"])
        if not (1 <= val <= 720):
            raise HTTPException(status_code=400, detail="invite_default_hours must be 1..720")
        validated["invite_default_hours"] = val
    if "invite_max_uses" in updates:
        val = int(updates["invite_max_uses"])
        if not (1 <= val <= 1000):
            raise HTTPException(status_code=400, detail="invite_max_uses must be 1..1000")
        validated["invite_max_uses"] = val
    if "maintenance_mode" in updates:
        validated["maintenance_mode"] = bool(updates["maintenance_mode"])
    if "maintenance_message" in updates:
        validated["maintenance_message"] = str(updates["maintenance_message"] or "")[:200]

    now = time.time()
    diff: dict[str, Any] = {}
    with db.database.transaction() as tx:
        for k, new_val in validated.items():
            old_val = current.get(k)
            if old_val != new_val:
                diff[k] = {"old": old_val, "new": new_val}
            tx.execute(
                """
                INSERT INTO system_settings (key, value, updated_by, updated_at)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_by = EXCLUDED.updated_by, updated_at = EXCLUDED.updated_at
                """,
                (k, json.dumps(new_val), actor["id"], now),
            )
        audit.record_audit_tx(
            tx,
            actor_id=actor["id"],
            actor_name=actor["username"],
            action="settings.update",
            target_type="settings",
            target_id="system",
            target_name="system_settings",
            details=diff or validated,
            ip=ip,
        )
    return get_all_settings()


# --- IP Blocks & Login Attempts ---

def is_ip_blocked(ip: str | None) -> tuple[bool, str]:
    raw = (ip or "").strip()
    if not raw or raw in ("unknown", "testclient"):
        return False, ""
    try:
        addr = ipaddress.ip_address(raw)
    except ValueError:
        return False, ""
    now = time.time()
    rows = db.database.fetchall(
        "SELECT id, ip_or_cidr, reason, expires_at FROM ip_blocks WHERE expires_at IS NULL OR expires_at > %s",
        (now,),
    )
    for _bid, spec, reason, _exp in rows:
        try:
            if "/" in spec:
                if addr in ipaddress.ip_network(spec, strict=False):
                    return True, reason
            else:
                if addr == ipaddress.ip_address(spec):
                    return True, reason
        except ValueError:
            continue
    return False, ""


def list_ip_blocks() -> list[dict[str, Any]]:
    rows = db.database.fetchall(
        """
        SELECT b.id, b.ip_or_cidr, b.reason, b.created_by, COALESCE(u.username, ''), b.expires_at, b.created_at
        FROM ip_blocks b
        LEFT JOIN users u ON u.id = b.created_by
        ORDER BY b.created_at DESC
        """
    )
    return [
        {
            "id": r[0],
            "ip_or_cidr": r[1],
            "reason": r[2],
            "created_by": r[4] or "system",
            "expires_at": r[5],
            "created_at": r[6],
        }
        for r in rows
    ]


def add_ip_block(actor: dict, ip_or_cidr: str, hours: int, reason: str, ip: str = "") -> dict[str, Any]:
    spec = ip_or_cidr.strip()
    try:
        if "/" in spec:
            ipaddress.ip_network(spec, strict=False)
        else:
            ipaddress.ip_address(spec)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid IP or CIDR address")
    if len(reason.strip()) < 5:
        raise HTTPException(status_code=400, detail="Reason must be at least 5 characters")
    now = time.time()
    expires_at = now + hours * 3600 if hours > 0 else None
    with db.database.transaction() as tx:
        bid = tx.insert_returning_id(
            "INSERT INTO ip_blocks (ip_or_cidr, reason, created_by, expires_at, created_at) VALUES (%s, %s, %s, %s, %s)",
            (spec, reason.strip(), actor["id"], expires_at, now),
        )
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], "ip_block.add", "ip_block", bid, spec,
            {"hours": hours, "reason": reason.strip()}, ip=ip,
        )
    return {"id": bid, "ip_or_cidr": spec, "reason": reason.strip(), "expires_at": expires_at, "created_at": now}


def remove_ip_block(actor: dict, block_id: int, ip: str = "") -> None:
    with db.database.transaction() as tx:
        row = tx.fetchone("SELECT ip_or_cidr FROM ip_blocks WHERE id = %s", (block_id,))
        if row is None:
            raise HTTPException(status_code=404, detail="IP block not found")
        tx.execute("DELETE FROM ip_blocks WHERE id = %s", (block_id,))
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], "ip_block.remove", "ip_block", block_id, row[0], {}, ip=ip
        )


def record_login_attempt(username_key: str, ip: str, success: bool) -> None:
    now = time.time()
    ip_h = audit.hash_ip(ip)
    with db.database.transaction() as tx:
        tx.execute(
            "INSERT INTO login_attempts (username_key, ip_hash, success, created_at) VALUES (%s, %s, %s, %s)",
            (username_key, ip_h, 1 if success else 0, now),
        )
        if success:
            stored_ip = ip if config.STORE_IP else ip_h
            tx.execute(
                "UPDATE users SET last_login_at = %s, last_login_ip = %s, failed_logins = 0 WHERE username_key = %s",
                (now, stored_ip, username_key),
            )
        else:
            tx.execute(
                "UPDATE users SET failed_logins = failed_logins + 1 WHERE username_key = %s",
                (username_key,),
            )


def is_username_autolocked(username_key: str) -> bool:
    cutoff = max(time.time() - 900.0, _unlocked_at.get(username_key, 0.0))
    row = db.database.fetchone(
        "SELECT COUNT(*) FROM login_attempts WHERE username_key = %s AND success = 0 AND created_at >= %s",
        (username_key, cutoff),
    )
    return bool(row and row[0] >= 10)


def unlock_username(actor: dict, username: str, ip: str = "") -> None:
    ukey = db._canonical_key(username)
    _unlocked_at[ukey] = time.time()
    with db.database.transaction() as tx:
        tx.execute("UPDATE users SET failed_logins = 0 WHERE username_key = %s", (ukey,))
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], "security.unlock", "user", ukey, ukey, {}, ip=ip
        )


def check_and_refresh_user_status(user: dict) -> tuple[bool, str]:
    """Check status ('active'|'suspended'|'banned'|'deleted'), auto-unsuspending if expired."""
    status = user.get("status", "active")
    if status == "deleted":
        return False, "This account has been deleted"
    if status == "banned" or db.is_banned(user["username"]):
        return False, "This account is banned"
    if status == "suspended":
        until = user.get("suspended_until")
        if until is not None and time.time() >= float(until):
            db.database.execute(
                "UPDATE users SET status = 'active', suspended_until = NULL WHERE id = %s",
                (user["id"],),
            )
            user["status"] = "active"
            user["suspended_until"] = None
            return True, ""
        dt = datetime.fromtimestamp(float(until or time.time()), tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        return False, f"This account is suspended until {dt}"
    return True, ""


# --- User Management & Safety Rails ---

def _count_active_owners() -> int:
    row = db.database.fetchone("SELECT COUNT(*) FROM users WHERE role = 'owner' AND status != 'deleted'")
    return int(row[0]) if row else 0


def _disconnect_and_revoke(user_id: int, username: str, reason_msg: str, event_type: str = "kicked") -> None:
    db.database.execute("DELETE FROM sessions WHERE user_id = %s", (user_id,))
    hub.kick_user(username, reason=reason_msg, broadcast_text=f"{username} disconnected")


def suspend_user(actor: dict, target_id: int, hours: int, reason: str, ip: str = "") -> dict[str, Any]:
    if len(reason.strip()) < 5:
        raise HTTPException(status_code=400, detail="Reason must be at least 5 characters")
    if actor.get("role") == "moderator" and hours > 168:
        raise HTTPException(status_code=403, detail="Moderators can suspend for at most 7 days (168 hours)")
    if not (1 <= hours <= 8760):
        raise HTTPException(status_code=400, detail="Suspension hours must be between 1 and 8760")
    target = db.get_user_by_id(target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")
    if target["id"] == actor["id"]:
        raise HTTPException(status_code=400, detail="Cannot suspend yourself")
    if target["role"] == "owner" and _count_active_owners() <= 1:
        raise HTTPException(status_code=400, detail="Cannot suspend the last owner")

    until = time.time() + hours * 3600
    with db.database.transaction() as tx:
        tx.execute(
            "UPDATE users SET status = 'suspended', suspended_until = %s WHERE id = %s",
            (until, target_id),
        )
        tx.execute("DELETE FROM sessions WHERE user_id = %s", (target_id,))
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], "user.suspend", "user", target_id, target["username"],
            {"hours": hours, "suspended_until": until, "reason": reason.strip()}, ip=ip,
        )
    _disconnect_and_revoke(target_id, target["username"], f"Account suspended: {reason.strip()}")
    return {"ok": True, "status": "suspended", "suspended_until": until}


def unsuspend_user(actor: dict, target_id: int, reason: str = "Manual unsuspend", ip: str = "") -> dict[str, Any]:
    target = db.get_user_by_id(target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")
    with db.database.transaction() as tx:
        tx.execute(
            "UPDATE users SET status = 'active', suspended_until = NULL WHERE id = %s",
            (target_id,),
        )
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], "user.unsuspend", "user", target_id, target["username"],
            {"reason": reason.strip()}, ip=ip,
        )
    return {"ok": True, "status": "active"}


def ban_user(actor: dict, target_id: int, reason: str, ip: str = "") -> dict[str, Any]:
    if len(reason.strip()) < 5:
        raise HTTPException(status_code=400, detail="Reason must be at least 5 characters")
    target = db.get_user_by_id(target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")
    if target["id"] == actor["id"]:
        raise HTTPException(status_code=400, detail="Cannot ban yourself")
    if target["role"] == "owner" and _count_active_owners() <= 1:
        raise HTTPException(status_code=400, detail="Cannot ban the last owner")

    ukey = db._canonical_key(target["username"])
    now = time.time()
    with db.database.transaction() as tx:
        tx.execute(
            "UPDATE users SET status = 'banned', suspended_until = NULL WHERE id = %s",
            (target_id,),
        )
        tx.execute(
            "INSERT INTO bans (name, banned_at) VALUES (%s, %s) ON CONFLICT (name) DO UPDATE SET banned_at = EXCLUDED.banned_at",
            (ukey, now),
        )
        tx.execute("DELETE FROM sessions WHERE user_id = %s", (target_id,))
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], "user.ban", "user", target_id, target["username"],
            {"reason": reason.strip()}, ip=ip,
        )
    _disconnect_and_revoke(target_id, target["username"], f"You were banned: {reason.strip()}")
    return {"ok": True, "status": "banned"}


def unban_user(actor: dict, target_id: int, reason: str = "Unbanned by admin", ip: str = "") -> dict[str, Any]:
    target = db.get_user_by_id(target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")
    ukey = db._canonical_key(target["username"])
    with db.database.transaction() as tx:
        tx.execute(
            "UPDATE users SET status = 'active', suspended_until = NULL WHERE id = %s",
            (target_id,),
        )
        tx.execute("DELETE FROM bans WHERE name = %s", (ukey,))
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], "user.unban", "user", target_id, target["username"],
            {"reason": reason.strip()}, ip=ip,
        )
    return {"ok": True, "status": "active"}


def force_logout_user(actor: dict, target_id: int, ip: str = "") -> dict[str, Any]:
    target = db.get_user_by_id(target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")
    with db.database.transaction() as tx:
        tx.execute("DELETE FROM sessions WHERE user_id = %s", (target_id,))
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], "user.force_logout", "user", target_id, target["username"], {}, ip=ip
        )
    hub.disconnect_user(target["username"], reason="force_logout")
    return {"ok": True}


def change_user_role(actor: dict, target_id: int, new_role: str, ip: str = "") -> dict[str, Any]:
    if new_role not in ROLES:
        raise HTTPException(status_code=400, detail="Invalid role")
    target = db.get_user_by_id(target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")
    if target["id"] == actor["id"]:
        raise HTTPException(status_code=400, detail="Cannot change your own role")
    if target["role"] == "owner" and new_role != "owner" and _count_active_owners() <= 1:
        raise HTTPException(status_code=400, detail="Cannot demote the last owner")

    with db.database.transaction() as tx:
        tx.execute("UPDATE users SET role = %s WHERE id = %s", (new_role, target_id))
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], "user.role", "user", target_id, target["username"],
            {"old_role": target["role"], "new_role": new_role}, ip=ip,
        )
    return {"ok": True, "role": new_role}


def soft_delete_user(actor: dict, target_id: int, reason: str, ip: str = "") -> dict[str, Any]:
    if len(reason.strip()) < 5:
        raise HTTPException(status_code=400, detail="Reason must be at least 5 characters")
    target = db.get_user_by_id(target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")
    if target["id"] == actor["id"]:
        raise HTTPException(status_code=400, detail="Cannot delete yourself")
    if target["role"] == "owner" and _count_active_owners() <= 1:
        raise HTTPException(status_code=400, detail="Cannot delete the last owner")

    anon = f"deleted_{target_id}"
    with db.database.transaction() as tx:
        tx.execute(
            "UPDATE users SET username = %s, username_key = %s, display_name = 'Deleted user', status = 'deleted', suspended_until = NULL WHERE id = %s",
            (anon, anon, target_id),
        )
        tx.execute("UPDATE messages SET sender = 'Deleted user' WHERE LOWER(sender) = LOWER(%s)", (target["username"],))
        tx.execute("DELETE FROM sessions WHERE user_id = %s", (target_id,))
        tx.execute("DELETE FROM contacts WHERE user_id = %s OR contact_id = %s", (target_id, target_id))
        tx.execute("DELETE FROM contact_requests WHERE from_user = %s OR to_user = %s", (target_id, target_id))
        tx.execute("DELETE FROM room_members WHERE user_id = %s", (target_id,))
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], "user.delete", "user", target_id, target["username"],
            {"reason": reason.strip(), "anonymized_to": anon}, ip=ip,
        )
    hub.disconnect_user(target["username"], reason="account_deleted")
    return {"ok": True}


def create_password_reset_link(actor: dict, target_id: int, ip: str = "") -> dict[str, Any]:
    from app import auth as auth_mod

    target = db.get_user_by_id(target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")
    raw_token = secrets.token_urlsafe(32)
    thash = auth_mod.hash_token(raw_token)
    expires_at = time.time() + 1800.0  # 30 minutes
    with db.database.transaction() as tx:
        tx.execute(
            "INSERT INTO password_resets (token_hash, user_id, expires_at, used_at, created_by) VALUES (%s, %s, %s, NULL, %s)",
            (thash, target_id, expires_at, actor["id"]),
        )
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], "user.reset_password_link", "user", target_id, target["username"],
            {"expires_at": expires_at}, ip=ip,
        )
    return {"link": f"/reset-password?token={raw_token}", "token": raw_token, "expires_at": expires_at}


def consume_password_reset(token: str, new_password: str) -> None:
    from app import auth as auth_mod

    pwd = auth_mod.validate_password(new_password)
    thash = auth_mod.hash_token(token.strip())
    now = time.time()
    with db.database.transaction() as tx:
        row = tx.fetchone(
            "SELECT user_id, expires_at, used_at FROM password_resets WHERE token_hash = %s",
            (thash,),
        )
        if row is None or row[2] is not None or float(row[1]) <= now:
            raise HTTPException(status_code=400, detail="Invalid or expired password reset link")
        user_id = row[0]
        pw_hash = auth_mod.hash_password(pwd)
        tx.execute("UPDATE users SET password_hash = %s WHERE id = %s", (pw_hash, user_id))
        tx.execute("UPDATE password_resets SET used_at = %s WHERE token_hash = %s", (now, thash))
        tx.execute("DELETE FROM sessions WHERE user_id = %s", (user_id,))


# --- Overview, Users Query, Reports, Groups, Announcements ---

def get_overview() -> dict[str, Any]:
    now = time.time()
    day_ago = now - 86400
    week_ago = now - 7 * 86400
    total_users = db.database.fetchone("SELECT COUNT(*) FROM users WHERE status != 'deleted'")[0]
    active_today = db.database.fetchone("SELECT COUNT(*) FROM users WHERE last_login_at >= %s", (day_ago,))[0]
    new_7d = db.database.fetchone("SELECT COUNT(*) FROM users WHERE created_at >= %s", (week_ago,))[0]
    groups_count = db.database.fetchone("SELECT COUNT(*) FROM rooms")[0]
    msgs_count = db.database.fetchone("SELECT COUNT(*) FROM messages")[0]
    open_reports = db.database.fetchone("SELECT COUNT(*) FROM reports WHERE status IN ('open', 'in_review')")[0]
    snap = hub.stats_snapshot()

    # 7-day series
    users_series = []
    msgs_series = []
    conn_series = []
    for days_back in range(6, -1, -1):
        day_start = now - (days_back + 1) * 86400
        day_end = now - days_back * 86400
        label = datetime.fromtimestamp(day_end, tz=timezone.utc).strftime("%m-%d")
        uc = db.database.fetchone("SELECT COUNT(*) FROM users WHERE created_at >= %s AND created_at < %s", (day_start, day_end))[0]
        mc = db.database.fetchone("SELECT COUNT(*) FROM messages WHERE ts >= %s AND ts < %s", (day_start, day_end))[0]
        users_series.append({"label": label, "value": int(uc)})
        msgs_series.append({"label": label, "value": int(mc)})
        conn_series.append({"label": label, "value": snap["total_connections"] if days_back == 0 else max(0, int(uc))})

    return {
        "total_users": int(total_users),
        "active_today": int(active_today),
        "new_7d": int(new_7d),
        "online_now": snap["total_connections"],
        "groups_count": int(groups_count),
        "messages_count": int(msgs_count),
        "files_count": 0,
        "open_reports": int(open_reports),
        "bytes_in": snap["total_bytes_in"],
        "bytes_out": snap["total_bytes_out"],
        "avg_latency_ms": snap["avg_latency_ms"],
        "series": {
            "new_users_7d": users_series,
            "messages_7d": msgs_series,
            "peak_connections_7d": conn_series,
        },
        "recent_actions": audit.query_audit(page=1, page_size=10)["entries"],
    }


def list_users(q: str = "", status: str = "", role: str = "", page: int = 1, sort: str = "created_desc") -> dict[str, Any]:
    clauses = ["1=1"]
    params: list[Any] = []
    if q.strip():
        clauses.append("(LOWER(u.username) LIKE LOWER(%s) OR LOWER(u.display_name) LIKE LOWER(%s))")
        params.extend([f"%{q.strip()}%", f"%{q.strip()}%"])
    if status.strip():
        clauses.append("u.status = %s")
        params.append(status.strip())
    if role.strip():
        clauses.append("u.role = %s")
        params.append(role.strip())

    order_map = {
        "created_desc": "u.created_at DESC",
        "created_asc": "u.created_at ASC",
        "username": "LOWER(u.username) ASC",
        "last_login": "COALESCE(u.last_login_at, 0) DESC",
    }
    order_sql = order_map.get(sort, "u.created_at DESC")
    where = " AND ".join(clauses)
    total = int(db.database.fetchone(f"SELECT COUNT(*) FROM users u WHERE {where}", tuple(params))[0])
    page_size = 25
    offset = max(0, (page - 1) * page_size)
    rows = db.database.fetchall(
        f"""
        SELECT u.id, u.username, u.display_name, u.role, u.status, u.suspended_until,
               u.last_login_at, u.created_at,
               (SELECT COUNT(*) FROM reports r WHERE r.target_user_id = u.id) AS report_count
        FROM users u
        WHERE {where}
        ORDER BY {order_sql}
        LIMIT %s OFFSET %s
        """,
        tuple(params + [page_size, offset]),
    )
    return {
        "users": [
            {
                "id": r[0],
                "username": r[1],
                "display_name": r[2],
                "role": r[3],
                "status": r[4],
                "suspended_until": r[5],
                "last_login_at": r[6],
                "created_at": r[7],
                "report_count": int(r[8]),
                "online": hub.nickname_taken(r[1]),
            }
            for r in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def get_user_detail(user_id: int) -> dict[str, Any]:
    row = db.database.fetchone(
        """
        SELECT id, username, display_name, role, status, suspended_until, last_login_at, failed_logins, created_at, find_mode
        FROM users WHERE id = %s
        """,
        (user_id,),
    )
    if row is None:
        raise HTTPException(status_code=404, detail="User not found")
    contacts_count = db.database.fetchone("SELECT COUNT(*) FROM contacts WHERE user_id = %s", (user_id,))[0]
    groups_count = db.database.fetchone("SELECT COUNT(*) FROM room_members WHERE user_id = %s", (user_id,))[0]
    msgs_count = db.database.fetchone("SELECT COUNT(*) FROM messages WHERE LOWER(sender) = LOWER(%s)", (row[1],))[0]
    reports_against = db.database.fetchone("SELECT COUNT(*) FROM reports WHERE target_user_id = %s", (user_id,))[0]
    reports_by = db.database.fetchone("SELECT COUNT(*) FROM reports WHERE reporter_id = %s", (user_id,))[0]
    sessions_count = db.database.fetchone("SELECT COUNT(*) FROM sessions WHERE user_id = %s AND expires_at > %s", (user_id, time.time()))[0]
    recent_audit = audit.query_audit(target=row[1], page=1, page_size=10)["entries"]
    return {
        "id": row[0],
        "username": row[1],
        "display_name": row[2],
        "role": row[3],
        "status": row[4],
        "suspended_until": row[5],
        "last_login_at": row[6],
        "failed_logins": int(row[7] or 0),
        "created_at": row[8],
        "find_mode": row[9],
        "online": hub.nickname_taken(row[1]),
        "counts": {
            "contacts": int(contacts_count),
            "groups": int(groups_count),
            "messages": int(msgs_count),
            "reports_against": int(reports_against),
            "reports_by": int(reports_by),
            "sessions": int(sessions_count),
        },
        "recent_audit": recent_audit,
    }


# --- Reports & Moderation ---

VALID_REPORT_REASONS = ("spam", "harassment", "inappropriate", "impersonation", "other")


def submit_report(
    reporter: dict,
    kind: str,
    reason: str,
    note: str = "",
    target_username: str | None = None,
    target_room_id: int | None = None,
    message_id: int | None = None,
) -> dict[str, Any]:
    if kind not in ("message", "user", "group"):
        raise HTTPException(status_code=400, detail="Invalid report kind")
    if reason not in VALID_REPORT_REASONS:
        raise HTTPException(status_code=400, detail="Invalid report reason")

    now = time.time()
    # Rate limit 5 reports per hour per user
    hr_row = db.database.fetchone(
        "SELECT COUNT(*) FROM reports WHERE reporter_id = %s AND created_at >= %s",
        (reporter["id"], now - 3600.0),
    )
    if hr_row and hr_row[0] >= 5:
        raise HTTPException(status_code=429, detail="Report limit reached (5 per hour). Please wait.")

    target_user_id: int | None = None
    snapshot_text: str | None = None
    snapshot_sender: str | None = None
    snapshot_at: float | None = None

    if kind == "message":
        if not message_id:
            raise HTTPException(status_code=400, detail="message_id required")
        msg = db.get_message_by_id(int(message_id))
        if msg is None:
            raise HTTPException(status_code=404, detail="Message not found")
        # Verify reporter has access to that conversation
        if msg["room"].startswith("dm:"):
            parts = msg["room"].split(":")
            if reporter["username"].lower() not in [p.lower() for p in parts[1:]]:
                raise HTTPException(status_code=403, detail="Not authorized to report this message")
        else:
            room = db.get_room_by_name(msg["room"])
            if room is None or db.get_room_member_role(room["id"], reporter["id"]) is None:
                raise HTTPException(status_code=403, detail="Not authorized to report this message")
            target_room_id = room["id"]
        tu = db.get_user_by_username(msg["sender"])
        target_user_id = tu["id"] if tu else None
        snapshot_text = msg["text"]
        snapshot_sender = msg["sender"]
        snapshot_at = msg["ts"]
    elif kind == "user":
        if not target_username:
            raise HTTPException(status_code=400, detail="target_username required")
        tu = db.get_user_by_username(target_username)
        if tu is None:
            raise HTTPException(status_code=404, detail="User not found")
        target_user_id = tu["id"]
    elif kind == "group":
        if not target_room_id:
            raise HTTPException(status_code=400, detail="target_room_id required")
        room = db.get_room_by_id(int(target_room_id))
        if room is None:
            raise HTTPException(status_code=404, detail="Group not found")

    # 1 open report per reporter + target + kind per 24h
    dup_row = db.database.fetchone(
        """
        SELECT id FROM reports
        WHERE reporter_id = %s AND kind = %s AND status = 'open' AND created_at >= %s
          AND COALESCE(target_user_id, 0) = %s AND COALESCE(target_room_id, 0) = %s
        LIMIT 1
        """,
        (reporter["id"], kind, now - 86400.0, target_user_id or 0, target_room_id or 0),
    )
    if dup_row:
        raise HTTPException(status_code=409, detail="You already have an open report for this target in the last 24 hours.")

    rid = db.database.insert_returning_id(
        """
        INSERT INTO reports (reporter_id, target_user_id, target_room_id, kind, reason, note, snapshot_text, snapshot_sender, snapshot_at, status, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'open', %s)
        """,
        (reporter["id"], target_user_id, target_room_id, kind, reason, note.strip()[:500], snapshot_text, snapshot_sender, snapshot_at, now),
    )
    return {
        "id": rid,
        "message": "Thanks. A moderator will review it. Only this message is shared with them.",
    }


def list_reports(status: str = "") -> list[dict[str, Any]]:
    clause = "WHERE r.status = %s" if status.strip() else ""
    params = (status.strip(),) if status.strip() else ()
    rows = db.database.fetchall(
        f"""
        SELECT r.id, r.reporter_id, COALESCE(rep.username, ''), r.target_user_id, COALESCE(tu.username, ''),
               r.target_room_id, COALESCE(rm.name, ''), r.kind, r.reason, r.note,
               r.snapshot_text, r.snapshot_sender, r.snapshot_at, r.status,
               r.handled_by, r.handled_at, r.resolution, r.created_at
        FROM reports r
        LEFT JOIN users rep ON rep.id = r.reporter_id
        LEFT JOIN users tu ON tu.id = r.target_user_id
        LEFT JOIN rooms rm ON rm.id = r.target_room_id
        {clause}
        ORDER BY r.created_at DESC
        """,
        params,
    )
    return [
        {
            "id": r[0],
            "reporter_id": r[1],
            "reporter_username": r[2],
            "target_user_id": r[3],
            "target_username": r[4],
            "target_room_id": r[5],
            "target_room_name": r[6],
            "kind": r[7],
            "reason": r[8],
            "note": r[9],
            "snapshot_text": r[10],
            "snapshot_sender": r[11],
            "snapshot_at": r[12],
            "status": r[13],
            "handled_by": r[14],
            "handled_at": r[15],
            "resolution": r[16],
            "created_at": r[17],
        }
        for r in rows
    ]


def resolve_report(
    actor: dict, report_id: int, action: str, resolution: str, hours: int = 24, ip: str = ""
) -> dict[str, Any]:
    if action not in ("dismiss", "warn", "suspend", "ban"):
        raise HTTPException(status_code=400, detail="Invalid resolution action")
    if len(resolution.strip()) < 5:
        raise HTTPException(status_code=400, detail="Resolution note must be at least 5 characters")

    row = db.database.fetchone(
        "SELECT id, target_user_id, target_room_id, kind, status FROM reports WHERE id = %s",
        (report_id,),
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Report not found")
    target_user_id = row[1]

    if action == "suspend" and target_user_id:
        suspend_user(actor, target_user_id, hours=hours, reason=resolution, ip=ip)
    elif action == "ban" and target_user_id:
        ban_user(actor, target_user_id, reason=resolution, ip=ip)
    elif action == "warn" and target_user_id:
        tu = db.get_user_by_id(target_user_id)
        if tu:
            hub.send_to(
                tu["username"],
                protocol.build("warning", text=f"A moderator warned you: {resolution.strip()}", reason=resolution.strip()),
            )

    new_status = "dismissed" if action == "dismiss" else "resolved"
    now = time.time()
    with db.database.transaction() as tx:
        tx.execute(
            "UPDATE reports SET status = %s, handled_by = %s, handled_at = %s, resolution = %s WHERE id = %s",
            (new_status, actor["id"], now, resolution.strip(), report_id),
        )
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], f"report.{action}", "report", report_id, f"report#{report_id}",
            {"action": action, "resolution": resolution.strip(), "target_user_id": target_user_id}, ip=ip,
        )
    return {"ok": True, "status": new_status}


# --- Groups (metadata only, NO messages) ---

def list_groups_admin(q: str = "") -> list[dict[str, Any]]:
    clause = "WHERE LOWER(r.name) LIKE LOWER(%s)" if q.strip() else ""
    params = (f"%{q.strip()}%",) if q.strip() else ()
    rows = db.database.fetchall(
        f"""
        SELECT r.id, r.name, r.owner_id, COALESCE(u.username, ''), r.visibility, r.created_at,
               (SELECT COUNT(*) FROM room_members WHERE room_id = r.id) AS member_count,
               (SELECT COUNT(*) FROM messages WHERE LOWER(room) = LOWER(r.name)) AS msg_count
        FROM rooms r
        LEFT JOIN users u ON u.id = r.owner_id
        {clause}
        ORDER BY r.created_at DESC
        """,
        params,
    )
    return [
        {
            "id": r[0],
            "name": r[1],
            "owner_id": r[2],
            "owner_username": r[3],
            "visibility": r[4],
            "created_at": r[5],
            "member_count": int(r[6]),
            "message_count": int(r[7]),
        }
        for r in rows
    ]


def get_group_detail_admin(room_id: int) -> dict[str, Any]:
    room = db.get_room_by_id(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Group not found")
    members = db.get_room_members(room_id)
    msg_count = db.database.fetchone("SELECT COUNT(*) FROM messages WHERE LOWER(room) = LOWER(%s)", (room["name"],))[0]
    active_invites = db.database.fetchone(
        "SELECT COUNT(*) FROM invites WHERE kind = 'room' AND target_id = %s AND revoked = 0 AND expires_at > %s",
        (room_id, time.time()),
    )[0]
    return {
        "id": room["id"],
        "name": room["name"],
        "owner_id": room["owner_id"],
        "visibility": room["visibility"],
        "description": room["description"],
        "created_at": room["created_at"],
        "member_count": len(members),
        "message_count": int(msg_count),
        "active_invites": int(active_invites),
        "members": members,
    }


def close_group_admin(actor: dict, room_id: int, reason: str, ip: str = "") -> dict[str, Any]:
    if len(reason.strip()) < 5:
        raise HTTPException(status_code=400, detail="Reason must be at least 5 characters")
    room = db.get_room_by_id(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Group not found")
    members = db.get_room_members(room_id)
    with db.database.transaction() as tx:
        tx.execute("DELETE FROM invites WHERE kind = 'room' AND target_id = %s", (room_id,))
        tx.execute("DELETE FROM room_members WHERE room_id = %s", (room_id,))
        tx.execute("DELETE FROM rooms WHERE id = %s", (room_id,))
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], "group.close", "group", room_id, room["name"],
            {"reason": reason.strip()}, ip=ip,
        )
    for m in members:
        hub.send_to(m["username"], protocol.build("room_removed", room_id=room_id, room=room["name"], reason=reason.strip()))
    return {"ok": True}


def transfer_group_admin(actor: dict, room_id: int, new_owner_username: str, ip: str = "") -> dict[str, Any]:
    room = db.get_room_by_id(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Group not found")
    target = db.get_user_by_username(new_owner_username.strip())
    if target is None or db.get_room_member_role(room_id, target["id"]) is None:
        raise HTTPException(status_code=404, detail="Target must be a current group member")
    with db.database.transaction() as tx:
        if room["owner_id"]:
            tx.execute("UPDATE room_members SET role = 'member' WHERE room_id = %s AND user_id = %s", (room_id, room["owner_id"]))
        tx.execute("UPDATE rooms SET owner_id = %s WHERE id = %s", (target["id"], room_id))
        tx.execute("UPDATE room_members SET role = 'owner' WHERE room_id = %s AND user_id = %s", (room_id, target["id"]))
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], "group.transfer", "group", room_id, room["name"],
            {"new_owner": target["username"]}, ip=ip,
        )
    return {"ok": True}


# --- Announcements ---

def list_announcements(active_only: bool = False) -> list[dict[str, Any]]:
    now = time.time()
    clause = "WHERE a.starts_at <= %s AND (a.ends_at IS NULL OR a.ends_at > %s)" if active_only else ""
    params = (now, now) if active_only else ()
    rows = db.database.fetchall(
        f"""
        SELECT a.id, a.author_id, COALESCE(u.username, 'system'), a.text, a.level, a.starts_at, a.ends_at, a.created_at
        FROM announcements a
        LEFT JOIN users u ON u.id = a.author_id
        {clause}
        ORDER BY a.created_at DESC
        """,
        params,
    )
    return [
        {
            "id": r[0],
            "author": r[2],
            "text": r[3],
            "level": r[4],
            "starts_at": r[5],
            "ends_at": r[6],
            "created_at": r[7],
        }
        for r in rows
    ]


def create_announcement(
    actor: dict, text: str, level: str = "info", starts_at: float | None = None, ends_at: float | None = None, ip: str = ""
) -> dict[str, Any]:
    if level not in ("info", "warning", "maintenance"):
        raise HTTPException(status_code=400, detail="Invalid announcement level")
    cleaned = text.strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="Announcement text required")
    now = time.time()
    start = float(starts_at) if starts_at is not None else now
    end = float(ends_at) if ends_at is not None else None
    with db.database.transaction() as tx:
        aid = tx.insert_returning_id(
            "INSERT INTO announcements (author_id, text, level, starts_at, ends_at, created_at) VALUES (%s, %s, %s, %s, %s, %s)",
            (actor["id"], cleaned, level, start, end, now),
        )
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], "announcement.create", "announcement", aid, level,
            {"text_len": len(cleaned), "level": level}, ip=ip,
        )
    ann = {"id": aid, "author": actor["username"], "text": cleaned, "level": level, "starts_at": start, "ends_at": end, "created_at": now}
    if start <= now and (end is None or end > now):
        hub.broadcast_all(protocol.build("announcement", id=aid, text=cleaned, level=level, starts_at=start, ends_at=end))
    return ann


def delete_announcement(actor: dict, ann_id: int, ip: str = "") -> None:
    with db.database.transaction() as tx:
        row = tx.fetchone("SELECT id, level FROM announcements WHERE id = %s", (ann_id,))
        if row is None:
            raise HTTPException(status_code=404, detail="Announcement not found")
        tx.execute("DELETE FROM announcements WHERE id = %s", (ann_id,))
        audit.record_audit_tx(
            tx, actor["id"], actor["username"], "announcement.delete", "announcement", ann_id, row[1], {}, ip=ip
        )


def get_health_details() -> dict[str, Any]:
    t0 = time.monotonic()
    ok = db.health_check()
    db_ms = round((time.monotonic() - t0) * 1000.0, 2)
    last_mig = db.database.fetchone("SELECT MAX(version) FROM schema_migrations")
    return {
        "status": "ok" if ok else "degraded",
        "db_backend": db.backend_name(),
        "db_latency_ms": db_ms,
        "uptime_sec": round(time.time() - _START_TIME, 1),
        "threads": threading.active_count(),
        "tcp_enabled": config.ENABLE_TCP,
        "tcp_port": config.TCP_PORT,
        "last_migration": int(last_mig[0]) if last_mig and last_mig[0] else 0,
        "app_version": "2.0.0",
    }
