"""Phase 1: Raw multi-threaded TCP chat server (standalone, pre-hub)."""

import socket
import threading

from app.config import HOST, TCP_BACKLOG, TCP_PORT

# Shared client lists kept in index sync and protected by a threading.Lock.
clients: list[socket.socket] = []
nicknames: list[str] = []
lock = threading.Lock()


def broadcast(message: bytes) -> None:
    """Send raw UTF-8 bytes to every connected client."""
    # Snapshot the list under the lock so network I/O does not block other threads.
    with lock:
        targets = list(clients)

    for client in targets:
        try:
            # send: transmit bytes over the connected TCP stream socket.
            client.send(message)
        except OSError:
            # Broken sockets are cleaned up by their own handle() thread.
            pass


def _remove_client(client: socket.socket) -> str | None:
    """Remove a client and its nickname under the lock, returning the nickname if found."""
    nickname: str | None = None
    with lock:
        if client in clients:
            index = clients.index(client)
            clients.pop(index)
            nickname = nicknames.pop(index)
    try:
        # close: release the OS socket descriptor and send TCP FIN.
        client.close()
    except OSError:
        pass
    return nickname


def handle(client: socket.socket) -> None:
    """Handle incoming messages from a single client on its dedicated thread."""
    while True:
        try:
            # recv: read up to 1024 bytes from the TCP stream (blocks until data or EOF).
            data = client.recv(1024)
            if not data:
                raise ConnectionResetError("Client disconnected")
            broadcast(data)
        except OSError:
            nickname = _remove_client(client)
            if nickname:
                print(f"[DISCONNECT] {nickname} left the chat")
                broadcast(f"{nickname} left the chat".encode("utf-8"))
            break


def receive(server: socket.socket) -> None:
    """Accept loop: register each new TCP client and spawn a handler thread."""
    while True:
        try:
            # accept: block until a client completes the TCP 3-way handshake.
            client, address = server.accept()
            print(f"[ACCEPT] Connected with {address}")

            # Send NICK prompt and wait for the client's chosen nickname.
            client.send("NICK".encode("utf-8"))
            nickname = client.recv(1024).decode("utf-8").strip()
            if not nickname:
                client.close()
                continue

            with lock:
                clients.append(client)
                nicknames.append(nickname)

            print(f"[NICK] {address} -> {nickname}")
            broadcast(f"{nickname} joined the chat".encode("utf-8"))
            client.send("Connected to the server!".encode("utf-8"))

            # threading: one dedicated daemon thread per connected TCP client.
            thread = threading.Thread(target=handle, args=(client,), daemon=True)
            thread.start()
        except OSError as exc:
            print(f"[ERROR] Accept/handshake failed: {exc}")
            try:
                client.close()
            except Exception:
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
        with lock:
            for c in clients:
                try:
                    c.close()
                except OSError:
                    pass
            clients.clear()
            nicknames.clear()
        server.close()


if __name__ == "__main__":
    main()
