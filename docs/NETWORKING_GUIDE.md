# NetChat — Easy Networking Guide (For Demo & Viva)

Use this guide to explain **every Computer Networking concept** inside NetChat in simple, everyday language.

---

## 1. The 30-Second Pitch ("What did you build?")

> "Ma'am, **NetChat** is a real-time chat system built directly on **raw TCP sockets** and **WebSockets** sharing one central server (`ChatHub`). Even though a browser cannot open raw TCP sockets directly, a user in Chrome and a user in a terminal Python client can chat in the exact same room—and we can watch every `socket()`, `bind()`, `listen()`, `accept()`, `recv()`, `send()`, and `close()` step live in the Network drawer."

---

## 2. How the Two Clients Meet in One Server

```
  Browser (WebSocket: /ws)  ────┐
     Port 8000 / HTTPS          ├──►  ChatHub (Thread-safe Registry + Lock)
  Terminal (Raw TCP Socket) ────┘          │
     Port 55555                            ▼
                               SQLite (local) / Neon PostgreSQL (cloud)
```

- **Browser clients** connect via **WebSocket** (`ws://` locally, `wss://` on HTTPS) handled by FastAPI (`app/main.py`).
- **Terminal clients** (`clients/tcp_client.py`) connect directly to our raw **TCP socket server** (`app/tcp_server.py`) on port `55555`.
- Both push and receive messages through the **same `ChatHub`** (`app/hub.py`), protected by a `threading.Lock()` so threads never corrupt shared data.

---

## 3. TCP Socket Lifecycle (Steps 01–07)

In `app/tcp_server.py` and `app/netstats.py`, the server records every real OS socket call:

1. **`01 socket()`** — Creates an IPv4 (`AF_INET`), reliable byte-stream (`SOCK_STREAM`) TCP socket.
2. **`02 bind()`** — Attaches the socket to `0.0.0.0:55555` (all network interfaces).
3. **`03 listen(backlog=5)`** — Marks the socket as passive, ready to queue up to 5 pending connections.
4. **`04 accept()`** — Waits for a client to finish the **TCP 3-way handshake** (`SYN` → `SYN-ACK` → `ACK`), then spawns **one daemon thread per client** (`threading.Thread(..., daemon=True)`).
5. **`05 recv(1024)`** — Reads incoming bytes from the TCP stream.
6. **`06 send()`** — Pushes outgoing framed bytes to recipients.
7. **`07 close()`** — Releases the socket descriptor (TCP `FIN`) on disconnect, kick, ban, or ping timeout.

*Demo tip:* Open the **Network** drawer in the web UI while connecting `python -m clients.tcp_client`—Ma'am will see steps `04` → `05` → `06` → `07` appear live.

---

## 4. TCP Byte-Stream Framing (`LineReader` in `app/protocol.py`)

**Why is this important for Networking?**
- TCP is a **byte stream**, not a message queue. It does *not* know where one chat message ends and the next begins.
- If a client sends two messages quickly, `recv(1024)` might receive them glued together (`{...}\n{...}\n`). If a message is large, `recv(1024)` might only receive half of it.

**How NetChat solves it:**
- Every message is UTF-8 JSON ending with a newline `\n` (`protocol.build()`).
- `LineReader.feed(data)` buffers incoming bytes and only yields complete lines ending in `\n`, then `protocol.parse()` validates the JSON.

---

## 5. Threading + Asyncio Bridge

- The **TCP server** is blocking/synchronous (`one thread per client`).
- **FastAPI WebSockets** are asynchronous (`asyncio` event loop).
- When a TCP user sends a message to a browser user, `app/main.py` bridges the two worlds safely using `asyncio.run_coroutine_threadsafe(websocket.send_text(text), loop)`.

---

## 6. Communication Models (Routing in `app/hub.py`)

| Model | Meaning | How NetChat Does It |
|---|---|---|
| **One-to-One (Unicast)** | Only 2 people | Private messages (`dm:alice:bob`), allowed only between accepted, unblocked contacts |
| **Many-to-Many (Multicast)** | Group members only | Private/public groups (`send_to_room_members`), delivered only to current room members |
| **One-to-Many (Broadcast)** | Server to everyone | Admin system announcements (`broadcast_all`) |

---

## 7. Heartbeat, Keep-Alive & Latency (`app/hub.py`)

- **Problem:** If someone pulls their Wi-Fi plug or force-closes a client without sending TCP `FIN`, the server might think they are still online ("ghost connection").
- **Solution:** Every **10 seconds**, the server sends `{type: "ping", ts}`. Clients reply `{type: "pong", ts}`.
- **RTT Latency:** Calculated as `(now - last_ping_sent) * 1000` ms and shown in the Admin Panel.
- **Ping Timeout:** If no `pong` arrives within **20 seconds**, the server closes the connection (`reason="ping timeout"`) and marks the user offline.

---

## 8. Error Control & Stop-and-Wait File Transfer

1. **CRC32 Checksums (`app/protocol.py`):** Every message/chunk can include `zlib.crc32(text)`. If a bit flips or someone tampers with the checksum, the server drops the packet and logs a warning to `netstats`.
2. **Stop-and-Wait ARQ (`app/filetransfer.py`):**
   - Files (up to `MAX_FILE_MB=5`) are split into **1024-byte chunks**.
   - Sender sends `file_chunk(seq, base64_data, crc)` and waits for `file_ack(seq)`.
   - On timeout (2s) or `NACK` (CRC mismatch), the sender **retransmits** (up to 5 attempts).
   - At `file_end`, the server verifies the full-file **SHA-256** hash and sanitizes the filename (preventing `../` path traversal).

---

## 9. Cryptography & Network Security

- **Hybrid Encryption (`app/crypto.py`):**
  1. Server generates an **RSA-2048** key pair once (`keys/`).
  2. On connect, server sends its public key (`hello`).
  3. Client generates a random **AES-256** session key, encrypts it with the server's RSA public key (**OAEP**), and sends `key`.
  4. All chat payloads are encrypted with **AES-256-GCM** using a **fresh random 12-byte nonce** per message. *(RSA is never used for chat text because asymmetric encryption is slow and size-limited; AES-GCM gives fast confidentiality + integrity.)*
- **Web Transport Security:** Browsers use **HTTPS + WSS (TLS)** in production.
- **Auth & Abuse Protection:**
  - Passwords hashed with salted `hashlib.scrypt` (`app/auth.py`).
  - Session tokens stored only as **SHA-256 hashes** in `HttpOnly`, `SameSite=Lax` cookies.
  - **IP / CIDR Blocking** enforced at HTTP middleware, WebSocket handshake, and TCP `accept()`.
  - **Immutable Audit Log (`app/audit.py`):** Each admin action is **SHA-256 hash-chained** (`prev_hash` + `row_hash`) with database triggers blocking `UPDATE`/`DELETE`.

---

## 10. Congestion / Rate Control & Simple QoS (`app/ratelimit.py`)

- **Token Bucket:** Each connection has a bucket refilling at `RATE_LIMIT_PER_SEC` (default `5` msgs/sec) plus `MAX_MESSAGE_LEN=500`. Spamming drops excess packets with an error.
- **QoS Priority:** `ping` heartbeats and `admin` control commands bypass the token bucket so control traffic is never starved by chat floods.

---

## 11. Cloud Deployment Architecture (Render + Neon)

- **Why `--workers 1`?** `ChatHub` holds live socket objects in process memory; multiple workers wouldn't share the same sockets.
- **Why `ENABLE_TCP=false` on Render?** Free PaaS web hosts only expose HTTP/HTTPS (`80`/`443`) through their reverse proxy, not arbitrary raw TCP ports like `55555`. Locally, `ngrok tcp 55555` can tunnel the raw TCP port.
- **Why PostgreSQL (`DATABASE_URL` on Neon)?** Render's free tier has an ephemeral disk that wipes `netchat.db` on restart; Neon PostgreSQL keeps users, contacts, groups, messages, and audit logs persistent across redeploys.

---

## 12. Quick Viva Q&A (If Ma'am Asks...)

1. **Q: Why can't the browser connect directly to TCP port 55555?**
   *A:* Browsers sandbox JavaScript for security and do not allow raw TCP sockets; they only allow HTTP and WebSockets (`ws://`/`wss://`). That's why our FastAPI server bridges WebSockets and raw TCP into the same `ChatHub`.
2. **Q: Why did you add `\n` at the end of every JSON message?**
   *A:* Because TCP is an unframed byte stream—two `send()` calls can merge or one large message can split across `recv()` calls. `LineReader` uses `\n` as a delimiter to reconstruct exact message boundaries.
3. **Q: Why use both RSA and AES instead of only RSA?**
   *A:* RSA is slow and can only encrypt small blocks, so we use RSA-2048 only once during the handshake to securely exchange an AES-256-GCM key, and use AES-GCM with a fresh nonce for every chat message.
4. **Q: How do you detect if a client's internet cable is unplugged without a clean logout?**
   *A:* Our heartbeat thread sends a `ping` every 10 seconds and expects a `pong`. After 20 seconds with no `pong`, the server closes the socket (`ping timeout`) and notifies contacts that the user is offline.
5. **Q: How is privacy enforced in your chat?**
   *A:* Everything is checked on the server: there is no global user directory, lookup requires an exact username, private messages require an accepted unblocked contact, and even admins cannot read private or group message text (only explicit user-submitted report snapshots).
