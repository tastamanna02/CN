"""Shared thread-safe ChatHub managing TCP and WebSocket connections."""

import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from app import protocol


@dataclass
class Connection:
    """Represents a single connected client (TCP or WebSocket)."""

    conn_id: str
    nickname: str
    room: str
    kind: str  # "TCP" or "WS"
    send: Callable[[bytes], None]
    remote_addr: str
    connected_at: float = field(default_factory=time.time)
    bytes_in: int = 0
    bytes_out: int = 0


class ChatHub:
    """Thread-safe central registry for clients, rooms, and message routing."""

    def __init__(self) -> None:
        # Lock protects all reads/writes to self.connections across threads.
        self._lock = threading.Lock()
        self.connections: dict[str, Connection] = {}

    def add(
        self,
        nickname: str,
        kind: str,
        send: Callable[[bytes], None],
        remote_addr: str,
        room: str = "general",
    ) -> Connection | None:
        """Register a new connection if nickname is not already taken.

        Returns the created Connection, or None if the nickname is a duplicate.
        """
        with self._lock:
            for existing in self.connections.values():
                if existing.nickname.lower() == nickname.lower():
                    return None
            conn_id = uuid.uuid4().hex[:12]
            conn = Connection(
                conn_id=conn_id,
                nickname=nickname,
                room=room,
                kind=kind,
                send=send,
                remote_addr=remote_addr,
            )
            self.connections[conn_id] = conn
            return conn

    def remove(self, conn_id: str) -> Connection | None:
        """Remove and return a connection by ID, or None if not present."""
        with self._lock:
            return self.connections.pop(conn_id, None)

    def _encode(self, msg: bytes | dict[str, Any]) -> bytes:
        if isinstance(msg, bytes):
            return msg
        msg_type = str(msg.get("type", "chat"))
        fields = {k: v for k, v in msg.items() if k != "type"}
        return protocol.build(msg_type, **fields)

    def broadcast(self, room: str, msg: bytes | dict[str, Any]) -> None:
        """Send a framed message to every connection in the given room."""
        payload = self._encode(msg)
        with self._lock:
            targets = [c for c in self.connections.values() if c.room == room]

        for conn in targets:
            try:
                conn.send(payload)
                with self._lock:
                    conn.bytes_out += len(payload)
            except Exception:
                # Broken connections are cleaned up by their own handler thread.
                pass

    def send_to(self, nickname: str, msg: bytes | dict[str, Any]) -> bool:
        """Send a framed message directly to one user by nickname."""
        payload = self._encode(msg)
        with self._lock:
            target = next(
                (c for c in self.connections.values() if c.nickname.lower() == nickname.lower()),
                None,
            )
        if target is None:
            return False
        try:
            target.send(payload)
            with self._lock:
                target.bytes_out += len(payload)
            return True
        except Exception:
            return False

    def online_users(self, room: str | None = None) -> list[str]:
        """Return a sorted list of online nicknames (optionally filtered by room)."""
        with self._lock:
            users = [
                c.nickname
                for c in self.connections.values()
                if room is None or c.room == room
            ]
        return sorted(users)


# Shared singleton hub used by both the TCP server and WebSocket server.
hub = ChatHub()
