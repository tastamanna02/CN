"""FastAPI web server + WebSocket endpoint sharing ChatHub with the TCP server."""

import asyncio
import json
import os
import secrets
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import admin_service, auth, config, crypto, db, netstats, permissions, protocol, tcp_server
from app.admin_routes import router as admin_router
from app.auth import SESSION_COOKIE_NAME, SESSION_TTL_SECONDS, AuthError
from app.filetransfer import UPLOADS_DIR, sanitize_filename
from app.config import HOST, TCP_BACKLOG, TCP_PORT, WEB_PORT
from app.hub import hub
from app.protocol import ProtocolError


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite DB, start TCP server (if enabled) and heartbeat thread, clean up on exit."""
    try:
        db.init_db()
    except Exception as exc:
        print(f"[STARTUP ERROR] Failed to initialize database at {db.DB_PATH}: {exc}")
        raise

    server_socket = None
    if config.ENABLE_TCP:
        try:
            server_socket, _tcp_thread = tcp_server.start_in_background()
        except Exception as exc:
            print(f"[STARTUP WARNING] TCP server disabled/failed on port {TCP_PORT}: {exc}")
    else:
        print("[STARTUP] TCP server disabled (ENABLE_TCP=false)")

    stop_heartbeat = threading.Event()
    hub.start_heartbeat(stop_heartbeat, interval_sec=10.0, timeout_sec=20.0)
    try:
        yield
    finally:
        stop_heartbeat.set()
        if server_socket is not None:
            try:
                server_socket.close()
            except OSError:
                pass


app = FastAPI(title="NetChat", lifespan=lifespan)
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@app.middleware("http")
async def ip_block_middleware(request: Request, call_next):
    xff = request.headers.get("x-forwarded-for", "").strip()
    client_ip = xff.split(",")[0].strip() if xff else (request.client.host if request.client else "unknown")
    blocked, reason = admin_service.is_ip_blocked(client_ip)
    if blocked:
        return JSONResponse({"detail": f"IP blocked: {reason}"}, status_code=403)
    return await call_next(request)


def _make_ws_sender(websocket: WebSocket, loop: asyncio.AbstractEventLoop):
    """Return a thread-safe send callable bridging sync hub calls to async WebSocket."""

    def _send(data: bytes) -> None:
        text = data.decode("utf-8").rstrip("\n")
        # run_coroutine_threadsafe lets TCP threads safely push messages to WS clients.
        asyncio.run_coroutine_threadsafe(websocket.send_text(text), loop)

    return _send


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    """Handle a browser WebSocket client authenticated via session cookie."""
    await websocket.accept()
    loop = asyncio.get_running_loop()
    client_host = websocket.client.host if websocket.client else "unknown"
    xff = websocket.headers.get("x-forwarded-for", "").strip()
    check_ip = xff.split(",")[0].strip() if xff else client_host
    blocked, breason = admin_service.is_ip_blocked(check_ip)
    if blocked:
        await websocket.send_text(
            protocol.build("error", text=f"IP blocked: {breason}", message=f"IP blocked: {breason}").decode("utf-8").rstrip("\n")
        )
        await websocket.close(code=1008)
        return
    client_port = websocket.client.port if websocket.client else 0
    addr_str = f"{client_host}:{client_port}"

    conn = None
    try:
        token = websocket.cookies.get(SESSION_COOKIE_NAME)
        user = auth.get_user_from_token(token)
        if user is None:
            await websocket.send_text(
                protocol.build("error", text="Authentication required.", message="Authentication required.").decode("utf-8").rstrip("\n")
            )
            await websocket.close(code=1008)
            return

        nickname = user["username"]
        display_name = user["display_name"]
        is_admin = permissions.is_admin_role(user["role"])

        ok_status, status_msg = admin_service.check_and_refresh_user_status(user)
        if not ok_status:
            await websocket.send_text(
                protocol.build("ban", text=status_msg).decode("utf-8").rstrip("\n")
            )
            await websocket.close(code=1008)
            return

        conn = hub.add(
            nickname=nickname,
            display_name=display_name,
            user_id=user["id"],
            kind="WS",
            send=_make_ws_sender(websocket, loop),
            remote_addr=addr_str,
            room="",
            is_admin=is_admin,
            close=lambda: asyncio.run_coroutine_threadsafe(websocket.close(code=1008), loop),
        )

        print(f"[WS ACCEPT] {addr_str} -> {nickname}")
        contacts = db.get_contacts(user["id"])
        for c in contacts:
            c["online"] = hub.nickname_taken(c["username"])
        conn.send(
            protocol.build(
                "hello",
                sender="server",
                text="Connected to the server!",
                contacts=contacts,
                rooms=db.get_user_rooms(user["id"]),
                requests=db.get_requests_for_user(user["id"]),
                pubkey=crypto.get_public_pem(),
                encryption=config.ENABLE_ENCRYPTION,
            )
        )
        hub.notify_presence(user["id"], nickname, True)

        while True:
            raw = await websocket.receive_text()
            conn.bytes_in += len(raw.encode("utf-8"))
            try:
                msg = protocol.parse(raw)
                hub.dispatch(conn, msg)
            except ProtocolError as exc:
                conn.send(protocol.build("error", message=str(exc)))
    except (WebSocketDisconnect, ProtocolError):
        pass
    except Exception as exc:
        print(f"[WS ERROR] {addr_str}: {exc}")
    finally:
        if conn is not None:
            removed = hub.remove(conn.conn_id)
            if removed:
                print(f"[WS DISCONNECT] {removed.nickname}")
                netstats.record("close", f'reason="ws disconnect" ({removed.nickname})')
                hub.notify_presence(removed.user_id, removed.nickname, False)


def _lifecycle_meta() -> dict:
    return {
        "backlog": TCP_BACKLOG,
        "encoding": "UTF-8",
        "threads": threading.active_count(),
        "port": TCP_PORT,
    }


@app.websocket("/ws/events")
async def websocket_events(websocket: WebSocket) -> None:
    """Stream live socket lifecycle events to the browser's Socket lifecycle panel."""
    await websocket.accept()
    loop = asyncio.get_running_loop()

    await websocket.send_text(
        json.dumps(
            {
                "type": "init",
                "events": netstats.recent_events(),
                "meta": _lifecycle_meta(),
            }
        )
    )

    def _on_event(event: dict) -> None:
        payload = json.dumps(
            {"type": "event", "event": event, "meta": _lifecycle_meta()}
        )
        asyncio.run_coroutine_threadsafe(websocket.send_text(payload), loop)

    netstats.subscribe(_on_event)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        netstats.unsubscribe(_on_event)


@app.get("/admin")
async def admin_page() -> FileResponse:
    """Serve the admin dashboard HTML page (data endpoints enforce admin auth)."""
    return FileResponse(str(STATIC_DIR / "admin.html"))


class RegisterBody(BaseModel):
    username: str
    password: str
    display_name: str | None = None


class LoginBody(BaseModel):
    username: str
    password: str


def _set_session_cookie(request: Request, response: Response, token: str) -> None:
    is_https = request.url.scheme == "https" or (
        request.headers.get("x-forwarded-proto", "").lower() == "https"
    )
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=is_https,
        path="/",
    )


@app.get("/api/username-available")
async def api_username_available(u: str = "", request: Request = None) -> dict:
    """Public live username availability check, rate-limited to 20/min per IP."""
    client_ip = request.client.host if (request and request.client) else "unknown"
    try:
        auth.check_ip_rate_limit(client_ip, "username_avail", limit=20, window_sec=60.0)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    available, reason = auth.check_username_available(u)
    if available:
        return {"available": True}
    return {"available": False, "reason": reason}


@app.post("/api/register")
async def api_register(body: RegisterBody, request: Request) -> JSONResponse:
    """Create a new user account, issue a session cookie, and return user info."""
    try:
        user = auth.register_account(body.username, body.password, body.display_name)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    token = auth.issue_session(user["id"])
    resp = JSONResponse(
        {
            "username": user["username"],
            "display_name": user["display_name"],
            "role": user["role"],
        }
    )
    _set_session_cookie(request, resp, token)
    return resp


@app.post("/api/login")
async def api_login(body: LoginBody, request: Request) -> JSONResponse:
    """Authenticate an existing account, enforce rate limit and bans, and set cookie."""
    client_ip = request.client.host if request.client else "unknown"
    try:
        user = auth.login_account(body.username, body.password, client_ip=client_ip)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    token = auth.issue_session(user["id"])
    resp = JSONResponse(
        {
            "username": user["username"],
            "display_name": user["display_name"],
            "role": user["role"],
        }
    )
    _set_session_cookie(request, resp, token)
    return resp


@app.post("/api/logout")
async def api_logout(request: Request) -> JSONResponse:
    """Delete the current session from SQLite, close live WS/TCP connection, and clear cookie."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        user = auth.get_user_from_token(token)
        db.delete_session(auth.hash_token(token))
        if user is not None:
            hub.disconnect_user(user["username"], reason="logout")
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(SESSION_COOKIE_NAME, path="/")
    return resp


@app.get("/api/me")
async def api_me(request: Request) -> dict:
    """Return the currently authenticated user or 401."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    user = auth.get_user_from_token(token)
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    ok_status, status_msg = admin_service.check_and_refresh_user_status(user)
    if not ok_status:
        raise HTTPException(status_code=403, detail=status_msg)
    return {
        "id": user["id"],
        "username": user["username"],
        "display_name": user["display_name"],
        "role": user["role"],
        "find_mode": user.get("find_mode", "anyone_with_username"),
        "send_read_receipts": user.get("send_read_receipts", True),
        "send_typing": user.get("send_typing", True),
        "theme_pref": user.get("theme_pref", "system"),
    }


def _require_user(request: Request) -> dict:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    user = auth.get_user_from_token(token)
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    ok_status, status_msg = admin_service.check_and_refresh_user_status(user)
    if not ok_status:
        raise HTTPException(status_code=403, detail=status_msg)
    return user


class SettingsBody(BaseModel):
    display_name: str | None = None
    find_mode: str | None = None
    send_read_receipts: bool | None = None
    send_typing: bool | None = None
    theme_pref: str | None = None


class UsernameBody(BaseModel):
    username: str


class CreateRoomBody(BaseModel):
    name: str
    visibility: str = "private"
    description: str = ""


class RedeemBody(BaseModel):
    token: str


@app.patch("/api/me/settings")
async def api_update_settings(body: SettingsBody, request: Request) -> dict:
    user = _require_user(request)
    dname = None
    if body.display_name is not None:
        try:
            dname = auth.validate_display_name(body.display_name, user["username"])
        except AuthError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message)
    fmode = None
    if body.find_mode is not None:
        if body.find_mode not in ("anyone_with_username", "invite_only"):
            raise HTTPException(status_code=400, detail="Invalid find_mode")
        fmode = body.find_mode
    tpref = None
    if body.theme_pref is not None:
        if body.theme_pref not in ("light", "dark", "system"):
            raise HTTPException(status_code=400, detail="Invalid theme_pref")
        tpref = body.theme_pref
    updated = db.update_user_settings(
        user["id"],
        display_name=dname,
        find_mode=fmode,
        send_read_receipts=body.send_read_receipts,
        send_typing=body.send_typing,
        theme_pref=tpref,
    )
    return {
        "username": updated["username"],
        "display_name": updated["display_name"],
        "role": updated["role"],
        "find_mode": updated.get("find_mode", "anyone_with_username"),
        "send_read_receipts": updated.get("send_read_receipts", True),
        "send_typing": updated.get("send_typing", True),
        "theme_pref": updated.get("theme_pref", "system"),
    }


@app.get("/api/users/lookup")
async def api_lookup_user(username: str, request: Request) -> dict:
    user = _require_user(request)
    try:
        auth.check_user_action_rate(user["id"], "lookup")
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    target = db.get_user_by_username(username.strip())
    if (
        target is None
        or target["id"] == user["id"]
        or target.get("find_mode") != "anyone_with_username"
        or db.is_blocked_either(user["id"], target["id"])
    ):
        raise HTTPException(status_code=404, detail="No user found")
    return {"username": target["username"], "display_name": target["display_name"]}


@app.get("/api/contacts")
async def api_get_contacts(request: Request) -> dict:
    user = _require_user(request)
    contacts = db.get_contacts(user["id"])
    for c in contacts:
        c["online"] = hub.nickname_taken(c["username"])
    return {"contacts": contacts}


@app.delete("/api/contacts/{username}")
async def api_remove_contact(username: str, request: Request) -> dict:
    user = _require_user(request)
    target = db.get_user_by_username(username)
    if target is None:
        raise HTTPException(status_code=404, detail="Contact not found")
    db.remove_contact_pair(user["id"], target["id"])
    hub.send_to(user["username"], protocol.build("contact_removed", username=target["username"]))
    hub.send_to(target["username"], protocol.build("contact_removed", username=user["username"]))
    return {"ok": True}


@app.get("/api/requests")
async def api_get_requests(request: Request) -> dict:
    user = _require_user(request)
    return db.get_requests_for_user(user["id"])


@app.post("/api/requests")
async def api_send_request(body: UsernameBody, request: Request) -> dict:
    user = _require_user(request)
    target = db.get_user_by_username(body.username.strip())
    if target is None or target["id"] == user["id"] or db.is_blocked_either(user["id"], target["id"]):
        raise HTTPException(status_code=404, detail="No user found")
    if target.get("find_mode") != "anyone_with_username":
        # Check if target already sent a request to user (reciprocal allowed)
        reqs = db.get_requests_for_user(user["id"])
        has_incoming = any(r["username"].lower() == target["username"].lower() for r in reqs["incoming"])
        if not has_incoming:
            raise HTTPException(status_code=404, detail="No user found")

    outcome, req_data = db.create_contact_request(user["id"], target["id"])
    if outcome == "auto_accepted":
        hub.send_to(
            user["username"],
            protocol.build("contact_added", username=target["username"], display_name=target["display_name"], online=hub.nickname_taken(target["username"])),
        )
        hub.send_to(
            target["username"],
            protocol.build("contact_added", username=user["username"], display_name=user["display_name"], online=hub.nickname_taken(user["username"])),
        )
    elif outcome == "created":
        hub.send_to(
            target["username"],
            protocol.build("contact_request", id=req_data["id"], username=user["username"], display_name=user["display_name"]),
        )
    return {"outcome": outcome, "request": req_data}


@app.post("/api/requests/{req_id}/{action}")
async def api_resolve_request(req_id: int, action: str, request: Request) -> dict:
    user = _require_user(request)
    if action not in ("accept", "decline", "cancel"):
        raise HTTPException(status_code=400, detail="Invalid action")
    resolved = db.resolve_contact_request(req_id, user["id"], action)
    if resolved is None:
        raise HTTPException(status_code=404, detail="Request not found")
    if action == "accept":
        other = db.get_user_by_id(resolved["from_user"])
        if other:
            hub.send_to(
                user["username"],
                protocol.build("contact_added", username=other["username"], display_name=other["display_name"], online=hub.nickname_taken(other["username"])),
            )
            hub.send_to(
                other["username"],
                protocol.build("contact_added", username=user["username"], display_name=user["display_name"], online=hub.nickname_taken(user["username"])),
            )
    return {"ok": True, "status": resolved["status"]}


@app.get("/api/blocks")
async def api_get_blocks(request: Request) -> dict:
    user = _require_user(request)
    return {"blocked": db.get_blocked_users(user["id"])}


@app.post("/api/blocks")
async def api_block_user(body: UsernameBody, request: Request) -> dict:
    user = _require_user(request)
    target = db.get_user_by_username(body.username.strip())
    if target is None or target["id"] == user["id"]:
        raise HTTPException(status_code=404, detail="User not found")
    db.add_block(user["id"], target["id"])
    return {"ok": True}


@app.delete("/api/blocks/{username}")
async def api_unblock_user(username: str, request: Request) -> dict:
    user = _require_user(request)
    target = db.get_user_by_username(username.strip())
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")
    db.remove_block(user["id"], target["id"])
    return {"ok": True}


@app.post("/api/invites/user")
async def api_create_user_invite(request: Request) -> dict:
    user = _require_user(request)
    db.revoke_user_invites("user", user["id"], user["id"])
    raw_token = secrets.token_urlsafe(24)
    expires_at = time.time() + 24 * 60 * 60
    db.create_invite(auth.hash_token(raw_token), "user", user["id"], user["id"], expires_at, max_uses=20)
    return {"token": raw_token, "link": f"/invite/{raw_token}", "expires_at": expires_at}


def _extract_invite_token(raw: str) -> str:
    s = raw.strip()
    if "/invite/" in s:
        s = s.split("/invite/", 1)[1]
    return s.strip("/ ")


@app.get("/api/invites/preview")
async def api_preview_invite(token: str, request: Request) -> dict:
    user = _require_user(request)
    try:
        auth.check_user_action_rate(user["id"], "invite")
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    clean = _extract_invite_token(token)
    inv = db.get_invite_by_hash(auth.hash_token(clean))
    if inv is None or inv["revoked"] or inv["expires_at"] <= time.time() or inv["uses"] >= inv["max_uses"]:
        raise HTTPException(status_code=404, detail="Invite is invalid or expired")
    if inv["kind"] == "user":
        target = db.get_user_by_id(inv["target_id"])
        if target is None:
            raise HTTPException(status_code=404, detail="Invite is invalid")
        return {"kind": "user", "username": target["username"], "display_name": target["display_name"]}
    room = db.get_room_by_id(inv["target_id"])
    if room is None:
        raise HTTPException(status_code=404, detail="Group no longer exists")
    return {"kind": "room", "room_id": room["id"], "name": room["name"], "description": room["description"]}


@app.post("/api/invites/redeem")
async def api_redeem_invite(body: RedeemBody, request: Request) -> dict:
    user = _require_user(request)
    try:
        auth.check_user_action_rate(user["id"], "invite")
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    clean = _extract_invite_token(body.token)
    thash = auth.hash_token(clean)
    inv = db.get_invite_by_hash(thash)
    if inv is None or inv["revoked"] or inv["expires_at"] <= time.time() or inv["uses"] >= inv["max_uses"]:
        raise HTTPException(status_code=400, detail="Invite is invalid, expired, or used up")

    if inv["kind"] == "user":
        target = db.get_user_by_id(inv["target_id"])
        if target is None or target["id"] == user["id"]:
            raise HTTPException(status_code=400, detail="Cannot redeem your own invite")
        if db.is_blocked_either(user["id"], target["id"]):
            raise HTTPException(status_code=403, detail="Cannot add this user")
        db.add_contact_pair(user["id"], target["id"])
        db.increment_invite_use(thash)
        hub.send_to(
            user["username"],
            protocol.build("contact_added", username=target["username"], display_name=target["display_name"], online=hub.nickname_taken(target["username"])),
        )
        hub.send_to(
            target["username"],
            protocol.build("contact_added", username=user["username"], display_name=user["display_name"], online=hub.nickname_taken(user["username"])),
        )
        return {"kind": "user", "username": target["username"], "display_name": target["display_name"]}

    room = db.get_room_by_id(inv["target_id"])
    if room is None:
        raise HTTPException(status_code=404, detail="Group no longer exists")
    db.add_room_member(room["id"], user["id"], role="member")
    db.increment_invite_use(thash)
    hub.send_to(user["username"], protocol.build("room_added", room=room))
    for m in db.get_room_members(room["id"]):
        if m["username"].lower() != user["username"].lower():
            hub.send_to(m["username"], protocol.build("member_joined", room_id=room["id"], room=room["name"], username=user["username"], display_name=user["display_name"]))
    return {"kind": "room", "room": room}


@app.get("/invite/{token}")
async def invite_landing_page(token: str) -> FileResponse:
    """Serve the SPA so opening /invite/<token> shows the confirmation card."""
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/rooms")
async def api_get_my_rooms(request: Request) -> dict:
    user = _require_user(request)
    return {"rooms": db.get_user_rooms(user["id"])}


@app.get("/api/rooms/explore")
async def api_explore_public_rooms(request: Request) -> dict:
    _require_user(request)
    return {"rooms": db.get_public_rooms()}


@app.post("/api/rooms")
async def api_create_room(body: CreateRoomBody, request: Request) -> dict:
    user = _require_user(request)
    name = body.name.strip()
    if len(name) < 2 or len(name) > 40:
        raise HTTPException(status_code=400, detail="Group name must be 2 to 40 characters")
    room = db.create_room(name, user["id"], visibility=body.visibility, description=body.description.strip())
    if room is None:
        raise HTTPException(status_code=409, detail="A group with that name already exists")
    hub.send_to(user["username"], protocol.build("room_added", room=room))
    return {"room": room}


@app.post("/api/rooms/{room_id}/join")
async def api_join_public_room(room_id: int, request: Request) -> dict:
    user = _require_user(request)
    room = db.get_room_by_id(room_id)
    if room is None or room["visibility"] != "public":
        raise HTTPException(status_code=403, detail="Only public groups can be joined without an invite")
    db.add_room_member(room_id, user["id"], role="member")
    hub.send_to(user["username"], protocol.build("room_added", room=room))
    for m in db.get_room_members(room_id):
        if m["username"].lower() != user["username"].lower():
            hub.send_to(m["username"], protocol.build("member_joined", room_id=room_id, room=room["name"], username=user["username"], display_name=user["display_name"]))
    return {"ok": True, "room": room}


@app.get("/api/rooms/{room_id}/members")
async def api_get_room_members(room_id: int, request: Request) -> dict:
    user = _require_user(request)
    if db.get_room_member_role(room_id, user["id"]) is None:
        raise HTTPException(status_code=403, detail="Members only")
    return {"members": db.get_room_members(room_id)}


@app.get("/api/rooms/{room_id}/messages")
async def api_get_room_messages(room_id: int, request: Request, before_id: int | None = None) -> dict:
    user = _require_user(request)
    room = db.get_room_by_id(room_id)
    if room is None or db.get_room_member_role(room_id, user["id"]) is None:
        raise HTTPException(status_code=403, detail="Members only")
    msgs = db.get_recent_messages(
        room["name"],
        50,
        viewer_id=user["id"],
        viewer_username=user["username"],
        include_receipts=user.get("send_read_receipts", True),
        is_group=True,
        room_id=room_id,
    )
    return {"messages": msgs}


@app.get("/api/dm/{username}/messages")
async def api_get_dm_messages(username: str, request: Request, before_id: int | None = None) -> dict:
    user = _require_user(request)
    target = db.get_user_by_username(username.strip())
    if target is None or not db.are_contacts(user["id"], target["id"]):
        raise HTTPException(status_code=403, detail="Contacts only")
    key = db.dm_room_key(user["username"], target["username"])
    include_rec = user.get("send_read_receipts", True) and target.get("send_read_receipts", True)
    msgs = db.get_recent_messages(
        key,
        50,
        viewer_id=user["id"],
        viewer_username=user["username"],
        include_receipts=include_rec,
        is_group=False,
    )
    return {"messages": msgs}


@app.post("/api/rooms/{room_id}/invites")
async def api_create_room_invite(room_id: int, request: Request) -> dict:
    user = _require_user(request)
    role = db.get_room_member_role(room_id, user["id"])
    if role not in ("owner", "admin"):
        raise HTTPException(status_code=403, detail="Only group owner or admin can create invites")
    raw_token = secrets.token_urlsafe(24)
    expires_at = time.time() + 24 * 60 * 60
    db.create_invite(auth.hash_token(raw_token), "room", room_id, user["id"], expires_at, max_uses=20)
    return {"token": raw_token, "link": f"/invite/{raw_token}", "expires_at": expires_at}


@app.delete("/api/rooms/{room_id}/invites/{token}")
async def api_revoke_room_invite(room_id: int, token: str, request: Request) -> dict:
    user = _require_user(request)
    role = db.get_room_member_role(room_id, user["id"])
    if role not in ("owner", "admin"):
        raise HTTPException(status_code=403, detail="Only group owner or admin can revoke invites")
    revoked = db.revoke_invite_by_hash(auth.hash_token(token), user["id"])
    if not revoked:
        raise HTTPException(status_code=404, detail="Invite not found")
    return {"ok": True}


@app.post("/api/rooms/{room_id}/leave")
async def api_leave_room(room_id: int, request: Request) -> dict:
    user = _require_user(request)
    room = db.get_room_by_id(room_id)
    if room is None or db.get_room_member_role(room_id, user["id"]) is None:
        raise HTTPException(status_code=404, detail="Not a member")
    outcome = db.remove_room_member(room_id, user["id"])
    hub.send_to(user["username"], protocol.build("room_removed", room_id=room_id, room=room["name"]))
    if outcome == "left":
        for m in db.get_room_members(room_id):
            hub.send_to(m["username"], protocol.build("member_left", room_id=room_id, room=room["name"], username=user["username"]))
    return {"ok": True, "outcome": outcome}


@app.post("/api/rooms/{room_id}/members/{username}/remove")
async def api_remove_room_member(room_id: int, username: str, request: Request) -> dict:
    user = _require_user(request)
    role = db.get_room_member_role(room_id, user["id"])
    if role not in ("owner", "admin"):
        raise HTTPException(status_code=403, detail="Only group owner or admin can remove members")
    target = db.get_user_by_username(username.strip())
    if target is None or db.get_room_member_role(room_id, target["id"]) is None:
        raise HTTPException(status_code=404, detail="Member not found")
    if target["id"] == user["id"]:
        raise HTTPException(status_code=400, detail="Use leave to exit the group")
    room = db.get_room_by_id(room_id)
    db.remove_room_member(room_id, target["id"])
    hub.send_to(target["username"], protocol.build("room_removed", room_id=room_id, room=room["name"]))
    for m in db.get_room_members(room_id):
        hub.send_to(m["username"], protocol.build("member_left", room_id=room_id, room=room["name"], username=target["username"]))
    return {"ok": True}


@app.get("/health")
async def health_check() -> JSONResponse:
    """Public health check endpoint verifying database connectivity."""
    try:
        ok = db.health_check()
    except Exception:
        ok = False
    if not ok:
        return JSONResponse({"status": "error", "detail": "Database unavailable"}, status_code=503)
    return JSONResponse({"status": "ok", "db": db.backend_name()})


@app.get("/api/status")
async def api_status() -> dict:
    """Public health check without leaking user counts or identities."""
    return {"online": True}


@app.get("/api/stats")
async def api_stats(request: Request) -> dict:
    """Admin-only REST endpoint returning hub connections, totals, and banned names."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    user = auth.get_user_from_token(token)
    if user is None or not permissions.is_admin_role(user.get("role")):
        raise HTTPException(status_code=403, detail="Admin role required")

    snap = hub.stats_snapshot()
    snap["bans"] = db.list_bans()
    return snap


@app.get("/uploads/{filename}")
async def download_upload(filename: str) -> FileResponse:
    """Safely serve uploaded files using sanitized filename (no path traversal)."""
    safe = sanitize_filename(filename)
    path = (UPLOADS_DIR / safe).resolve()
    if not path.is_file() or path.parent != UPLOADS_DIR.resolve():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path, filename=safe)


@app.websocket("/ws/admin")
async def websocket_admin(websocket: WebSocket) -> None:
    """Admin-only WebSocket streaming live hub metrics and handling kick/ban actions."""
    await websocket.accept()
    try:
        token = websocket.cookies.get(SESSION_COOKIE_NAME)
        user = auth.get_user_from_token(token)
        if user is None or not permissions.is_admin_role(user.get("role")):
            await websocket.send_text(json.dumps({"type": "refuse"}))
            await websocket.close(code=1008)
            return

        async def send_snapshot() -> None:
            payload = {
                "type": "snapshot",
                "stats": hub.stats_snapshot(),
                "bans": db.list_bans(),
                "events": netstats.recent_events()[-50:],
            }
            await websocket.send_text(json.dumps(payload))

        await send_snapshot()

        async def _receive_actions() -> None:
            while True:
                raw = await websocket.receive_text()
                msg = protocol.parse(raw)
                if msg.get("type") == "cmd":
                    cmd = str(msg.get("cmd", "")).lower()
                    target = str(msg.get("target", "")).strip()
                    if cmd == "kick" and target:
                        hub.kick_user(target)
                    elif cmd == "ban" and target:
                        db.add_ban(target)
                        hub.kick_user(
                            target,
                            reason="You were banned by an admin",
                            broadcast_text=f"{target} was banned by an admin",
                        )
                    await send_snapshot()

        recv_task = asyncio.create_task(_receive_actions())
        try:
            while not recv_task.done():
                await asyncio.sleep(1.0)
                await send_snapshot()
        finally:
            recv_task.cancel()
    except (WebSocketDisconnect, ProtocolError):
        pass


app.include_router(admin_router)

# Mount static frontend after /ws so WebSocket routing takes precedence.
app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")


if __name__ == "__main__":
    # Enforce single worker (workers=1) because ChatHub state lives in process memory.
    uvicorn.run("app.main:app", host=HOST, port=WEB_PORT, workers=1, reload=False)
