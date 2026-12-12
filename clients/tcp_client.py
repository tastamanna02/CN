"""Phase 1: Raw TCP terminal chat client."""

import os
import socket
import threading

from dotenv import load_dotenv

load_dotenv()

_raw_host = os.getenv("HOST", "127.0.0.1").strip()
# Clients cannot connect to 0.0.0.0 on Windows; map wildcard bind address to loopback.
SERVER_HOST = "127.0.0.1" if _raw_host in ("", "0.0.0.0") else _raw_host
SERVER_PORT = int(os.getenv("TCP_PORT", "55555"))


def receive(client: socket.socket, nickname: str, stop_event: threading.Event) -> None:
    """Receive loop: respond to NICK handshake or print incoming chat messages."""
    while not stop_event.is_set():
        try:
            # recv: read up to 1024 UTF-8 bytes from the server.
            message = client.recv(1024).decode("utf-8")
            if not message:
                print("\n[DISCONNECTED] Server closed the connection.")
                stop_event.set()
                client.close()
                break

            if message == "NICK":
                # send: reply to the server's nickname prompt.
                client.send(nickname.encode("utf-8"))
            else:
                print(message)
        except OSError:
            if not stop_event.is_set():
                print("\n[ERROR] Connection to server lost.")
            stop_event.set()
            try:
                client.close()
            except OSError:
                pass
            break


def write(client: socket.socket, nickname: str, stop_event: threading.Event) -> None:
    """Write loop: read user input and send formatted chat messages."""
    while not stop_event.is_set():
        try:
            text = input()
            if stop_event.is_set():
                break
            if not text.strip():
                continue
            message = f"{nickname}: {text}"
            client.send(message.encode("utf-8"))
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
        target=write, args=(client, nickname, stop_event), daemon=True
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
