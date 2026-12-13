"""Tests for v2 UX layer: replies, delivery/read receipts, group read-by, typing throttle, and optimistic dedup."""

import json
import pytest
from fastapi.testclient import TestClient

from app import auth, db
from app.hub import ChatHub
from app.main import app


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    test_db = tmp_path / "test_ux.db"
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.reset_db(database_url="", db_path=None)
    db.init_db()
    with auth._failed_lock:
        auth._failed_attempts.clear()
    yield test_db
    db.reset_db(database_url="", db_path=None)


def test_reply_to_accessible_and_reject_inaccessible():
    u1 = auth.register_account("UXAlice", "password123")
    u2 = auth.register_account("UXBob", "password123")
    u3 = auth.register_account("UXCarol", "password123")
    db.add_contact_pair(u1["id"], u2["id"])

    r1 = db.create_room("RoomA", u1["id"], visibility="private")
    r2 = db.create_room("RoomB", u3["id"], visibility="private")
    db.add_room_member(r1["id"], u2["id"], role="member")

    secret_msg = db.save_message(r2["name"], "UXCarol", "secret in room B", 100.0)
    ok_msg = db.save_message(r1["name"], "UXAlice", "hello in room A", 100.0)

    hub = ChatHub()
    bob_msgs: list[str] = []
    alice_msgs: list[str] = []
    c_alice = hub.add("UXAlice", "WS", lambda d: alice_msgs.append(d.decode()), "127.0.0.1:1", user_id=u1["id"])
    c_bob = hub.add("UXBob", "WS", lambda d: bob_msgs.append(d.decode()), "127.0.0.1:2", user_id=u2["id"])

    # Replying to a message in RoomB (user not in RoomB, message not in RoomA) is rejected
    hub.dispatch(c_bob, {"type": "chat", "room": "RoomA", "text": "trying hijack", "reply_to": secret_msg["id"]})
    assert any("cannot reply" in m.lower() for m in bob_msgs)

    # Replying to an accessible message in RoomA works and includes reply_to snippet
    bob_msgs.clear()
    hub.dispatch(c_bob, {"type": "chat", "room": "RoomA", "text": "nice!", "reply_to": ok_msg["id"], "client_msg_id": "c1"})
    parsed = [json.loads(m) for m in alice_msgs]
    chat_ev = next(p for p in parsed if p["type"] == "chat")
    assert chat_ev["reply_to"]["id"] == ok_msg["id"]
    assert chat_ev["reply_to"]["snippet"] == "hello in room A"


def test_delivered_read_privacy_and_reciprocity():
    u1 = auth.register_account("RecA", "password123")
    u2 = auth.register_account("RecB", "password123")
    u3 = auth.register_account("RecOutsider", "password123")
    db.add_contact_pair(u1["id"], u2["id"])

    hub = ChatHub()
    a_msgs, b_msgs, o_msgs = [], [], []
    ca = hub.add("RecA", "WS", lambda d: a_msgs.append(d.decode()), "127.0.0.1:1", user_id=u1["id"])
    cb = hub.add("RecB", "WS", lambda d: b_msgs.append(d.decode()), "127.0.0.1:2", user_id=u2["id"])
    hub.add("RecOutsider", "WS", lambda d: o_msgs.append(d.decode()), "127.0.0.1:3", user_id=u3["id"])

    hub.dispatch(ca, {"type": "chat", "to": "RecB", "text": "ping dm", "client_msg_id": "dm1"})
    a_parsed = [json.loads(m) for m in a_msgs]
    assert any(p["type"] == "ack" and p["client_msg_id"] == "dm1" for p in a_parsed)
    deliv = next(p for p in a_parsed if p["type"] == "delivered")
    msg_id = deliv["message_id"]
    assert o_msgs == []  # outsider receives nothing

    # B reads it -> A gets read event
    a_msgs.clear()
    hub.dispatch(cb, {"type": "read", "to": "RecA", "up_to_message_id": msg_id})
    assert any(json.loads(m)["type"] == "read" for m in a_msgs)
    assert o_msgs == []

    # Turn send_read_receipts OFF for B -> A no longer receives read events, and B's history omits receipts
    db.update_user_settings(u2["id"], send_read_receipts=False)
    a_msgs.clear()
    hub.dispatch(ca, {"type": "chat", "to": "RecB", "text": "second dm", "client_msg_id": "dm2"})
    msg2_id = next(json.loads(m)["id"] for m in a_msgs if json.loads(m)["type"] == "ack")
    a_msgs.clear()
    hub.dispatch(cb, {"type": "read", "to": "RecA", "up_to_message_id": msg2_id})
    assert not any(json.loads(m)["type"] == "read" for m in a_msgs)


def test_group_read_only_when_all_members_read():
    u1 = auth.register_account("Grp1", "password123")
    u2 = auth.register_account("Grp2", "password123")
    u3 = auth.register_account("Grp3", "password123")
    room = db.create_room("TriGroup", u1["id"], visibility="private")
    db.add_room_member(room["id"], u2["id"], role="member")
    db.add_room_member(room["id"], u3["id"], role="member")

    hub = ChatHub()
    m1, m2, m3 = [], [], []
    c1 = hub.add("Grp1", "WS", lambda d: m1.append(d.decode()), "127.0.0.1:1", user_id=u1["id"])
    c2 = hub.add("Grp2", "WS", lambda d: m2.append(d.decode()), "127.0.0.1:2", user_id=u2["id"])
    c3 = hub.add("Grp3", "WS", lambda d: m3.append(d.decode()), "127.0.0.1:3", user_id=u3["id"])

    hub.dispatch(c1, {"type": "chat", "room": "TriGroup", "text": "hi all", "client_msg_id": "g1"})
    msg_id = next(json.loads(x)["id"] for x in m1 if json.loads(x)["type"] == "ack")

    m1.clear()
    hub.dispatch(c2, {"type": "read", "room": "TriGroup", "up_to_message_id": msg_id})
    r_ev1 = next(json.loads(x) for x in m1 if json.loads(x)["type"] == "read")
    assert r_ev1["all_read"] is False
    assert len(r_ev1["read_by"]) == 1

    m1.clear()
    hub.dispatch(c3, {"type": "read", "room": "TriGroup", "up_to_message_id": msg_id})
    r_ev2 = next(json.loads(x) for x in m1 if json.loads(x)["type"] == "read")
    assert r_ev2["all_read"] is True
    assert len(r_ev2["read_by"]) == 2


def test_typing_throttled_and_optimistic_dedup():
    u1 = auth.register_account("TypA", "password123")
    u2 = auth.register_account("TypB", "password123")
    db.add_contact_pair(u1["id"], u2["id"])

    hub = ChatHub()
    a_msgs, b_msgs = [], []
    ca = hub.add("TypA", "WS", lambda d: a_msgs.append(d.decode()), "127.0.0.1:1", user_id=u1["id"])
    hub.add("TypB", "WS", lambda d: b_msgs.append(d.decode()), "127.0.0.1:2", user_id=u2["id"])

    hub.dispatch(ca, {"type": "typing", "to": "TypB", "state": "start"})
    hub.dispatch(ca, {"type": "typing", "to": "TypB", "state": "start"})
    typing_events = [json.loads(m) for m in b_msgs if json.loads(m)["type"] == "typing"]
    assert len(typing_events) == 1  # second start within 3s is throttled

    hub.dispatch(ca, {"type": "typing", "to": "TypB", "state": "stop"})
    assert len([m for m in b_msgs if json.loads(m)["type"] == "typing"]) == 2

    # Optimistic dedup: duplicate client_msg_id does not create two rows
    hub.dispatch(ca, {"type": "chat", "to": "TypB", "text": "once", "client_msg_id": "dup_1"})
    hub.dispatch(ca, {"type": "chat", "to": "TypB", "text": "once", "client_msg_id": "dup_1"})
    hist = db.get_recent_messages(db.dm_room_key("TypA", "TypB"), 10)
    assert len(hist) == 1
