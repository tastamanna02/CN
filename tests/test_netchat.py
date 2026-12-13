"""Pytest unit tests for NetChat protocol, crypto, rate limiting, and file transfer."""

import base64
import hashlib
import os
import zlib
from pathlib import Path

import pytest

# Ensure ADMIN_PASSWORD is set before importing app.config in CI/clean environments.
os.environ.setdefault("ADMIN_PASSWORD", "test_admin_password")

from app import crypto, db, protocol
from app.filetransfer import FileTransferManager, sanitize_filename
from app.hub import ChatHub
from app.protocol import LineReader, ProtocolError
from app.ratelimit import RateLimiter, check_message_length


def test_protocol_framing_two_messages_in_one_chunk():
    reader = LineReader()
    chunk = protocol.build("chat", text="one") + protocol.build("chat", text="two")
    lines = reader.feed(chunk)
    assert len(lines) == 2
    assert protocol.parse(lines[0])["text"] == "one"
    assert protocol.parse(lines[1])["text"] == "two"


def test_protocol_framing_split_across_chunks():
    reader = LineReader()
    full = protocol.build("chat", text="hello-split-utf8-বাংলা")
    part1, part2 = full[:10], full[10:]
    assert reader.feed(part1) == []
    lines = reader.feed(part2)
    assert len(lines) == 1
    assert protocol.parse(lines[0])["text"] == "hello-split-utf8-বাংলা"


def test_protocol_parse_invalid_raises():
    with pytest.raises(ProtocolError):
        protocol.parse("{not valid json")
    with pytest.raises(ProtocolError):
        protocol.parse('{"no_type": 1}')


def test_crc32_verification_and_drop(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "crc.db")
    db.reset_db(database_url="", db_path=None)
    db.init_db()
    u1 = db.create_user("AliceCRC", "Alice", "h")
    u2 = db.create_user("BobCRC", "Bob", "h")
    db.add_contact_pair(u1["id"], u2["id"])

    hub = ChatHub()
    alice_msgs: list[str] = []
    bob_msgs: list[str] = []
    alice = hub.add("AliceCRC", "TCP", lambda d: alice_msgs.append(d.decode()), "127.0.0.1:1", user_id=u1["id"])
    hub.add("BobCRC", "TCP", lambda d: bob_msgs.append(d.decode()), "127.0.0.1:2", user_id=u2["id"])
    assert alice is not None

    valid_text = "integrity check"
    hub.dispatch(alice, {"type": "chat", "to": "BobCRC", "text": valid_text, "crc": protocol.compute_crc32(valid_text)})
    assert any(valid_text in m for m in bob_msgs)

    bob_msgs.clear()
    hub.dispatch(alice, {"type": "chat", "to": "BobCRC", "text": "tampered", "crc": 999999})
    assert bob_msgs == []
    assert any("CRC32 checksum mismatch" in m for m in alice_msgs)


def test_token_bucket_rate_limit_and_qos():
    rl = RateLimiter(rate_per_sec=3)
    assert rl.allow("c1", is_admin=False, msg_type="chat") is True
    assert rl.allow("c1", is_admin=False, msg_type="chat") is True
    assert rl.allow("c1", is_admin=False, msg_type="chat") is True
    assert rl.allow("c1", is_admin=False, msg_type="chat") is False
    # QoS priority: ping and admin bypass rate limits.
    assert rl.allow("c1", is_admin=False, msg_type="ping") is True
    assert rl.allow("c1", is_admin=True, msg_type="chat") is True
    assert check_message_length("ok") is True
    assert check_message_length("x" * 1000) is False


def test_filename_sanitizing():
    assert sanitize_filename("../../etc/passwd") == "passwd"
    assert sanitize_filename("..\\..\\windows\\system32\\cmd.exe") == "cmd.exe"
    assert sanitize_filename("my report (final)!.pdf") == "my_report__final__.pdf"
    assert sanitize_filename("...") != ""


def test_rsa_and_aes_gcm_round_trip():
    pub_pem = crypto.get_public_pem()
    aes_key = crypto.generate_aes_key()
    enc_key = crypto.encrypt_session_key(pub_pem, aes_key)
    decrypted_key = crypto.decrypt_session_key(enc_key)
    assert decrypted_key == aes_key

    msg = "Hello Bangla: হ্যালো <script>alert(1)</script>"
    enc1 = crypto.encrypt_aes_gcm(aes_key, msg)
    enc2 = crypto.encrypt_aes_gcm(aes_key, msg)
    # Fresh random nonce per message
    assert enc1["nonce"] != enc2["nonce"]
    assert crypto.decrypt_aes_gcm(aes_key, enc1["nonce"], enc1["ct"]) == msg


def test_file_chunk_reassembly_and_crc(tmp_path, monkeypatch):
    monkeypatch.setattr("app.filetransfer.UPLOADS_DIR", tmp_path)
    fm = FileTransferManager()

    # Oversize rejected
    ok_big, _ = fm.handle_start("Alice", "general", "fbig", "big.bin", 10 * 1024 * 1024)
    assert ok_big is False

    payload = os.urandom(2500)
    expected_sha = hashlib.sha256(payload).hexdigest()
    ok, fid = fm.handle_start("Alice", "general", "f1", "../demo.bin", len(payload))
    assert ok is True

    chunks = [payload[i : i + 1024] for i in range(0, len(payload), 1024)]
    # Deliberately corrupt chunk 0 CRC first
    bad_ok, reason = fm.handle_chunk(fid, 0, base64.b64encode(chunks[0]).decode(), 12345)
    assert bad_ok is False and "CRC" in reason

    for seq, ch in enumerate(chunks):
        crc = zlib.crc32(ch) & 0xFFFFFFFF
        ok_c, _ = fm.handle_chunk(fid, seq, base64.b64encode(ch).decode(), crc)
        assert ok_c is True

    ok_end, res = fm.handle_end(fid, expected_sha)
    assert ok_end is True and isinstance(res, dict)
    saved = Path(tmp_path) / res["filename"]
    assert saved.exists() and saved.read_bytes() == payload
