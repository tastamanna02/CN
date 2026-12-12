"""Phase 4: TCP terminal client with admin auth, /kick, /ban, refuse, and ban handling."""

import getpass
import os
import socket
import sys
import threading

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
    nickname = input("Choose your nickname: ").strip()
    while not nickname:
        nickname = input("Nickname cannot be empty. Choose your nickname: ").strip()

    # socket: create an IPv4 TCP client socket and connect to the server.
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect((SERVER_HOST, SERVER_PORT))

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
