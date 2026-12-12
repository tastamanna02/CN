"""Multi-threaded TCP server using newline-delimited JSON protocol and shared ChatHub."""

import socket
import threading

from app import auth, config, crypto, db, netstats, protocol
from app.auth import AuthError
from app.config import HOST, TCP_BACKLOG, TCP_PORT
from app.hub import Connection, hub
from app.protocol import LineReader, ProtocolError


def _make_tcp_sender(client: socket.socket):
    """Return a thread-safe sendall callable for a single TCP socket."""
    send_lock = threading.Lock()

    def _send(data: bytes) -> None:
        with send_lock:
            # sendall: ensure the entire framed JSON line is written to the TCP stream.
            client.sendall(data)

    return _send


def handle(conn: Connection, client: socket.socket, reader: LineReader) -> None:
    """Read framed JSON lines from a TCP client until disconnect or error."""
    try:
        while True:
            # recv: read raw TCP stream chunks; LineReader splits them on '\n'.
            data = client.recv(1024)
            if not data:
                raise ConnectionResetError("Client disconnected")
            conn.bytes_in += len(data)
            preview = data.decode("utf-8", errors="replace").replace("\n", "\\n")[:60]
            netstats.record("recv", f"{len(data)} bytes from {conn.nickname}: {preview}")

            for line in reader.feed(data):
                try:
                    msg = protocol.parse(line)
                    hub.dispatch(conn, msg)
                except ProtocolError as exc:
                    conn.send(protocol.build("error", message=str(exc)))
    except OSError:
        pass
    finally:
        removed = hub.remove(conn.conn_id)
        try:
            # close: release the OS socket descriptor and send TCP FIN.
            client.close()
        except OSError:
            pass
        if removed:
            print(f"[DISCONNECT] {removed.nickname} left {removed.room}")
            netstats.record("close", f'reason="client disconnect" ({removed.nickname})')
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


def _read_next_message(client: socket.socket, reader: LineReader) -> dict | None:
    """Read and parse the next framed JSON message from a TCP socket."""
    while True:
        data = client.recv(1024)
        if not data:
            return None
        lines = reader.feed(data)
        if lines:
            return protocol.parse(lines[0])


def _read_handshake_nick(client: socket.socket, reader: LineReader) -> str | None:
    """Wait for the client's {type:'nick', name:...} handshake message."""
    msg = _read_next_message(client, reader)
    if msg is None:
        return None
    if msg["type"] != "nick":
        raise ProtocolError("Expected 'nick' handshake message.")
    name = str(msg.get("name", "")).strip()
    return name or None


def receive(server: socket.socket) -> None:
    """Accept loop: perform JSON nick handshake, register in ChatHub, spawn thread."""
    while True:
        client = None
        try:
            # accept: block until a client completes the TCP 3-way handshake.
            client, address = server.accept()
            addr_str = f"{address[0]}:{address[1]}"
            print(f"[ACCEPT] Connected with {addr_str}")
            netstats.record("accept", f"from {addr_str}")

            # Send JSON auth prompt: {"type":"auth_required"}
            client.sendall(protocol.build("auth_required"))

            reader = LineReader()
            auth_msg = _read_next_message(client, reader)
            if auth_msg is None:
                client.close()
                continue

            mtype = auth_msg.get("type")
            try:
                if mtype == "login":
                    user = auth.login_account(
                        str(auth_msg.get("username", "")),
                        str(auth_msg.get("password", "")),
                        client_ip=address[0],
                    )
                elif mtype == "register":
                    user = auth.register_account(
                        str(auth_msg.get("username", "")),
                        str(auth_msg.get("password", "")),
                        auth_msg.get("display_name"),
                    )
                else:
                    raise AuthError("Expected 'login' or 'register' message.")
            except AuthError as exc:
                if "banned" in exc.message.lower():
                    client.sendall(protocol.build("ban", text=exc.message))
                else:
                    client.sendall(protocol.build("error", text=exc.message, message=exc.message))
                client.close()
                continue

            nickname = user["username"]
            is_admin = user["role"] == "admin"

            sender = _make_tcp_sender(client)
            conn = hub.add(
                nickname=nickname,
                display_name=user["display_name"],
                kind="TCP",
                send=sender,
                remote_addr=addr_str,
                room="general",
                is_admin=is_admin,
                close=lambda c=client: c.close(),
            )
            if conn is None:
                client.sendall(
                    protocol.build("error", text="Already signed in elsewhere", message="Already signed in elsewhere")
                )
                client.close()
                print(f"[REJECT] Already signed in elsewhere '{nickname}' from {addr_str}")
                continue

            print(f"[NICK] {addr_str} -> {nickname} (room={conn.room})")
            welcome = protocol.build(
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
            conn.send(welcome)

            hub.broadcast(
                conn.room,
                protocol.build(
                    "join",
                    sender=nickname,
                    kind="TCP",
                    room=conn.room,
                    text=f"{nickname} joined the chat",
                ),
            )
            hub.broadcast_users(conn.room)

            # threading: one dedicated daemon thread per connected TCP client.
            thread = threading.Thread(
                target=handle, args=(conn, client, reader), daemon=True
            )
            thread.start()
        except (OSError, ProtocolError) as exc:
            # Exit cleanly when the listening socket is closed during shutdown.
            if isinstance(exc, OSError) and server.fileno() == -1:
                break
            print(f"[ERROR] Accept/handshake failed: {exc}")
            if client is not None:
                try:
                    client.sendall(protocol.build("error", message=str(exc)))
                except OSError:
                    pass
                try:
                    client.close()
                except OSError:
                    pass


def create_server_socket() -> socket.socket:
    """Create, bind, and listen on the configured TCP server socket."""
    # socket: create an IPv4 (AF_INET) TCP stream (SOCK_STREAM) socket.
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    print("[SOCKET] Created AF_INET/SOCK_STREAM socket")
    netstats.record("socket", "created (AF_INET, SOCK_STREAM)")

    # bind: attach the socket to the configured network interface and TCP port.
    server.bind((HOST, TCP_PORT))
    print(f"[BIND] Bound to {HOST}:{TCP_PORT}")
    netstats.record("bind", f"{HOST}:{TCP_PORT}")

    # listen: mark the socket as passive with a pending connection backlog.
    server.listen(TCP_BACKLOG)
    print(f"[LISTEN] Listening with backlog={TCP_BACKLOG}")
    netstats.record("listen", f"backlog={TCP_BACKLOG}")
    return server


def start_in_background() -> tuple[socket.socket, threading.Thread]:
    """Start the TCP accept loop in a daemon thread and return (server_socket, thread)."""
    server = create_server_socket()
    thread = threading.Thread(target=receive, args=(server,), daemon=True)
    thread.start()
    return server, thread


def main() -> None:
    """Standalone entrypoint for running only the TCP server."""
    db.init_db()
    server = create_server_socket()
    try:
        receive(server)
    except KeyboardInterrupt:
        print("\n[SHUTDOWN] Stopping TCP server...")
    finally:
        server.close()


if __name__ == "__main__":
    main()
