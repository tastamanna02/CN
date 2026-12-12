"""Phase 4: TCP terminal client with admin auth, /kick, /ban, refuse, and ban handling."""

import base64
import getpass
import hashlib
import os
import queue
import socket
import sys
import threading
import uuid
import zlib
from pathlib import Path

from dotenv import load_dotenv

# Ensure repo root is on sys.path when invoked as `python clients/tcp_client.py`.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import crypto, protocol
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
    if msg_type == "pm":
        return f"[PM] {sender} -> {msg.get('to', '')}: {text}"
    if msg_type == "announce":
        return f"[ANNOUNCE] {sender}: {text}"
    if msg_type == "file":
        return f"[FILE] {sender} uploaded {msg.get('filename')} ({msg.get('size')} bytes, sha256={str(msg.get('sha256', ''))[:12]}...)"
    if msg_type in ("join", "leave", "hello"):
        return f"* {text}"
    if msg_type == "error":
        return f"[ERROR] {msg.get('text') or msg.get('message') or 'Unknown error'}"
    if msg_type == "pong":
        return "[PONG]"
    return f"[{msg_type}] {msg}"


def _prompt_password() -> str:
    """Prompt for admin password (hidden in TTY, plain stdin when piped)."""
    if sys.stdin.isatty():
        return getpass.getpass("Admin password: ")
    print("Admin password: ", end="", flush=True)
    return input()


def _stop_client(
    client: socket.socket, stop_event: threading.Event, ready_event: threading.Event
) -> None:
    """Signal both receive and write threads to stop and close the TCP socket."""
    stop_event.set()
    ready_event.set()
    try:
        client.close()
    except OSError:
        pass


class ClientState:
    """Shared client session state across receive and write threads."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.aes_key: bytes | None = None
        self.encryption_enabled: bool = False
        self.ack_queue: queue.Queue[dict] = queue.Queue()


def _send_file_stop_and_wait(
    client: socket.socket, state: ClientState, raw_arg: str
) -> None:
    """Split a file into 1024-byte chunks and send using stop-and-wait ACK/NACK."""
    parts = raw_arg.strip().split()
    corrupt_once = False
    if "--corrupt" in parts:
        corrupt_once = True
        parts.remove("--corrupt")
    if not parts:
        print("Usage: /sendfile [--corrupt] <path>")
        return

    path = Path(" ".join(parts))
    if not path.is_file():
        print(f"[FILE ERROR] File not found: {path}")
        return

    data = path.read_bytes()
    size = len(data)
    sha256 = hashlib.sha256(data).hexdigest()
    file_id = uuid.uuid4().hex[:10]
    chunk_size = 1024
    total_chunks = (size + chunk_size - 1) // chunk_size

    # Drain stale ACKs
    while not state.ack_queue.empty():
        try:
            state.ack_queue.get_nowait()
        except queue.Empty:
            break

    client.sendall(
        protocol.build("file_start", file_id=file_id, filename=path.name, size=size)
    )
    try:
        ack = state.ack_queue.get(timeout=3.0)
        if not ack.get("ok"):
            print(f"[FILE ERROR] Start rejected: {ack}")
            return
    except queue.Empty:
        print("[FILE ERROR] Timed out waiting for file_start ACK.")
        return

    corrupted_done = False
    for seq in range(total_chunks):
        chunk = data[seq * chunk_size : (seq + 1) * chunk_size]
        crc = zlib.crc32(chunk) & 0xFFFFFFFF
        b64 = base64.b64encode(chunk).decode("ascii")

        for attempt in range(1, 6):
            send_crc = crc ^ 0xFFFF if (corrupt_once and not corrupted_done) else crc
            if corrupt_once and not corrupted_done:
                corrupted_done = True
                print(f"[FILE] Deliberately corrupting chunk #{seq} (attempt {attempt})")

            client.sendall(
                protocol.build(
                    "file_chunk", file_id=file_id, seq=seq, data=b64, crc=send_crc
                )
            )
            try:
                ack = state.ack_queue.get(timeout=2.0)
            except queue.Empty:
                print(f"[FILE] Chunk #{seq} timeout, retrying ({attempt}/5)...")
                continue

            if ack.get("seq") == seq and ack.get("ok"):
                print(f"[FILE] Chunk #{seq + 1}/{total_chunks} ACK (CRC ok)")
                break
            print(f"[FILE] Chunk #{seq} NACK ({ack.get('reason')}), retrying...")
        else:
            print(f"[FILE ERROR] Failed to deliver chunk #{seq} after 5 attempts.")
            return

    client.sendall(protocol.build("file_end", file_id=file_id, sha256=sha256))
    try:
        end_ack = state.ack_queue.get(timeout=3.0)
        if end_ack.get("ok"):
            print(f"[FILE] Transfer complete: {end_ack.get('saved')} (SHA-256 verified)")
    except queue.Empty:
        print("[FILE ERROR] Timed out waiting for file_end ACK.")


def receive(
    client: socket.socket,
    nickname: str,
    stop_event: threading.Event,
    ready_event: threading.Event,
    state: ClientState,
) -> None:
    """Receive loop: handle handshake/auth, key exchange, incoming chat, and refuse/ban/kicked."""
    reader = LineReader()
    while not stop_event.is_set():
        try:
            # recv: read raw bytes from the TCP stream; LineReader handles framing.
            data = client.recv(1024)
            if not data:
                if not stop_event.is_set():
                    print("\n[DISCONNECTED] Server closed the connection.")
                _stop_client(client, stop_event, ready_event)
                break

            for line in reader.feed(data):
                try:
                    msg = protocol.parse(line)
                except ProtocolError as exc:
                    print(f"[PROTOCOL ERROR] {exc}")
                    continue

                mtype = msg["type"]
                if mtype == "nick":
                    client.sendall(protocol.build("nick", name=nickname))
                elif mtype == "pass":
                    password = _prompt_password()
                    client.sendall(protocol.build("auth", password=password))
                elif mtype == "refuse":
                    print("[REFUSED] Invalid admin password. Connection refused.")
                    _stop_client(client, stop_event, ready_event)
                    return
                elif mtype == "ban":
                    print("[BANNED] You are banned from this server.")
                    _stop_client(client, stop_event, ready_event)
                    return
                elif mtype == "kicked":
                    print(f"[KICKED] {msg.get('text', 'You were kicked by an admin')}")
                    _stop_client(client, stop_event, ready_event)
                    return
                elif mtype == "hello":
                    pubkey = msg.get("pubkey")
                    enc_on = bool(msg.get("encryption", False))
                    if pubkey and enc_on and state.aes_key is None:
                        aes_key = crypto.generate_aes_key()
                        enc_key = crypto.encrypt_session_key(pubkey, aes_key)
                        with state.lock:
                            state.aes_key = aes_key
                            state.encryption_enabled = True
                        client.sendall(protocol.build("key", enc_key=enc_key))
                    for h in msg.get("history", []):
                        print(f"[history] {h.get('sender', '')}: {h.get('text', '')}")
                    print(_format_message(msg))
                    ready_event.set()
                elif mtype == "key_ack":
                    with state.lock:
                        state.encryption_enabled = bool(msg.get("enabled", True))
                elif mtype == "file_ack":
                    state.ack_queue.put(msg)
                elif mtype == "ping":
                    client.sendall(protocol.build("pong", ts=msg.get("ts")))
                elif mtype == "users":
                    pass
                else:
                    if msg.get("enc") and state.aes_key is not None:
                        try:
                            msg["text"] = crypto.decrypt_aes_gcm(
                                state.aes_key, str(msg.get("nonce", "")), str(msg.get("ct", ""))
                            )
                        except Exception:
                            msg["text"] = "<decryption error>"
                    print(_format_message(msg))
        except OSError:
            if not stop_event.is_set():
                print("\n[ERROR] Connection to server lost.")
            _stop_client(client, stop_event, ready_event)
            break


def write(
    client: socket.socket,
    stop_event: threading.Event,
    ready_event: threading.Event,
    state: ClientState,
) -> None:
    """Write loop: wait until handshake finishes, then read input and send JSON."""
    ready_event.wait()
    while not stop_event.is_set():
        try:
            text = input()
            if stop_event.is_set():
                break
            if not text.strip():
                continue
            if text.strip().lower().startswith("/sendfile "):
                _send_file_stop_and_wait(client, state, text.strip()[10:])
                continue
            if text.strip().lower() == "/enc off":
                with state.lock:
                    state.encryption_enabled = False
                client.sendall(protocol.build("enc_toggle", enabled=False))
                print("* Encryption disabled")
                continue
            if text.strip().lower() == "/enc on":
                with state.lock:
                    if state.aes_key is not None:
                        state.encryption_enabled = True
                client.sendall(protocol.build("enc_toggle", enabled=True))
                print("* Encryption enabled")
                continue

            with state.lock:
                aes_key = state.aes_key
                enc_on = state.encryption_enabled

            crc = protocol.compute_crc32(text)
            if enc_on and aes_key is not None:
                enc = crypto.encrypt_aes_gcm(aes_key, text)
                client.sendall(
                    protocol.build("chat", enc=True, nonce=enc["nonce"], ct=enc["ct"], crc=crc)
                )
            else:
                client.sendall(protocol.build("chat", text=text, crc=crc))
        except (EOFError, KeyboardInterrupt):
            _stop_client(client, stop_event, ready_event)
            break
        except OSError:
            _stop_client(client, stop_event, ready_event)
            break


def main() -> None:
    """Prompt for a nickname, connect to the TCP server, and start I/O threads."""
    import argparse

    parser = argparse.ArgumentParser(description="NetChat raw TCP terminal client")
    parser.add_argument("--host", default=SERVER_HOST, help="TCP server host (e.g. ngrok host)")
    parser.add_argument("--port", type=int, default=SERVER_PORT, help="TCP server port")
    args = parser.parse_args()

    nickname = input("Choose your nickname: ").strip()
    while not nickname:
        nickname = input("Nickname cannot be empty. Choose your nickname: ").strip()

    # socket: create an IPv4 TCP client socket and connect to the server.
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect((args.host, args.port))

    stop_event = threading.Event()
    ready_event = threading.Event()
    state = ClientState()

    # threading: separate threads for non-blocking concurrent receive and send.
    receive_thread = threading.Thread(
        target=receive, args=(client, nickname, stop_event, ready_event, state), daemon=True
    )
    receive_thread.start()

    write_thread = threading.Thread(
        target=write, args=(client, stop_event, ready_event, state), daemon=True
    )
    write_thread.start()

    try:
        while not stop_event.is_set():
            receive_thread.join(timeout=0.5)
            if not receive_thread.is_alive():
                break
    except KeyboardInterrupt:
        _stop_client(client, stop_event, ready_event)
        print("\n[EXIT] Disconnected.")
    finally:
        # write_thread may be blocked in input(); flush and exit cleanly without
        # triggering Python's BufferedReader shutdown lock error on Windows.
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(0)


if __name__ == "__main__":
    main()
