"""Shared thread-safe ChatHub managing TCP and WebSocket connections."""

import secrets
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from app import auth, config, crypto, db, netstats, protocol
from app.filetransfer import file_manager
from app.ratelimit import check_message_length, rate_limiter


@dataclass
class Connection:
    """Represents a single connected client (TCP or WebSocket)."""

    conn_id: str
    nickname: str
    room: str
    kind: str  # "TCP" or "WS"
    send: Callable[[bytes], None]
    remote_addr: str
    user_id: int = 0
    display_name: str = ""
    is_admin: bool = False
    close: Callable[[], None] = field(default=lambda: None)
    connected_at: float = field(default_factory=time.time)
    last_pong: float = field(default_factory=time.time)
    last_ping_sent: float | None = None
    latency_ms: float | None = None
    bytes_in: int = 0
    bytes_out: int = 0
    aes_key: bytes | None = None
    encryption_enabled: bool = field(default_factory=lambda: config.ENABLE_ENCRYPTION)


class ChatHub:
    """Thread-safe central registry for clients, rooms, and message routing."""

    def __init__(self) -> None:
        # Lock protects all reads/writes to self.connections across threads.
        self._lock = threading.Lock()
        self.connections: dict[str, Connection] = {}
        self._typing_last: dict[tuple[int, str], float] = {}
        self._typing_timers: dict[tuple[int, str], threading.Timer] = {}

    def nickname_taken(self, name: str) -> bool:
        """Return True if a connected client already uses the given nickname."""
        normalized = name.strip().lower()
        with self._lock:
            return any(
                c.nickname.lower() == normalized for c in self.connections.values()
            )

    def add(
        self,
        nickname: str,
        kind: str,
        send: Callable[[bytes], None],
        remote_addr: str,
        room: str = "",
        is_admin: bool = False,
        close: Callable[[], None] | None = None,
        display_name: str = "",
        user_id: int = 0,
    ) -> Connection:
        """Register a new connection; newest login replaces any existing session atomically."""
        replaced: list[Connection] = []
        norm = nickname.strip().lower()
        with self._lock:
            for existing_id, existing in list(self.connections.items()):
                if existing.nickname.lower() == norm or (user_id and existing.user_id == user_id):
                    replaced.append(self.connections.pop(existing_id))
            conn_id = uuid.uuid4().hex[:12]
            conn = Connection(
                conn_id=conn_id,
                nickname=nickname,
                room=room,
                kind=kind,
                send=send,
                remote_addr=remote_addr,
                user_id=user_id,
                display_name=display_name or nickname,
                is_admin=is_admin,
                close=close or (lambda: None),
            )
            self.connections[conn_id] = conn

        for old_conn in replaced:
            rate_limiter.remove(old_conn.conn_id)
            try:
                old_conn.send(
                    protocol.build(
                        "signed_out_elsewhere",
                        text="You were signed out because your account signed in on another device.",
                    )
                )
            except Exception:
                pass
            try:
                old_conn.close()
            except Exception:
                pass
            netstats.record("close", f'reason="signed_out_elsewhere" ({old_conn.nickname})')
        return conn

    def remove(self, conn_id: str) -> Connection | None:
        """Remove and return a connection by ID, or None if not present."""
        rate_limiter.remove(conn_id)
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

        sent_count = 0
        for conn in targets:
            try:
                conn.send(payload)
                with self._lock:
                    conn.bytes_out += len(payload)
                sent_count += 1
            except Exception:
                # Broken connections are cleaned up by their own handler thread.
                pass

        if sent_count > 0:
            netstats.record("send", f"{len(payload)} bytes to {sent_count} clients (#{room})")

    def broadcast_all(self, msg: bytes | dict[str, Any]) -> None:
        """Send a framed message to every connected client across all rooms (one-to-many)."""
        payload = self._encode(msg)
        with self._lock:
            targets = list(self.connections.values())

        for conn in targets:
            try:
                conn.send(payload)
                with self._lock:
                    conn.bytes_out += len(payload)
            except Exception:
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

    def online_user_details(self, room: str | None = None) -> list[dict[str, Any]]:
        """Return sorted user metadata dicts ({nickname, kind, room, is_admin}) for UI tags."""
        with self._lock:
            details = [
                {
                    "nickname": c.nickname,
                    "display_name": c.display_name or c.nickname,
                    "kind": c.kind,
                    "room": c.room,
                    "is_admin": c.is_admin,
                }
                for c in self.connections.values()
                if room is None or c.room == room
            ]
        return sorted(details, key=lambda u: u["nickname"].lower())

    def move_room(self, conn_id: str, new_room: str) -> tuple[str, str] | None:
        """Move a connection to a new room under the lock, returning (old_room, new_room)."""
        with self._lock:
            conn = self.connections.get(conn_id)
            if conn is None:
                return None
            old_room = conn.room
            conn.room = new_room
            return old_room, new_room

    def room_counts(self) -> list[dict[str, Any]]:
        """Return a list of {room, count} for default and active rooms."""
        counts: dict[str, int] = {"general": 0, "networking": 0, "lab": 0}
        with self._lock:
            for conn in self.connections.values():
                counts[conn.room] = counts.get(conn.room, 0) + 1
        return [
            {"room": r, "count": counts[r]}
            for r in sorted(counts.keys(), key=lambda name: (name != "general", name))
        ]

    def notify_presence(self, user_id: int, username: str, online: bool) -> None:
        """Send presence updates ONLY to accepted contacts and fellow group members."""
        if not user_id:
            return
        recipients: set[str] = set()
        for c in db.get_contacts(user_id):
            if not db.is_blocked_either(user_id, c["id"]):
                recipients.add(c["username"])
        for r in db.get_user_rooms(user_id):
            for m in db.get_room_members(r["id"]):
                if m["id"] != user_id:
                    recipients.add(m["username"])

        payload = protocol.build("presence", username=username, online=online)
        for target_name in recipients:
            self.send_to(target_name, payload)

    def send_to_room_members(
        self,
        room_id: int,
        room_name: str,
        text: str,
        sender_conn: Connection | None = None,
        **fields: Any,
    ) -> list[Connection]:
        """Deliver a group message ONLY to current members of room_id; return recipients."""
        members = {m["username"].lower() for m in db.get_room_members(room_id)}
        with self._lock:
            targets = [c for c in self.connections.values() if c.nickname.lower() in members]

        sent_count = 0
        last_len = 0
        delivered_to: list[Connection] = []
        for conn in targets:
            payload = self._build_chat_for_recipient(conn, "chat", text, room=room_name, room_id=room_id, **fields)
            last_len = len(payload)
            try:
                conn.send(payload)
                with self._lock:
                    conn.bytes_out += last_len
                sent_count += 1
                if sender_conn is None or conn.user_id != sender_conn.user_id:
                    delivered_to.append(conn)
            except Exception:
                pass
        if sent_count > 0:
            netstats.record("send", f"{last_len} bytes to {sent_count} members (#{room_name})")
        return delivered_to

    def broadcast_users(self, room: str) -> None:
        """No-op in privacy-first mode (global user lists are never broadcast)."""
        return

    def disconnect_user(self, nickname: str, reason: str = "logout") -> bool:
        """Disconnect any active connection for nickname (e.g. on HTTP logout)."""
        norm = nickname.strip().lower()
        removed: list[Connection] = []
        with self._lock:
            for cid, c in list(self.connections.items()):
                if c.nickname.lower() == norm:
                    removed.append(self.connections.pop(cid))
        for c in removed:
            rate_limiter.remove(c.conn_id)
            try:
                c.close()
            except Exception:
                pass
            netstats.record("close", f'reason="{reason}" ({c.nickname})')
            self.notify_presence(c.user_id, c.nickname, False)
        return bool(removed)

    def kick_user(
        self,
        nickname: str,
        reason: str = "You were kicked by an admin",
        broadcast_text: str | None = None,
    ) -> bool:
        """Remove a user by nickname, notify them, close their socket, and broadcast."""
        with self._lock:
            target = next(
                (c for c in self.connections.values() if c.nickname.lower() == nickname.lower()),
                None,
            )
            if target is None or target.conn_id not in self.connections:
                return False
            self.connections.pop(target.conn_id, None)

        try:
            target.send(protocol.build("kicked", text=reason))
        except Exception:
            pass
        try:
            target.close()
        except Exception:
            pass

        netstats.record("close", f'reason="kicked" ({target.nickname})')
        self.notify_presence(target.user_id, target.nickname, False)
        notice = broadcast_text or f"{target.nickname} was kicked by an admin"
        self.broadcast(
            target.room,
            protocol.build(
                "leave",
                sender=target.nickname,
                kind=target.kind,
                room=target.room,
                text=notice,
            ),
        )
        self.broadcast_users(target.room)
        return True

    def switch_room(self, conn: Connection, new_room: str) -> None:
        """Move a client to new_room, send room history, and update both rooms."""
        target_room = new_room.strip() or "general"
        if target_room == conn.room:
            return
        moved = self.move_room(conn.conn_id, target_room)
        if moved is None:
            return
        old_room, _ = moved
        self.broadcast(
            old_room,
            protocol.build(
                "leave",
                sender=conn.nickname,
                kind=conn.kind,
                room=old_room,
                text=f"{conn.nickname} left #{old_room}",
            ),
        )
        self.broadcast_users(old_room)
        conn.send(
            protocol.build(
                "hello",
                sender="server",
                room=target_room,
                text=f"Joined #{target_room}",
                users=self.online_user_details(target_room),
                rooms=self.room_counts(),
                history=db.get_recent_messages(target_room, 50),
            )
        )
        self.broadcast(
            target_room,
            protocol.build(
                "join",
                sender=conn.nickname,
                kind=conn.kind,
                room=target_room,
                text=f"{conn.nickname} joined #{target_room}",
            ),
        )
        self.broadcast_users(target_room)

    def _build_chat_for_recipient(
        self, target: Connection, msg_type: str, text: str, **fields: Any
    ) -> bytes:
        """Build a chat/pm frame with CRC32 checksum and AES-GCM encryption if enabled."""
        crc = protocol.compute_crc32(text)
        if target.encryption_enabled and target.aes_key is not None:
            enc = crypto.encrypt_aes_gcm(target.aes_key, text)
            return protocol.build(
                msg_type, enc=True, nonce=enc["nonce"], ct=enc["ct"], crc=crc, **fields
            )
        return protocol.build(msg_type, enc=False, text=text, crc=crc, **fields)

    def broadcast_chat(self, room: str, text: str, **fields: Any) -> None:
        """Broadcast a chat message to room, encrypting per-client when AES key is active."""
        with self._lock:
            targets = [c for c in self.connections.values() if c.room == room]

        sent_count = 0
        last_len = 0
        for conn in targets:
            payload = self._build_chat_for_recipient(conn, "chat", text, room=room, **fields)
            last_len = len(payload)
            try:
                conn.send(payload)
                with self._lock:
                    conn.bytes_out += last_len
                sent_count += 1
            except Exception:
                pass

        if sent_count > 0:
            netstats.record("send", f"{last_len} bytes to {sent_count} clients (#{room})")

    def send_private_message(
        self,
        conn: Connection,
        recipient: str,
        text: str,
        reply_to_id: int | None = None,
        client_msg_id: str | None = None,
    ) -> None:
        """Deliver a one-to-one private message ONLY between accepted, unblocked contacts."""
        target_name = recipient.strip()
        if not target_name or not text.strip():
            err = "Usage: /msg <nickname> <text>"
            conn.send(protocol.build("error", text=err, message=err))
            return

        target_user = db.get_user_by_username(target_name)
        if target_user is None or not db.are_contacts(conn.user_id, target_user["id"]):
            err = "You can only message accepted contacts."
            conn.send(protocol.build("error", text=err, message=err))
            return

        if db.is_blocked_either(conn.user_id, target_user["id"]):
            err = "Cannot send message: user is blocked."
            conn.send(protocol.build("error", text=err, message=err))
            return

        dm_key = db.dm_room_key(conn.nickname, target_user["username"])
        quote = None
        if reply_to_id is not None:
            quote = db.build_reply_quote(reply_to_id, dm_key)
            if quote is None:
                err = "Cannot reply to that message."
                conn.send(protocol.build("error", text=err, message=err))
                return

        ts = time.time()
        rec = db.save_message(
            dm_key,
            conn.nickname,
            text,
            ts,
            reply_to_id=quote["id"] if quote else None,
            client_msg_id=client_msg_id,
        )
        msg_id = rec["id"]
        if client_msg_id:
            conn.send(protocol.build("ack", client_msg_id=client_msg_id, id=msg_id, status="sent"))
        if rec.get("duplicate"):
            return

        with self._lock:
            target = next(
                (c for c in self.connections.values() if c.nickname.lower() == target_user["username"].lower()),
                None,
            )

        if target is not None:
            try:
                payload_target = self._build_chat_for_recipient(
                    target,
                    "pm",
                    text,
                    id=msg_id,
                    reply_to=quote,
                    client_msg_id=client_msg_id,
                    sender=conn.nickname,
                    kind=conn.kind,
                    to=target_user["username"],
                    ts=ts,
                )
                target.send(payload_target)
                with self._lock:
                    target.bytes_out += len(payload_target)
                if db.mark_message_delivered(msg_id, target_user["id"], ts):
                    conn.send(
                        protocol.build(
                            "delivered",
                            message_id=msg_id,
                            user=target_user["username"],
                            to=target_user["username"],
                        )
                    )
            except Exception:
                pass

        if target is None or target.conn_id != conn.conn_id:
            payload_sender = self._build_chat_for_recipient(
                conn,
                "pm",
                text,
                id=msg_id,
                reply_to=quote,
                client_msg_id=client_msg_id,
                sender=conn.nickname,
                kind=conn.kind,
                to=target_user["username"],
                ts=ts,
            )
            conn.send(payload_sender)
            with self._lock:
                conn.bytes_out += len(payload_sender)

    def _handle_command(self, conn: Connection, raw_cmd: str, room_name: str = "") -> None:
        """Parse and execute slash commands strictly on the server."""
        parts = raw_cmd.strip().split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd == "/msg":
            msg_parts = arg.split(maxsplit=1)
            if len(msg_parts) < 2:
                err = "Usage: /msg <username> <text>"
                conn.send(protocol.build("error", text=err, message=err))
                return
            self.send_private_message(conn, msg_parts[0], msg_parts[1])
            return

        if cmd == "/contacts":
            contacts = db.get_contacts(conn.user_id)
            lines = [f"{c['username']} ({'online' if self.nickname_taken(c['username']) else 'offline'})" for c in contacts]
            conn.send(protocol.build("system", text="Contacts: " + (", ".join(lines) if lines else "none")))
            return

        if cmd == "/add":
            if not arg:
                conn.send(protocol.build("error", text="Usage: /add <username>"))
                return
            target = db.get_user_by_username(arg)
            if target is None or target["id"] == conn.user_id or db.is_blocked_either(conn.user_id, target["id"]) or target.get("find_mode") != "anyone_with_username":
                conn.send(protocol.build("error", text="No user found"))
                return
            outcome, req_data = db.create_contact_request(conn.user_id, target["id"])
            if outcome == "auto_accepted":
                conn.send(protocol.build("contact_added", username=target["username"], display_name=target["display_name"], online=self.nickname_taken(target["username"])))
                self.send_to(target["username"], protocol.build("contact_added", username=conn.nickname, display_name=conn.display_name, online=True))
            elif outcome == "created":
                self.send_to(target["username"], protocol.build("contact_request", id=req_data["id"], username=conn.nickname, display_name=conn.display_name))
                conn.send(protocol.build("system", text=f"Contact request sent to {target['username']}."))
            else:
                conn.send(protocol.build("system", text=f"Status: {outcome}"))
            return

        if cmd == "/requests":
            reqs = db.get_requests_for_user(conn.user_id)
            inc = ", ".join(r["username"] for r in reqs["incoming"]) or "none"
            out = ", ".join(r["username"] for r in reqs["outgoing"]) or "none"
            conn.send(protocol.build("system", text=f"Incoming: {inc} | Outgoing: {out}"))
            return

        if cmd in ("/accept", "/decline"):
            if not arg:
                conn.send(protocol.build("error", text=f"Usage: {cmd} <username>"))
                return
            reqs = db.get_requests_for_user(conn.user_id)
            match = next((r for r in reqs["incoming"] if r["username"].lower() == arg.lower()), None)
            if match is None:
                conn.send(protocol.build("error", text=f"No pending request from '{arg}'."))
                return
            action = "accept" if cmd == "/accept" else "decline"
            resolved = db.resolve_contact_request(match["id"], conn.user_id, action)
            if resolved and action == "accept":
                conn.send(protocol.build("contact_added", username=match["username"], display_name=match["display_name"], online=self.nickname_taken(match["username"])))
                self.send_to(match["username"], protocol.build("contact_added", username=conn.nickname, display_name=conn.display_name, online=True))
            else:
                conn.send(protocol.build("system", text=f"Request from {arg} declined."))
            return

        if cmd == "/rooms":
            rooms = db.get_user_rooms(conn.user_id)
            names = [f"#{r['name']} ({r['visibility']}, {r['member_count']})" for r in rooms]
            conn.send(protocol.build("system", text="Your groups: " + (", ".join(names) if names else "none")))
            return

        if cmd == "/create":
            if not arg:
                conn.send(protocol.build("error", text="Usage: /create <roomname>"))
                return
            room = db.create_room(arg, conn.user_id, visibility="private")
            if room is None:
                conn.send(protocol.build("error", text="A group with that name already exists."))
                return
            with self._lock:
                conn.room = room["name"]
            conn.send(protocol.build("room_added", room=room))
            conn.send(protocol.build("system", text=f"Created and opened private group #{room['name']}."))
            return

        if cmd == "/invite":
            raw_token = secrets.token_urlsafe(24)
            expires_at = time.time() + 24 * 60 * 60
            if arg:
                room = db.get_room_by_name(arg)
                if room is None or db.get_room_member_role(room["id"], conn.user_id) not in ("owner", "admin"):
                    conn.send(protocol.build("error", text="Only group owner/admin can invite."))
                    return
                db.create_invite(auth.hash_token(raw_token), "room", room["id"], conn.user_id, expires_at, max_uses=20)
                conn.send(protocol.build("system", text=f"Group invite for #{room['name']}: /invite/{raw_token} (code: {raw_token})"))
            else:
                db.revoke_user_invites("user", conn.user_id, conn.user_id)
                db.create_invite(auth.hash_token(raw_token), "user", conn.user_id, conn.user_id, expires_at, max_uses=20)
                conn.send(protocol.build("system", text=f"Contact invite: /invite/{raw_token} (code: {raw_token})"))
            return

        if cmd == "/accept-invite":
            if not arg:
                conn.send(protocol.build("error", text="Usage: /accept-invite <token>"))
                return
            tok = arg.split("/invite/", 1)[1].strip("/ ") if "/invite/" in arg else arg.strip("/ ")
            thash = auth.hash_token(tok)
            inv = db.get_invite_by_hash(thash)
            if inv is None or inv["revoked"] or inv["expires_at"] <= time.time() or inv["uses"] >= inv["max_uses"]:
                conn.send(protocol.build("error", text="Invite is invalid, expired, or used up."))
                return
            if inv["kind"] == "user":
                target = db.get_user_by_id(inv["target_id"])
                if target is None or target["id"] == conn.user_id or db.is_blocked_either(conn.user_id, target["id"]):
                    conn.send(protocol.build("error", text="Cannot redeem this invite."))
                    return
                db.add_contact_pair(conn.user_id, target["id"])
                db.increment_invite_use(thash)
                conn.send(protocol.build("contact_added", username=target["username"], display_name=target["display_name"], online=self.nickname_taken(target["username"])))
                self.send_to(target["username"], protocol.build("contact_added", username=conn.nickname, display_name=conn.display_name, online=True))
            else:
                room = db.get_room_by_id(inv["target_id"])
                if room is None:
                    conn.send(protocol.build("error", text="Group no longer exists."))
                    return
                db.add_room_member(room["id"], conn.user_id, role="member")
                db.increment_invite_use(thash)
                with self._lock:
                    conn.room = room["name"]
                conn.send(protocol.build("room_added", room=room))
                conn.send(protocol.build("system", text=f"Joined group #{room['name']}."))
            return

        if cmd == "/room":
            rparts = arg.split(maxsplit=1)
            if len(rparts) < 2:
                conn.send(protocol.build("error", text="Usage: /room <roomname> <text>"))
                return
            room = db.get_room_by_name(rparts[0])
            if room is None or db.get_room_member_role(room["id"], conn.user_id) is None:
                conn.send(protocol.build("error", text="You are not a member of that group."))
                return
            ts = time.time()
            db.save_message(room["name"], conn.nickname, rparts[1], ts)
            self.send_to_room_members(room["id"], room["name"], rparts[1], sender=conn.nickname, kind=conn.kind, ts=ts)
            return

        if cmd == "/open":
            if not arg:
                conn.send(protocol.build("error", text="Usage: /open <roomname>"))
                return
            room = db.get_room_by_name(arg)
            if room is None or db.get_room_member_role(room["id"], conn.user_id) is None:
                conn.send(protocol.build("error", text="You are not a member of that group."))
                return
            with self._lock:
                conn.room = room["name"]
            conn.send(protocol.build("system", text=f"Active group set to #{room['name']}."))
            return

        if cmd == "/announce":
            if not arg:
                err = "Usage: /announce <text>"
                conn.send(protocol.build("error", text=err, message=err))
                return
            target_room_name = room_name or conn.room
            room = db.get_room_by_name(target_room_name) if target_room_name else None
            if room is None:
                err = "Open a group first to send a group announcement."
                conn.send(protocol.build("error", text=err, message=err))
                return
            role = db.get_room_member_role(room["id"], conn.user_id)
            if role not in ("owner", "admin"):
                err = "Only group owners or admins can announce in this group."
                conn.send(protocol.build("error", text=err, message=err))
                return
            ann = protocol.build(
                "announce",
                sender=conn.nickname,
                room=room["name"],
                room_id=room["id"],
                text=arg,
                ts=time.time(),
            )
            for m in db.get_room_members(room["id"]):
                self.send_to(m["username"], ann)
            return

        # Global admin-only moderation commands:
        if not conn.is_admin:
            err = "Commands can only be executed by admin"
            conn.send(protocol.build("error", text=err, message=err))
            return

        if cmd == "/kick":
            if not arg:
                conn.send(protocol.build("error", text="Usage: /kick <username>", message="Usage: /kick <username>"))
                return
            if arg.lower() == conn.nickname.lower():
                conn.send(protocol.build("error", text="Cannot kick yourself.", message="Cannot kick yourself."))
                return
            if not self.kick_user(arg):
                msg = f"User '{arg}' is not online."
                conn.send(protocol.build("error", text=msg, message=msg))
        elif cmd == "/ban":
            if not arg:
                conn.send(protocol.build("error", text="Usage: /ban <username>", message="Usage: /ban <username>"))
                return
            if arg.lower() == conn.nickname.lower():
                conn.send(protocol.build("error", text="Cannot ban yourself.", message="Cannot ban yourself."))
                return
            db.add_ban(arg)
            kicked = self.kick_user(
                arg,
                reason="This account is banned",
                broadcast_text=f"{arg} was banned by an admin",
            )
            if not kicked:
                conn.send(
                    protocol.build("hello", sender="server", text=f"Banned offline user '{arg}'.")
                )
        else:
            msg = f"Unknown or disabled command: {cmd}"
            conn.send(protocol.build("error", text=msg, message=msg))

    def dispatch(self, conn: Connection, msg: dict[str, Any]) -> None:
        """Handle a parsed protocol message from either a TCP or WebSocket client."""
        msg_type = msg["type"]

        if not rate_limiter.allow(conn.conn_id, is_admin=conn.is_admin, msg_type=msg_type):
            err = f"Rate limit exceeded ({config.RATE_LIMIT_PER_SEC} msg/sec). Message dropped."
            conn.send(protocol.build("error", text=err, message=err))
            return

        if msg_type == "key":
            enc_key = str(msg.get("enc_key", "")).strip()
            if not enc_key:
                conn.send(protocol.build("error", text="Missing enc_key.", message="Missing enc_key."))
                return
            try:
                aes_key = crypto.decrypt_session_key(enc_key)
                if len(aes_key) != 32:
                    raise ValueError("AES key must be 32 bytes.")
                with self._lock:
                    conn.aes_key = aes_key
                conn.send(protocol.build("key_ack", enabled=conn.encryption_enabled))
            except Exception as exc:
                err = f"Key exchange failed: {exc}"
                conn.send(protocol.build("error", text=err, message=err))
            return

        if msg_type == "enc_toggle":
            enabled = bool(msg.get("enabled", True))
            with self._lock:
                conn.encryption_enabled = enabled
            conn.send(protocol.build("key_ack", enabled=enabled))
            return

        if msg_type == "chat":
            if msg.get("enc"):
                if conn.aes_key is None:
                    err = "Encrypted message received before key exchange."
                    conn.send(protocol.build("error", text=err, message=err))
                    return
                try:
                    text = crypto.decrypt_aes_gcm(
                        conn.aes_key, str(msg.get("nonce", "")), str(msg.get("ct", ""))
                    ).strip()
                except Exception:
                    err = "AES-GCM decryption failed."
                    conn.send(protocol.build("error", text=err, message=err))
                    return
            else:
                text = str(msg.get("text", "")).strip()
            if not text:
                return
            if not conn.is_admin and not check_message_length(text):
                err = f"Message exceeds MAX_MESSAGE_LEN ({config.MAX_MESSAGE_LEN} chars)."
                conn.send(protocol.build("error", text=err, message=err))
                return
            if "crc" in msg and not protocol.verify_crc32(text, msg.get("crc")):
                print(f"[CRC MISMATCH] Dropped message from {conn.nickname}")
                netstats.record("error", f"CRC32 mismatch from {conn.nickname} — dropped")
                err = "CRC32 checksum mismatch; message dropped."
                conn.send(protocol.build("error", text=err, message=err))
                return
            if text.startswith("/"):
                self._handle_command(conn, text, room_name=str(msg.get("room", "")).strip())
                return
            reply_to_raw = msg.get("reply_to")
            reply_to_id = int(reply_to_raw) if isinstance(reply_to_raw, int) or (isinstance(reply_to_raw, str) and reply_to_raw.isdigit()) else None
            client_msg_id = str(msg.get("client_msg_id", "")).strip() or None
            target_user = msg.get("to")
            if isinstance(target_user, str) and target_user.strip():
                self.send_private_message(
                    conn,
                    target_user.strip(),
                    text,
                    reply_to_id=reply_to_id,
                    client_msg_id=client_msg_id,
                )
            else:
                target_room_name = str(msg.get("room", "")).strip() or conn.room
                room = db.get_room_by_name(target_room_name) if target_room_name else None
                if room is None or db.get_room_member_role(room["id"], conn.user_id) is None:
                    err = "You are not a member of that group."
                    conn.send(protocol.build("error", text=err, message=err))
                    return
                quote = None
                if reply_to_id is not None:
                    quote = db.build_reply_quote(reply_to_id, room["name"])
                    if quote is None:
                        err = "Cannot reply to that message."
                        conn.send(protocol.build("error", text=err, message=err))
                        return
                ts = time.time()
                rec = db.save_message(
                    room["name"],
                    conn.nickname,
                    text,
                    ts,
                    reply_to_id=quote["id"] if quote else None,
                    client_msg_id=client_msg_id,
                )
                msg_id = rec["id"]
                if client_msg_id:
                    conn.send(protocol.build("ack", client_msg_id=client_msg_id, id=msg_id, status="sent"))
                if rec.get("duplicate"):
                    return
                delivered_conns = self.send_to_room_members(
                    room["id"],
                    room["name"],
                    text,
                    sender_conn=conn,
                    id=msg_id,
                    reply_to=quote,
                    client_msg_id=client_msg_id,
                    sender=conn.nickname,
                    kind=conn.kind,
                    ts=ts,
                )
                for dc in delivered_conns:
                    if db.mark_message_delivered(msg_id, dc.user_id, ts):
                        conn.send(
                            protocol.build(
                                "delivered",
                                message_id=msg_id,
                                user=dc.nickname,
                                room=room["name"],
                            )
                        )
        elif msg_type == "pm":
            target_user = str(msg.get("to", "")).strip()
            text = str(msg.get("text", "")).strip()
            reply_to_raw = msg.get("reply_to")
            reply_to_id = int(reply_to_raw) if isinstance(reply_to_raw, int) or (isinstance(reply_to_raw, str) and reply_to_raw.isdigit()) else None
            client_msg_id = str(msg.get("client_msg_id", "")).strip() or None
            self.send_private_message(conn, target_user, text, reply_to_id=reply_to_id, client_msg_id=client_msg_id)
        elif msg_type == "read":
            sender_u = db.get_user_by_id(conn.user_id)
            if not sender_u or not sender_u.get("send_read_receipts", True):
                return
            try:
                up_to = int(msg.get("up_to_message_id", 0) or 0)
            except (TypeError, ValueError):
                return
            if up_to <= 0:
                return
            to_user = msg.get("to")
            if isinstance(to_user, str) and to_user.strip():
                tuser = db.get_user_by_username(to_user.strip())
                if tuser and db.are_contacts(conn.user_id, tuser["id"]) and not db.is_blocked_either(conn.user_id, tuser["id"]):
                    dm_key = db.dm_room_key(conn.nickname, tuser["username"])
                    marked = db.mark_messages_read_up_to(dm_key, conn.user_id, conn.nickname, up_to)
                    if marked and tuser.get("send_read_receipts", True):
                        self.send_to(
                            tuser["username"],
                            protocol.build(
                                "read",
                                message_ids=[m[0] for m in marked],
                                up_to=up_to,
                                user=conn.nickname,
                                to=conn.nickname,
                            ),
                        )
            else:
                rname = str(msg.get("room", "")).strip()
                room = db.get_room_by_name(rname) if rname else None
                if room and db.get_room_member_role(room["id"], conn.user_id) is not None:
                    marked = db.mark_messages_read_up_to(room["name"], conn.user_id, conn.nickname, up_to)
                    for mid, orig_sender in marked:
                        orig_u = db.get_user_by_username(orig_sender)
                        if orig_u and not orig_u.get("send_read_receipts", True):
                            continue
                        rec_status = db.get_message_receipt_status(mid, orig_sender, is_group=True, room_id=room["id"])
                        self.send_to(
                            orig_sender,
                            protocol.build(
                                "read",
                                message_id=mid,
                                message_ids=[mid],
                                up_to=mid,
                                user=conn.nickname,
                                display_name=conn.display_name,
                                room=room["name"],
                                all_read=(rec_status["status"] == "read"),
                                read_by=rec_status["read_by"],
                            ),
                        )
        elif msg_type == "cmd":
            cmd_name = str(msg.get("cmd", "")).strip()
            target = str(msg.get("target", "")).strip()
            raw = f"/{cmd_name} {target}".strip() if cmd_name else ""
            self._handle_command(conn, raw, room_name=str(msg.get("room", "")).strip())
        elif msg_type == "join":
            err = "Free room joining is disabled. Use an invite or join a public group."
            conn.send(protocol.build("error", text=err, message=err))
        elif msg_type == "file_start":
            file_id = str(msg.get("file_id", "")).strip()
            filename = str(msg.get("filename", "")).strip()
            size = int(msg.get("size", 0))
            ok, result = file_manager.handle_start(conn.nickname, conn.room, file_id, filename, size)
            if ok:
                conn.send(protocol.build("file_ack", file_id=result, seq=-1, ok=True))
            else:
                conn.send(protocol.build("error", text=result, message=result))
        elif msg_type == "file_chunk":
            file_id = str(msg.get("file_id", "")).strip()
            seq = int(msg.get("seq", -1))
            data_b64 = str(msg.get("data", ""))
            crc = int(msg.get("crc", 0))
            ok, reason = file_manager.handle_chunk(file_id, seq, data_b64, crc)
            if ok:
                conn.send(protocol.build("file_ack", file_id=file_id, seq=seq, ok=True))
            else:
                conn.send(
                    protocol.build("file_ack", file_id=file_id, seq=seq, ok=False, nack=True, reason=reason)
                )
        elif msg_type == "file_end":
            file_id = str(msg.get("file_id", "")).strip()
            sha256 = str(msg.get("sha256", "")).strip()
            ok, result = file_manager.handle_end(file_id, sha256)
            if ok and isinstance(result, dict):
                conn.send(protocol.build("file_ack", file_id=file_id, seq=-2, ok=True, saved=result["filename"]))
                self.broadcast(
                    conn.room,
                    protocol.build(
                        "file",
                        sender=conn.nickname,
                        kind=conn.kind,
                        room=conn.room,
                        filename=result["filename"],
                        size=result["size"],
                        sha256=result["sha256"],
                        ts=time.time(),
                    ),
                )
            else:
                err = str(result)
                conn.send(protocol.build("error", text=err, message=err))
        elif msg_type == "ping":
            conn.send(protocol.build("pong"))
        elif msg_type == "typing":
            self._handle_typing(conn, msg)
        elif msg_type == "pong":
            now = time.time()
            with self._lock:
                conn.last_pong = now
                if conn.last_ping_sent is not None:
                    conn.latency_ms = round((now - conn.last_ping_sent) * 1000.0, 1)
        else:
            conn.send(protocol.build("error", message=f"Unsupported message type: {msg_type}"))

    def _handle_typing(self, conn: Connection, msg: dict[str, Any]) -> None:
        """Throttle typing events (3s), enforce privacy toggles, and auto-expire after 5s."""
        sender_u = db.get_user_by_id(conn.user_id)
        if not sender_u or not sender_u.get("send_typing", True):
            return
        state = "stop" if str(msg.get("state", "start")).lower() == "stop" else "start"
        to_user = msg.get("to")
        if isinstance(to_user, str) and to_user.strip():
            tuser = db.get_user_by_username(to_user.strip())
            if not tuser or not db.are_contacts(conn.user_id, tuser["id"]) or db.is_blocked_either(conn.user_id, tuser["id"]):
                return
            if not tuser.get("send_typing", True):
                return
            conv_key = f"dm:{tuser['username'].lower()}"
            targets = [tuser["username"]]
            pkt_fields = {
                "from": conn.nickname,
                "sender": conn.nickname,
                "user": conn.nickname,
                "display_name": conn.display_name,
                "to": tuser["username"],
                "state": state,
            }
        else:
            rname = str(msg.get("room", "")).strip()
            room = db.get_room_by_name(rname) if rname else None
            if not room or db.get_room_member_role(room["id"], conn.user_id) is None:
                return
            conv_key = f"room:{room['id']}"
            targets = []
            for m in db.get_room_members(room["id"]):
                if m["id"] != conn.user_id:
                    mu = db.get_user_by_id(m["id"])
                    if mu and mu.get("send_typing", True):
                        targets.append(m["username"])
            pkt_fields = {
                "room": room["name"],
                "user": conn.nickname,
                "sender": conn.nickname,
                "display_name": conn.display_name,
                "state": state,
            }

        key = (conn.user_id, conv_key)
        now = time.monotonic()
        with self._lock:
            old_timer = self._typing_timers.pop(key, None)
            if old_timer is not None:
                old_timer.cancel()
            if state == "start":
                if now - self._typing_last.get(key, 0.0) < 3.0:
                    return
                self._typing_last[key] = now
                stop_fields = dict(pkt_fields, state="stop")

                def _auto_stop() -> None:
                    with self._lock:
                        self._typing_timers.pop(key, None)
                        self._typing_last.pop(key, None)
                    stop_pkt = protocol.build("typing", **stop_fields)
                    for t in targets:
                        self.send_to(t, stop_pkt)

                timer = threading.Timer(5.0, _auto_stop)
                timer.daemon = True
                self._typing_timers[key] = timer
                timer.start()
            else:
                self._typing_last.pop(key, None)

        pkt = protocol.build("typing", **pkt_fields)
        for t in targets:
            self.send_to(t, pkt)

    def stats_snapshot(self) -> dict[str, Any]:
        """Return live hub connection metrics for the admin dashboard."""
        with self._lock:
            conns = [
                {
                    "conn_id": c.conn_id,
                    "nickname": c.nickname,
                    "kind": c.kind,
                    "room": c.room,
                    "remote_addr": c.remote_addr,
                    "connected_at": c.connected_at,
                    "bytes_in": c.bytes_in,
                    "bytes_out": c.bytes_out,
                    "latency_ms": c.latency_ms,
                    "is_admin": c.is_admin,
                }
                for c in self.connections.values()
            ]
        total_in = sum(c["bytes_in"] for c in conns)
        total_out = sum(c["bytes_out"] for c in conns)
        latencies = [c["latency_ms"] for c in conns if c["latency_ms"] is not None]
        avg_lat = round(sum(latencies) / len(latencies), 1) if latencies else 0.0
        return {
            "total_connections": len(conns),
            "total_bytes_in": total_in,
            "total_bytes_out": total_out,
            "avg_latency_ms": avg_lat,
            "connections": sorted(conns, key=lambda c: c["nickname"].lower()),
        }

    def heartbeat_tick(self, timeout_sec: float = 20.0) -> None:
        """Send ping to all clients and drop any that missed pong past timeout_sec."""
        now = time.time()
        with self._lock:
            all_conns = list(self.connections.values())

        timed_out: list[Connection] = []
        ping_payload = protocol.build("ping", ts=now)

        for conn in all_conns:
            if now - conn.last_pong > timeout_sec:
                timed_out.append(conn)
                continue
            try:
                with self._lock:
                    conn.last_ping_sent = now
                conn.send(ping_payload)
                with self._lock:
                    conn.bytes_out += len(ping_payload)
            except Exception:
                timed_out.append(conn)

        for conn in timed_out:
            removed = self.remove(conn.conn_id)
            if removed:
                netstats.record("close", f'reason="ping timeout" ({removed.nickname})')
                try:
                    removed.close()
                except Exception:
                    pass
                self.notify_presence(removed.user_id, removed.nickname, False)
                self.broadcast(
                    removed.room,
                    protocol.build(
                        "leave",
                        sender=removed.nickname,
                        kind=removed.kind,
                        room=removed.room,
                        text=f"{removed.nickname} timed out",
                    ),
                )
                self.broadcast_users(removed.room)

    def start_heartbeat(
        self, stop_event: threading.Event, interval_sec: float = 10.0, timeout_sec: float = 20.0
    ) -> threading.Thread:
        """Start the periodic heartbeat thread."""

        def _loop() -> None:
            while not stop_event.wait(interval_sec):
                self.heartbeat_tick(timeout_sec=timeout_sec)

        thread = threading.Thread(target=_loop, daemon=True)
        thread.start()
        return thread


# Shared singleton hub used by both the TCP server and WebSocket server.
hub = ChatHub()
