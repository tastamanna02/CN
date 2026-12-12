"""Phase 2: TCP terminal client speaking newline-delimited JSON protocol."""

import os
import socket
import sys
import threading

from dotenv import load_dotenv

# Ensure repo root is on sys.path when invoked as `python clients/tcp_client.py`.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import protocol
from app.protocol import LineReader, ProtocolError

load_dotenv()

_raw_host = os.getenv("HOST", "127.0.0.1").strip()
# Clients cannot connect to 0.0.0.0 on Windows; map wildcard bind address to loopback.
SERVER_HOST = "127.0.0.1" if _raw_host in ("", "0.0.0.0") else _raw_host
SERVER_PORT = int(os.getenv("TCP_PORT", "55555"))


def _format_message(msg: dict) -> str:
    """Format a parsed protocol message for terminal display."""
    msg_type = msg.get("type", "")
    room = msg.get("room", "general")
    sender = msg.get("sender", "")
    text = msg.get("text", "")

    if msg_type == "chat":
        return f"[{room}] {sender}: {text}"
    if msg_type in ("join", "leave", "hello"):
        return f"* {text}"
    if msg_type == "error":
        return f"[ERROR] {msg.get('message', 'Unknown error')}"
    if msg_type == "pong":
        return "[PONG]"
    return f"[{msg_type}] {msg}"


def receive(client: socket.socket, nickname: str, stop_event: threading.Event) -> None:
    """Receive loop: frame incoming TCP bytes with LineReader and handle JSON messages."""
    reader = LineReader()
    while not stop_event.is_set():
        try:
            # recv: read raw bytes from the TCP stream; LineReader handles framing.
            data = client.recv(1024)
            if not data:
                print("\n[DISCONNECTED] Server closed the connection.")
                stop_event.set()
                client.close()
                break

            for line in reader.feed(data):
                try:
                    msg = protocol.parse(line)
                except ProtocolError as exc:
                    print(f"[PROTOCOL ERROR] {exc}")
                    continue

                if msg["type"] == "nick":
                    # sendall: reply to the server's JSON nick handshake.
                    client.sendall(protocol.build("nick", name=nickname))
                else:
                    print(_format_message(msg))
        except OSError:
            if not stop_event.is_set():
                print("\n[ERROR] Connection to server lost.")
            stop_event.set()
            try:
                client.close()
            except OSError:
                pass
            break


def write(client: socket.socket, stop_event: threading.Event) -> None:
    """Write loop: read user input and send JSON chat messages."""
    while not stop_event.is_set():
        try:
            text = input()
            if stop_event.is_set():
                break
            if not text.strip():
                continue
            client.sendall(protocol.build("chat", text=text))
        except (EOFError, KeyboardInterrupt):
            stop_event.set()
            try:
                # close: tear down the TCP connection cleanly on exit.
                client.close()
            except OSError:
                pass
            break
        except OSError:
            stop_event.set()
            break


def main() -> None:
    """Prompt for a nickname, connect to the TCP server, and start I/O threads."""
    nickname = input("Choose your nickname: ").strip()
    while not nickname:
        nickname = input("Nickname cannot be empty. Choose your nickname: ").strip()

    # socket: create an IPv4 TCP client socket and connect to the server.
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect((SERVER_HOST, SERVER_PORT))

    stop_event = threading.Event()

    # threading: separate threads for non-blocking concurrent receive and send.
    receive_thread = threading.Thread(
        target=receive, args=(client, nickname, stop_event), daemon=True
    )
    receive_thread.start()

    write_thread = threading.Thread(
        target=write, args=(client, stop_event), daemon=True
    )
    write_thread.start()

    try:
        while not stop_event.is_set():
            receive_thread.join(timeout=0.5)
            if not receive_thread.is_alive():
                break
    except KeyboardInterrupt:
        stop_event.set()
        try:
            client.close()
        except OSError:
            pass
        print("\n[EXIT] Disconnected.")


if __name__ == "__main__":
    main()
