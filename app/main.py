"""FastAPI web server + WebSocket endpoint sharing ChatHub with the TCP server."""

import asyncio
import hmac
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from app import db, protocol, tcp_server
from app.config import ADMIN_PASSWORD, HOST, WEB_PORT
from app.hub import hub
from app.protocol import ProtocolError


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite DB, start TCP server in background thread, and clean up on exit."""
    db.init_db()
    server_socket, _tcp_thread = tcp_server.start_in_background()
    try:
        yield
    finally:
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


# Mount static frontend after /ws so WebSocket routing takes precedence.
app.mount("/", StaticFiles(directory="static", html=True), name="static")


if __name__ == "__main__":
    uvicorn.run("app.main:app", host=HOST, port=WEB_PORT, reload=False)
