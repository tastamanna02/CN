"""FastAPI router for Admin Panel APIs, /ws/admin-events, and user-facing reports/announcements/reset."""

import asyncio
import json
import time
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from app import admin_service, audit, auth, db, netstats, permissions, protocol
from app.auth import SESSION_COOKIE_NAME, AuthError
from app.hub import hub

router = APIRouter()


def _client_ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for", "").strip()
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _require_admin(request: Request, perm: str) -> dict[str, Any]:
    """Re-fetch user from DB on every request, enforce permission and 60/min admin rate limit."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    sess_user = auth.get_user_from_token(token)
    if sess_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    fresh = db.get_user_by_id(sess_user["id"])
    ok_status, status_msg = admin_service.check_and_refresh_user_status(fresh or {})
    if fresh is None or not ok_status:
        raise HTTPException(status_code=403, detail=status_msg or "Account inactive")
    permissions.require_permission(fresh, perm)
    try:
        auth.check_ip_rate_limit(str(fresh["id"]), "admin_api", limit=60, window_sec=60.0)
    except AuthError as exc:
        admin_service.record_rate_limit_hit("admin_api", fresh["username"], _client_ip(request))
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    return fresh


def _require_reauth(request: Request, reason: str | None = None, require_reason: bool = True) -> None:
    if require_reason and (not reason or len(reason.strip()) < 5):
        raise HTTPException(status_code=400, detail="Reason must be at least 5 characters")
    token = request.cookies.get(SESSION_COOKIE_NAME)
    thash = auth.hash_token(token) if token else None
    if not admin_service.has_recent_reauth(thash):
        raise HTTPException(status_code=403, detail="Fresh password re-authentication required (valid 5 min)")


class ReauthBody(BaseModel):
    password: str


class ReasonBody(BaseModel):
    reason: str = ""


class SuspendBody(BaseModel):
    hours: int = 24
    reason: str = ""


class RoleBody(BaseModel):
    role: str


class ResolveReportBody(BaseModel):
    action: str
    reason: str = ""
    hours: int = 24


class TransferBody(BaseModel):
    new_owner: str


class IpBlockBody(BaseModel):
    ip_or_cidr: str
    hours: int = 24
    reason: str = ""


class AnnouncementBody(BaseModel):
    text: str
    level: str = "info"
    starts_at: float | None = None
    ends_at: float | None = None


class UnlockBody(BaseModel):
    username: str


class UserReportBody(BaseModel):
    kind: str
    reason: str
    note: str = ""
    target_username: str | None = None
    target_room_id: int | None = None
    message_id: int | None = None


class PasswordResetConsumeBody(BaseModel):
    token: str
    new_password: str


# --- User-facing moderation/announcement/reset endpoints ---

@router.post("/api/reports")
async def api_submit_report(body: UserReportBody, request: Request) -> dict:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    user = auth.get_user_from_token(token)
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return admin_service.submit_report(
        reporter=user,
        kind=body.kind,
        reason=body.reason,
        note=body.note,
        target_username=body.target_username,
        target_room_id=body.target_room_id,
        message_id=body.message_id,
    )


@router.get("/api/announcements/active")
async def api_active_announcements() -> dict:
    return {
        "announcements": admin_service.list_announcements(active_only=True),
        "maintenance_mode": bool(admin_service.get_setting("maintenance_mode", False)),
        "maintenance_message": str(admin_service.get_setting("maintenance_message", "") or ""),
    }


@router.post("/api/password-reset")
async def api_consume_password_reset(body: PasswordResetConsumeBody) -> dict:
    try:
        admin_service.consume_password_reset(body.token, body.new_password)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    return {"ok": True}


# --- Admin API (/api/admin/*) ---

@router.post("/api/admin/reauth")
async def api_admin_reauth(body: ReauthBody, request: Request) -> dict:
    actor = _require_admin(request, "admin.panel")
    full = db.get_user_by_username(actor["username"])
    if full is None or not auth.verify_password(body.password, full["password_hash"]):
        raise HTTPException(status_code=401, detail="Wrong password")
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        admin_service.mark_reauth(auth.hash_token(token))
    return {"ok": True, "ttl_sec": 300}


@router.get("/api/admin/overview")
async def api_admin_overview(request: Request) -> dict:
    _require_admin(request, "overview.view")
    return admin_service.get_overview()


@router.get("/api/admin/users")
async def api_admin_users(
    request: Request, q: str = "", status: str = "", role: str = "", page: int = 1, sort: str = "created_desc"
) -> dict:
    _require_admin(request, "users.view")
    return admin_service.list_users(q=q, status=status, role=role, page=page, sort=sort)


@router.get("/api/admin/users/{user_id}")
async def api_admin_user_detail(user_id: int, request: Request) -> dict:
    _require_admin(request, "users.view")
    return admin_service.get_user_detail(user_id)


@router.post("/api/admin/users/{user_id}/suspend")
async def api_admin_suspend(user_id: int, body: SuspendBody, request: Request) -> dict:
    actor = _require_admin(request, "users.suspend")
    _require_reauth(request, body.reason)
    return admin_service.suspend_user(actor, user_id, body.hours, body.reason, ip=_client_ip(request))


@router.post("/api/admin/users/{user_id}/unsuspend")
async def api_admin_unsuspend(user_id: int, request: Request) -> dict:
    actor = _require_admin(request, "users.suspend")
    return admin_service.unsuspend_user(actor, user_id, ip=_client_ip(request))


@router.post("/api/admin/users/{user_id}/ban")
async def api_admin_ban(user_id: int, body: ReasonBody, request: Request) -> dict:
    actor = _require_admin(request, "users.ban")
    _require_reauth(request, body.reason)
    return admin_service.ban_user(actor, user_id, body.reason, ip=_client_ip(request))


@router.post("/api/admin/users/{user_id}/unban")
async def api_admin_unban(user_id: int, request: Request) -> dict:
    actor = _require_admin(request, "users.unban")
    return admin_service.unban_user(actor, user_id, ip=_client_ip(request))


@router.post("/api/admin/users/{user_id}/force-logout")
async def api_admin_force_logout(user_id: int, request: Request) -> dict:
    actor = _require_admin(request, "users.force_logout")
    return admin_service.force_logout_user(actor, user_id, ip=_client_ip(request))


@router.post("/api/admin/users/{user_id}/reset-password-link")
async def api_admin_reset_password_link(user_id: int, request: Request) -> dict:
    actor = _require_admin(request, "users.reset_password")
    return admin_service.create_password_reset_link(actor, user_id, ip=_client_ip(request))


@router.post("/api/admin/users/{user_id}/role")
async def api_admin_change_role(user_id: int, body: RoleBody, request: Request) -> dict:
    actor = _require_admin(request, "users.role")
    _require_reauth(request, require_reason=False)
    return admin_service.change_user_role(actor, user_id, body.role, ip=_client_ip(request))


@router.delete("/api/admin/users/{user_id}")
async def api_admin_delete_user(user_id: int, body: ReasonBody, request: Request) -> dict:
    actor = _require_admin(request, "users.delete")
    _require_reauth(request, body.reason)
    return admin_service.soft_delete_user(actor, user_id, body.reason, ip=_client_ip(request))


@router.get("/api/admin/reports")
async def api_admin_reports(request: Request, status: str = "") -> dict:
    _require_admin(request, "reports.view")
    return {"reports": admin_service.list_reports(status=status)}


@router.get("/api/admin/reports/{report_id}")
async def api_admin_report_detail(report_id: int, request: Request) -> dict:
    _require_admin(request, "reports.view")
    reports = [r for r in admin_service.list_reports() if r["id"] == report_id]
    if not reports:
        raise HTTPException(status_code=404, detail="Report not found")
    return reports[0]


@router.post("/api/admin/reports/{report_id}/resolve")
async def api_admin_resolve_report(report_id: int, body: ResolveReportBody, request: Request) -> dict:
    perm = "reports.resolve_ban" if body.action == "ban" else "reports.resolve_mod"
    actor = _require_admin(request, perm)
    if body.action in ("suspend", "ban"):
        _require_reauth(request, body.reason)
    return admin_service.resolve_report(actor, report_id, body.action, body.reason, hours=body.hours, ip=_client_ip(request))


@router.get("/api/admin/groups")
async def api_admin_groups(request: Request, q: str = "") -> dict:
    _require_admin(request, "groups.view")
    return {"groups": admin_service.list_groups_admin(q=q)}


@router.get("/api/admin/groups/{room_id}")
async def api_admin_group_detail(room_id: int, request: Request) -> dict:
    _require_admin(request, "groups.view")
    return admin_service.get_group_detail_admin(room_id)


@router.post("/api/admin/groups/{room_id}/close")
async def api_admin_group_close(room_id: int, body: ReasonBody, request: Request) -> dict:
    actor = _require_admin(request, "groups.manage")
    _require_reauth(request, body.reason)
    return admin_service.close_group_admin(actor, room_id, body.reason, ip=_client_ip(request))


@router.post("/api/admin/groups/{room_id}/transfer")
async def api_admin_group_transfer(room_id: int, body: TransferBody, request: Request) -> dict:
    actor = _require_admin(request, "groups.manage")
    return admin_service.transfer_group_admin(actor, room_id, body.new_owner, ip=_client_ip(request))


@router.post("/api/admin/groups/{room_id}/members/{username}/remove")
async def api_admin_group_remove_member(room_id: int, username: str, request: Request) -> dict:
    actor = _require_admin(request, "groups.manage")
    room = db.get_room_by_id(room_id)
    target = db.get_user_by_username(username.strip())
    if room is None or target is None or db.get_room_member_role(room_id, target["id"]) is None:
        raise HTTPException(status_code=404, detail="Member not found")
    db.remove_room_member(room_id, target["id"])
    audit.record_audit(actor["id"], actor["username"], "group.remove_member", "group", room_id, room["name"], {"member": target["username"]}, ip=_client_ip(request))
    hub.send_to(target["username"], protocol.build("room_removed", room_id=room_id, room=room["name"]))
    return {"ok": True}


@router.get("/api/admin/connections")
async def api_admin_connections(request: Request) -> dict:
    _require_admin(request, "network.view")
    return hub.stats_snapshot()


@router.post("/api/admin/connections/{conn_id}/kick")
async def api_admin_kick_connection(conn_id: str, body: ReasonBody, request: Request) -> dict:
    actor = _require_admin(request, "network.kick")
    if len(body.reason.strip()) < 5:
        raise HTTPException(status_code=400, detail="Reason must be at least 5 characters")
    with hub._lock:
        target = hub.connections.get(conn_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Connection not found")
    hub.kick_user(target.nickname, reason=f"Kicked: {body.reason.strip()}")
    audit.record_audit(actor["id"], actor["username"], "connection.kick", "connection", conn_id, target.nickname, {"reason": body.reason.strip()}, ip=_client_ip(request))
    return {"ok": True}


@router.get("/api/admin/events/recent")
async def api_admin_events_recent(request: Request) -> dict:
    _require_admin(request, "network.view")
    return {"events": netstats.recent_events()[-100:]}


@router.get("/api/admin/ip-blocks")
async def api_admin_ip_blocks(request: Request) -> dict:
    _require_admin(request, "network.view")
    return {"ip_blocks": admin_service.list_ip_blocks()}


@router.post("/api/admin/ip-blocks")
async def api_admin_add_ip_block(body: IpBlockBody, request: Request) -> dict:
    actor = _require_admin(request, "network.ip_block")
    return admin_service.add_ip_block(actor, body.ip_or_cidr, body.hours, body.reason, ip=_client_ip(request))


@router.delete("/api/admin/ip-blocks/{block_id}")
async def api_admin_del_ip_block(block_id: int, request: Request) -> dict:
    actor = _require_admin(request, "network.ip_block")
    admin_service.remove_ip_block(actor, block_id, ip=_client_ip(request))
    return {"ok": True}


@router.get("/api/admin/security/failed-logins")
async def api_admin_failed_logins(request: Request, hours: int = 24) -> dict:
    _require_admin(request, "security.view")
    cutoff = time.time() - max(1, hours) * 3600
    rows = db.database.fetchall(
        """
        SELECT username_key, ip_hash, COUNT(*) AS attempts, MAX(created_at) AS last_at
        FROM login_attempts
        WHERE success = 0 AND created_at >= %s
        GROUP BY username_key, ip_hash
        ORDER BY attempts DESC, last_at DESC
        LIMIT 100
        """,
        (cutoff,),
    )
    items = [
        {
            "username": r[0],
            "ip_hash": r[1],
            "attempts": int(r[2]),
            "last_at": r[3],
            "locked": admin_service.is_username_autolocked(r[0]),
        }
        for r in rows
    ]
    return {"failed_logins": items}


@router.get("/api/admin/security/rate-limit-hits")
async def api_admin_rate_limit_hits(request: Request, hours: int = 24) -> dict:
    _require_admin(request, "security.view")
    return {"hits": admin_service.get_rate_limit_hits(hours=hours)}


@router.post("/api/admin/security/unlock")
async def api_admin_unlock(body: UnlockBody, request: Request) -> dict:
    actor = _require_admin(request, "security.unlock")
    admin_service.unlock_username(actor, body.username, ip=_client_ip(request))
    return {"ok": True}


@router.get("/api/admin/announcements")
async def api_admin_list_announcements(request: Request) -> dict:
    _require_admin(request, "admin.panel")
    return {"announcements": admin_service.list_announcements(active_only=False)}


@router.post("/api/admin/announcements")
async def api_admin_create_announcement(body: AnnouncementBody, request: Request) -> dict:
    actor = _require_admin(request, "announcements.manage")
    return admin_service.create_announcement(actor, body.text, body.level, body.starts_at, body.ends_at, ip=_client_ip(request))


@router.delete("/api/admin/announcements/{ann_id}")
async def api_admin_delete_announcement(ann_id: int, request: Request) -> dict:
    actor = _require_admin(request, "announcements.manage")
    admin_service.delete_announcement(actor, ann_id, ip=_client_ip(request))
    return {"ok": True}


@router.get("/api/admin/settings")
async def api_admin_get_settings(request: Request) -> dict:
    _require_admin(request, "settings.view")
    return {"settings": admin_service.get_all_settings()}


@router.put("/api/admin/settings")
async def api_admin_put_settings(body: dict[str, Any], request: Request) -> dict:
    actor = _require_admin(request, "settings.edit")
    _require_reauth(request, require_reason=False)
    return {"settings": admin_service.update_settings(actor, body, ip=_client_ip(request))}


@router.get("/api/admin/audit")
async def api_admin_audit(
    request: Request, actor: str = "", action: str = "", target: str = "", from_ts: float | None = None, to_ts: float | None = None, page: int = 1
) -> dict:
    _require_admin(request, "audit.view")
    return audit.query_audit(actor=actor, action=action, target=target, from_ts=from_ts, to_ts=to_ts, page=page)


@router.get("/api/admin/audit/export.csv")
async def api_admin_audit_csv(request: Request) -> Response:
    _require_admin(request, "audit.export")
    csv_text = audit.export_audit_csv()
    return Response(content=csv_text, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=admin_audit.csv"})


@router.get("/api/admin/audit/verify")
async def api_admin_audit_verify(request: Request) -> dict:
    _require_admin(request, "audit.verify")
    return audit.verify_audit_chain()


@router.get("/api/admin/health/details")
async def api_admin_health_details(request: Request) -> dict:
    _require_admin(request, "health.view")
    return admin_service.get_health_details()


@router.websocket("/ws/admin-events")
async def websocket_admin_events(websocket: WebSocket) -> None:
    """Admin-only WebSocket streaming live connections and socket lifecycle events."""
    await websocket.accept()
    loop = asyncio.get_running_loop()
    try:
        token = websocket.cookies.get(SESSION_COOKIE_NAME)
        sess_user = auth.get_user_from_token(token)
        fresh = db.get_user_by_id(sess_user["id"]) if sess_user else None
        if fresh is None or not permissions.has_permission(fresh.get("role"), "network.view"):
            await websocket.send_text(json.dumps({"type": "refuse"}))
            await websocket.close(code=1008)
            return

        def _on_event(ev: dict) -> None:
            asyncio.run_coroutine_threadsafe(
                websocket.send_text(json.dumps({"type": "event", "event": ev})),
                loop,
            )

        await websocket.send_text(
            json.dumps(
                {
                    "type": "init",
                    "stats": hub.stats_snapshot(),
                    "events": netstats.recent_events()[-50:],
                }
            )
        )
        netstats.subscribe(_on_event)
        try:
            while True:
                await asyncio.sleep(2.0)
                await websocket.send_text(json.dumps({"type": "stats", "stats": hub.stats_snapshot()}))
        finally:
            netstats.unsubscribe(_on_event)
    except WebSocketDisconnect:
        pass
