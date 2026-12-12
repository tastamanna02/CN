# NetChat

NetChat is a real-time chat web application built with a computer networking focus. It bridges browser clients (via WebSocket) and terminal clients (via a raw multi-threaded TCP server) through a shared `ChatHub`, demonstrating core networking concepts including TCP socket lifecycles, newline-delimited JSON message framing, RSA-2048 + AES-256-GCM encryption, CRC32 checksums, chunked stop-and-wait file transfer, token-bucket rate limiting, and heartbeat latency monitoring.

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

Start the combined FastAPI/WebSocket + raw TCP server (single process/worker only, because `ChatHub` lives in memory):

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

Open the web UI at `http://localhost:8000` (and `/admin` for the admin dashboard).

## Deploy on Render or Railway (Web & WebSocket)

1. Push the repository to GitHub (`.env`, `keys/`, `uploads/`, and `*.db` are gitignored).
2. Create a new Web Service on **Render** or **Railway** pointing to the repo.
3. Set the required environment variable `ADMIN_PASSWORD` (and optionally `ENABLE_ENCRYPTION=true`, `MAX_MESSAGE_LEN=500`, `MAX_FILE_MB=5`, `RATE_LIMIT_PER_SEC=5`).
4. Use the included `Procfile` start command:
   ```
   uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1
   ```
   **Important:** Always run `--workers 1`. `ChatHub` stores active connections and rooms in process memory; multiple workers would split users across separate processes.
5. **Free-tier caveats:**
   - Free plans sleep after inactivity (waking on the next HTTP request).
   - Ephemeral container filesystems reset SQLite (`netchat.db` messages/bans) and `uploads/` on redeploy or restart.
   - The browser automatically uses `wss://` on `https://` deployments and sends heartbeat `ping`/`pong` frames every 10 seconds to keep the WebSocket alive across proxies.

## Exposing the Raw TCP Server (`ngrok`)

Free PaaS web hosts (Render/Railway HTTP services) route traffic through an HTTP/TLS reverse proxy on port 80/443 and **cannot expose arbitrary raw TCP ports** like `55555` alongside the web service.

To demo the raw TCP server from another network:

1. Run NetChat locally (`python -m app.main`).
2. Expose TCP port `55555` with ngrok:
   ```powershell
   ngrok tcp 55555
   ```
3. ngrok prints a forwarding address such as `tcp://0.tcp.ngrok.io:12345`. Connect a remote terminal client using:
   ```powershell
   python clients/tcp_client.py --host 0.tcp.ngrok.io --port 12345
   ```

## Test on LAN (Same Wi-Fi)

1. Find your machine's LAN IP address:
   - **Windows:** `ipconfig` (look for `IPv4 Address`, e.g., `192.168.1.42`)
   - **Linux / macOS:** `ifconfig` or `ip addr`
2. Allow inbound TCP ports `8000` (Web/WebSocket) and `55555` (raw TCP) in your OS firewall.
3. Start the server (`uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1`).
4. On a phone connected to the same Wi-Fi, open `http://<LAN-IP>:8000` (for example `http://192.168.1.42:8000`).

## Features

- Dual entry points: WebSocket (`/ws`) for browser clients and raw TCP (`port 55555`, one thread per client) for terminal clients
- Shared in-memory `ChatHub` for unified rooms, broadcasts, direct messages (`/msg`), announcements (`/announce`), `/kick`, and `/ban`
- Live **Socket lifecycle** panel (`/ws/events`), protocol viewer, and `/admin` dashboard
- RSA-2048 OAEP key exchange + AES-256-GCM per-message encryption (with toggle)
- CRC32 message checksums and chunked stop-and-wait file transfer with SHA-256 verification
- Per-client token-bucket rate limiting with QoS priority for heartbeat and admin messages
- SQLite persistence for room history and bans
