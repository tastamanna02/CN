"""FastAPI web server + WebSocket endpoint sharing ChatHub with the TCP server."""

import asyncio
import hmac
import json
import threading
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import auth, config, crypto, db, netstats, protocol, tcp_server
from app.auth import SESSION_COOKIE_NAME, SESSION_TTL_SECONDS, AuthError
from app.filetransfer import UPLOADS_DIR, sanitize_filename
from app.config import HOST, TCP_BACKLOG, TCP_PORT, WEB_PORT
from app.hub import hub
from app.protocol import ProtocolError


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite DB, start TCP server and heartbeat thread, clean up on exit."""
    db.init_db()
    server_socket, _tcp_thread = tcp_server.start_in_background()
    stop_heartbeat = threading.Event()
    hub.start_heartbeat(stop_heartbeat, interval_sec=10.0, timeout_sec=30.0)
    try:
        yield
    finally:
        stop_heartbeat.set()
        try:
            server_socket.close()
        except OSError:
            pass


app = FastAPI(title="NetChat", lifespan=lifespan)


def _make_ws_sender(websocket: WebSocket, loop: asyncio.AbstractEventLoop):
    """Return a thread-safe send callable bridging sync hub calls to async WebSocket."""

    def _send(data: bytes) -> None:
        text = data.decode("utf-8").rstrip("\n")
        # run_coroutine_threadsafe lets TCP threads safely push messages to WS clients.
        asyncio.run_coroutine_threadsafe(websocket.send_text(text), loop)

    return _send


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    """Handle a browser WebSocket client speaking the same JSON protocol as TCP."""
    await websocket.accept()
    loop = asyncio.get_running_loop()
    client_host = websocket.client.host if websocket.client else "unknown"
    client_port = websocket.client.port if websocket.client else 0
    addr_str = f"{client_host}:{client_port}"

    conn = None
    try:
        raw_first = await websocket.receive_text()
        first_msg = protocol.parse(raw_first)
        if first_msg["type"] != "nick":
            await websocket.send_text(
                protocol.build("error", message="First message must be {type:'nick', name}.").decode("utf-8").rstrip("\n")
            )
            await websocket.close(code=1008)
            return

        nickname = str(first_msg.get("name", "")).strip()
        room = str(first_msg.get("room", "")).strip() or "general"
        if not nickname:
            await websocket.send_text(
                protocol.build("error", message="Nickname cannot be empty.").decode("utf-8").rstrip("\n")
            )
            await websocket.close(code=1008)
            return

        if db.is_banned(nickname):
            await websocket.send_text(
                protocol.build("ban").decode("utf-8").rstrip("\n")
            )
            await websocket.close(code=1008)
            return

        is_admin = False
        if nickname.lower() == "admin":
            await websocket.send_text(
                protocol.build("pass").decode("utf-8").rstrip("\n")
            )
            raw_auth = await websocket.receive_text()
            auth_msg = protocol.parse(raw_auth)
            password = str(auth_msg.get("password", ""))
            if auth_msg.get("type") != "auth" or not hmac.compare_digest(password, ADMIN_PASSWORD):
                await websocket.send_text(
                    protocol.build("refuse").decode("utf-8").rstrip("\n")
                )
                await websocket.close(code=1008)
                return
            is_admin = True

        conn = hub.add(
            nickname=nickname,
            kind="WS",
            send=_make_ws_sender(websocket, loop),
            remote_addr=addr_str,
            room=room,
            is_admin=is_admin,
            close=lambda: asyncio.run_coroutine_threadsafe(websocket.close(code=1008), loop),
        )
        if conn is None:
            await websocket.send_text(
                protocol.build("error", message=f"Nickname '{nickname}' is already in use.").decode("utf-8").rstrip("\n")
            )
            await websocket.close(code=1008)
            return

        print(f"[WS ACCEPT] {addr_str} -> {nickname} (room={conn.room})")
        conn.send(
            protocol.build(
                "hello",
                sender="server",
                room=conn.room,
                text="Connected to the server!",
                users=hub.online_user_details(conn.room),
                rooms=hub.room_counts(),
                history=db.get_recent_messages(conn.room, 50),
                pubkey=crypto.get_public_pem(),
                encryption=config.ENABLE_ENCRYPTION,
            )
        )
        hub.broadcast(
            conn.room,
            protocol.build(
                "join",
                sender=nickname,
                kind="WS",
                room=conn.room,
                text=f"{nickname} joined the chat",
            ),
        )
        hub.broadcast_users(conn.room)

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
                print(f"[WS DISCONNECT] {removed.nickname} left {removed.room}")
                hub.broadcast(
                    removed.room,
                    protocol.build(
                        "leave",
                        sender=removed.nickname,
                        kind=removed.kind,
                        room=removed.room,
                        text=f"{removed.nickname} left the chat",
                    ),
                )
                hub.broadcast_users(removed.room)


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
    return FileResponse("static/admin.html")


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
    """Delete the current session from SQLite and clear the session cookie."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        db.delete_session(auth.hash_token(token))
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
    if db.is_banned(user["username"]):
        raise HTTPException(status_code=403, detail="This account is banned")
    return {
        "username": user["username"],
        "display_name": user["display_name"],
        "role": user["role"],
    }


@app.get("/api/status")
async def api_status() -> dict:
    """Public status endpoint for the Join screen's live connection count."""
    return {
        "online": True,
        "tcp_port": TCP_PORT,
        "connected": len(hub.connections),
    }


@app.get("/api/stats")
async def api_stats(request: Request) -> dict:
    """Admin-only REST endpoint returning hub connections, totals, and banned names."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    user = auth.get_user_from_token(token)
    if user is None or user.get("role") != "admin":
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
        if user is None or user.get("role") != "admin":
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


# Mount static frontend after /ws so WebSocket routing takes precedence.
app.mount("/", StaticFiles(directory="static", html=True), name="static")


if __name__ == "__main__":
    # Enforce single worker (workers=1) because ChatHub state lives in process memory.
    uvicorn.run("app.main:app", host=HOST, port=WEB_PORT, workers=1, reload=False)
