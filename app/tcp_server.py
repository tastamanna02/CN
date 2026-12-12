"""Phase 2: Multi-threaded TCP server using newline-delimited JSON protocol and ChatHub."""

import socket
import threading

from app import protocol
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


def _process_message(conn: Connection, msg: dict) -> None:
    """Dispatch a single parsed JSON protocol message from a TCP client."""
    msg_type = msg["type"]

    if msg_type == "chat":
        text = str(msg.get("text", "")).strip()
        if not text:
            return
        hub.broadcast(
            conn.room,
            protocol.build("chat", sender=conn.nickname, room=conn.room, text=text),
        )
    elif msg_type == "ping":
        conn.send(protocol.build("pong"))
    else:
        conn.send(protocol.build("error", message=f"Unsupported message type: {msg_type}"))


def handle(conn: Connection, client: socket.socket, reader: LineReader) -> None:
    """Read framed JSON lines from a TCP client until disconnect or error."""
    # Process any lines already buffered during the handshake recv().
    try:
        while True:
            # recv: read raw TCP stream chunks; LineReader splits them on '\n'.
            data = client.recv(1024)
            if not data:
                raise ConnectionResetError("Client disconnected")
            conn.bytes_in += len(data)

            for line in reader.feed(data):
                try:
                    msg = protocol.parse(line)
                    _process_message(conn, msg)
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
            hub.broadcast(
                removed.room,
                protocol.build(
                    "leave",
                    sender=removed.nickname,
                    room=removed.room,
                    text=f"{removed.nickname} left the chat",
                ),
            )


def _read_handshake_nick(client: socket.socket, reader: LineReader) -> str | None:
    """Wait for the client's {type:'nick', name:...} handshake message."""
    while True:
        data = client.recv(1024)
        if not data:
            return None
        lines = reader.feed(data)
        if lines:
            msg = protocol.parse(lines[0])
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

            # Send JSON nick prompt: {"type":"nick"}
            client.sendall(protocol.build("nick"))

            reader = LineReader()
            nickname = _read_handshake_nick(client, reader)
            if not nickname:
                client.sendall(protocol.build("error", message="Nickname cannot be empty."))
                client.close()
                continue

            sender = _make_tcp_sender(client)
            conn = hub.add(
                nickname=nickname,
                kind="TCP",
                send=sender,
                remote_addr=addr_str,
                room="general",
            )
            if conn is None:
                # Duplicate nickname: reject with error and close.
                client.sendall(
                    protocol.build("error", message=f"Nickname '{nickname}' is already in use.")
                )
                client.close()
                print(f"[REJECT] Duplicate nickname '{nickname}' from {addr_str}")
                continue

            print(f"[NICK] {addr_str} -> {nickname} (room={conn.room})")
            welcome = protocol.build(
                "hello",
                sender="server",
                room=conn.room,
                text="Connected to the server!",
                users=hub.online_users(conn.room),
            )
            conn.send(welcome)

            hub.broadcast(
                conn.room,
                protocol.build(
                    "join",
                    sender=nickname,
                    room=conn.room,
                    text=f"{nickname} joined the chat",
                ),
            )

            # threading: one dedicated daemon thread per connected TCP client.
            thread = threading.Thread(
                target=handle, args=(conn, client, reader), daemon=True
            )
            thread.start()
        except (OSError, ProtocolError) as exc:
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


def main() -> None:
    """Create, bind, listen on the TCP socket, and enter the accept loop."""
    # socket: create an IPv4 (AF_INET) TCP stream (SOCK_STREAM) socket.
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    print("[SOCKET] Created AF_INET/SOCK_STREAM socket")

    # bind: attach the socket to the configured network interface and TCP port.
    server.bind((HOST, TCP_PORT))
    print(f"[BIND] Bound to {HOST}:{TCP_PORT}")

    # listen: mark the socket as passive with a pending connection backlog.
    server.listen(TCP_BACKLOG)
    print(f"[LISTEN] Listening with backlog={TCP_BACKLOG}")

    try:
        receive(server)
    except KeyboardInterrupt:
        print("\n[SHUTDOWN] Stopping TCP server...")
    finally:
        server.close()


if __name__ == "__main__":
    main()
