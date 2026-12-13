# NetChat

NetChat is a real-time chat web application built with a computer networking focus. It bridges browser clients (via WebSocket) and terminal clients (via a raw multi-threaded TCP server) through one shared in-memory `ChatHub`, demonstrating core networking concepts including TCP socket lifecycles, newline-delimited JSON message framing, RSA-2048 + AES-256-GCM encryption, CRC32 checksums, chunked stop-and-wait file transfer, token-bucket rate limiting, and heartbeat latency monitoring.

## Architecture

```
  +------------------------+          +--------------------------+
  |   Browser Client(s)    |          |   Terminal TCP Client    |
  |  HTML/CSS/JS + WebCryp |          |  clients/tcp_client.py   |
  +-----------+------------+          +------------+-------------+
              | WebSocket (/ws, /ws/events)        | Raw TCP (port 55555)
              | wss:// on https                    | AF_INET, SOCK_STREAM
              v                                    v
  +-----------+------------+          +------------+-------------+
  |   FastAPI + Uvicorn    |          |  TCP Server (1 thread/   |
  |   app/main.py          |          |  client) app/tcp_server  |
  +-----------+------------+          +------------+-------------+
              |                                    |
              +----------------+-------------------+
                               |
                               v
                 +-------------+-------------+
                 |      Shared ChatHub       |
                 |  (threading.Lock guarded) |
                 +--+-----+------+------+----+
                    |     |      |      |
        +-----------+     |      |      +-----------+
        v                 v      v                  v
  +-----+-----+    +------+--+  +-----------+  +----+--------+
  | app/crypto|    | ratelimit|  |filetransfer| | app/db.py   |
  | RSA + AES |    | Bucket   |  | 1KB + CRC |  | SQLite DB   |
  +-----------+    +---------+  +-----------+  +-------------+
```

## Protocol Table

All messages are UTF-8 JSON objects, one per line terminated with `\n` on TCP (`app/protocol.py`).

| Type | Direction | Key Fields | Purpose |
|------|-----------|------------|---------|
| `nick` | Both | `name`, `room` | Nickname & room handshake |
| `pass` / `auth` | S->C / C->S | `password` | Admin authentication challenge |
| `refuse` / `ban` | S->C | — | Invalid admin password or banned user |
| `hello` | S->C | `room`, `users`, `rooms`, `history`, `pubkey`, `encryption` | Welcome, room history, RSA public key |
| `key` / `key_ack` | C->S / S->C | `enc_key`, `enabled` | RSA-OAEP encrypted AES-256 session key |
| `enc_toggle` | C->S | `enabled` | Toggle AES-256-GCM encryption |
| `chat` | Both | `sender`, `kind`, `room`, `text` or (`enc`, `nonce`, `ct`), `crc` | Room chat message |
| `pm` | Both | `sender`, `to`, `text` or (`enc`, `nonce`, `ct`), `crc` | One-to-one private message (`/msg`) |
| `announce` | S->C | `sender`, `text` | Admin broadcast to all rooms (`/announce`) |
| `join` / `leave` | Both | `sender`, `room`, `text` | Room switch / join / leave notice |
| `users` | S->C | `room`, `users`, `rooms` | Online users (`WS`/`TCP` tags) & room counts |
| `typing` | Both | `sender`, `room` | Live typing indicator |
| `cmd` / `kicked` | C->S / S->C | `cmd`, `target`, `text` | Server-enforced `/kick` & `/ban` |
| `file_start` / `file_chunk` / `file_ack` / `file_end` / `file` | Both | `file_id`, `seq`, `data`, `crc`, `sha256`, `filename` | Stop-and-wait 1024B file transfer |
| `ping` / `pong` | Both | `ts` | 10s heartbeat & 30s timeout eviction |
| `error` | S->C | `text`, `message` | Validation, CRC, rate-limit, auth errors |

## Syllabus Topics Demonstrated

- **OSI / TCP-IP Layers:** Click any message in the web UI to inspect its **Layer Map** (`Application: JSON + AES-256-GCM + CRC32` -> `Transport: TCP/WebSocket` -> `Network: IPv4` -> `Link: Ethernet/Loopback`).
- **Sockets & Concurrency:** `app/tcp_server.py` demonstrates `socket(AF_INET, SOCK_STREAM)`, `bind()`, `listen(backlog)`, `accept()`, `recv()`, `sendall()`, `close()`, and one daemon `threading.Thread` per client, streamed live to the **Socket lifecycle** panel (`/ws/events`).
- **Switching Theory:** Message-switched / packet-switched store-and-forward routing in `ChatHub` (unicast `/msg`, multicast `/join` rooms, broadcast `/announce`) with `\n` framing over a byte-oriented TCP stream.
- **Error Control:** Per-message `zlib.crc32` integrity checks (corrupted messages dropped and logged) + stop-and-wait ARQ file transfer (`1024`-byte chunks, per-chunk CRC32 ACK/NACK retry, final `SHA-256` verification).
- **Cryptography:** Hybrid encryption (`app/crypto.py`): RSA-2048 OAEP key exchange on connect, followed by AES-256-GCM with a fresh random 96-bit nonce per message.
- **Congestion Control & QoS:** Per-client token bucket (`app/ratelimit.py`, `RATE_LIMIT_PER_SEC`, `MAX_MESSAGE_LEN`, `MAX_FILE_MB`) with QoS priority exemption for `ping`/`pong` and admin traffic.
- **Addressing:** IPv4 (`0.0.0.0` server bind vs `127.0.0.1` loopback vs LAN IP), port multiplexing (`8000` HTTP/WS and `55555` raw TCP).
- **Routing & Diagnostics:** Inspect live connections, RTT latency (`ms`), and bytes in/out on `/admin`; pair with OS tools (`tracert`, `ping`, `netstat -ano`).
- **Wireless LAN:** Connect a phone on the same Wi-Fi to `http://<LAN-IP>:8000` (see **Test on LAN** below).

## Virtual Environment Setup

Create and activate a Python 3.11+ virtual environment before installing dependencies (do not commit `venv/`):

```powershell
# Windows (PowerShell)
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

```bash
# Linux / macOS
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set `ADMIN_PASSWORD`:

```powershell
Copy-Item .env.example .env
```

## How to Run

Start the combined FastAPI/WebSocket + raw TCP server (single worker only, because `ChatHub` lives in memory):

```powershell
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
```

Or run directly with Python:

```powershell
python -m app.main
```

Connect a terminal TCP client:

```powershell
python clients/tcp_client.py
```

Run the automated test suite:

```powershell
pytest -v
```

## Deploy on Render or Railway (Web & WebSocket)

1. Push the repository to GitHub (`.env`, `keys/`, `uploads/`, and `*.db` are gitignored).
2. Create a new Web Service on **Render** or **Railway** pointing to the repo. (NetChat requires a long-running Python host for persistent WebSockets and in-memory state — do **not** deploy on serverless platforms like Vercel.)
3. Set `ENABLE_TCP=false` (raw TCP port `55555` is not exposed on Render) and optionally `ADMIN_USERNAME` / `DB_PATH` in environment variables.
4. Use the included `Procfile` start command (health check path: `/health`):
   ```
   uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1
   ```
   Always run `--workers 1` so all WebSocket and TCP clients share one in-memory `ChatHub`.
5. **Free-tier caveats:** Free plans sleep after inactivity (waking up can take up to a minute), and ephemeral disks reset SQLite (`netchat.db`) and `uploads/` on redeploy.

## Persistent database (Neon PostgreSQL on Render)

Render's free tier uses an ephemeral disk, so SQLite data resets whenever the service restarts or redeploys. To persist accounts, contacts, groups, and messages across redeploys:

1. Create a free PostgreSQL project on **Neon** (`https://neon.tech`). Note that Neon is a separate managed database service from Render.
2. Copy the PostgreSQL connection string (including `?sslmode=require`).
3. In your Render Web Service → **Environment**, set:
   - `DATABASE_URL` = your Neon connection string
   - `ENABLE_TCP` = `false`
4. **(Optional) Copy existing local SQLite data to PostgreSQL:**
   ```powershell
   $env:DATABASE_URL="postgresql://..."
   python -m app.migrate_sqlite_to_postgres netchat.db
   ```
5. **Verify persistence:** Open `/health` (returns `{"status":"ok","db":"postgres"}`), create an account and send a message, click **Manual Deploy** in Render, then log in again with the same account—your account and message history remain intact.

## Exposing the Raw TCP Server (`ngrok`)

Free PaaS web hosts route HTTP/TLS through a reverse proxy and cannot expose arbitrary raw TCP ports like `55555`. To expose the raw TCP server externally:

```powershell
ngrok tcp 55555
python clients/tcp_client.py --host <ngrok-host> --port <ngrok-port>
```

## Test on LAN (Same Wi-Fi)

1. Find your machine's LAN IP (`ipconfig` on Windows, `ifconfig` or `ip addr` on Linux/macOS).
2. Allow inbound TCP ports `8000` and `55555` in your firewall.
3. Start the server (`uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1`).
4. Open `http://<LAN-IP>:8000` on a phone on the same Wi-Fi.

## Manual Test Checklist

- [ ] 3 web clients + 1 TCP client chat in the same room and see identical online lists (`WS`/`TCP` tags)
- [ ] Duplicate nickname is refused with an error
- [ ] Wrong `admin` password is refused (`{type:"refuse"}`)
- [ ] Non-admin `/kick` is refused (`Commands can only be executed by admin`)
- [ ] Fake TCP client sending a raw `{"type":"cmd","cmd":"kick"}` is refused
- [ ] Admin `/kick` disconnects target; target can rejoin
- [ ] Admin `/ban` disconnects target; target cannot rejoin (persists after server restart)
- [ ] Force-closing a client (`Ctrl+C`) broadcasts leave and does not crash the server
- [ ] Bangla UTF-8 text and `<script>alert(1)</script>` tags render safely as plain text
- [ ] Rapid message spam triggers the token-bucket rate limit
- [ ] Encrypted payload shows ciphertext (`enc:true`, `ct`) on the wire / lifecycle preview
- [ ] Deliberately corrupted file chunk (`/sendfile --corrupt` or `Corrupt #0`) triggers NACK, retry, and matching SHA-256
- [ ] File up to 5 MB uploads with matching SHA-256; oversize (>5 MB) file is refused
- [ ] Private message (`/msg`) is visible only to sender and recipient
- [ ] Room messages stay isolated inside their room
- [ ] Accessible over LAN IP (`http://<LAN-IP>:8000`)
- [ ] Idle connection stays alive past 1 minute via 10s `ping`/`pong` heartbeat

## Screenshots

*(Add demo screenshots here before final submission:)*
- `docs/screenshot-chat.png` — Main NetChat UI with Socket Lifecycle panel and Encryption Demo
- `docs/screenshot-admin.png` — `/admin` live telemetry dashboard and connections table
- `docs/screenshot-tcp.png` — Terminal TCP client alongside browser WebSocket clients
