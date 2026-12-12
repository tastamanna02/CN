# NetChat

NetChat is a real-time chat web application built with a computer networking focus. It bridges browser clients (via WebSocket) and terminal clients (via a raw multi-threaded TCP server) through a shared `ChatHub`, demonstrating core networking concepts including TCP socket lifecycles, newline-delimited JSON message framing, application-level encryption, rate limiting, and file transfer.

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

*(Placeholder — server startup commands will be added in upcoming phases.)*

## Features

- Dual entry points: WebSocket (`/ws`) for browser clients and raw TCP (`port 55555`, one thread per client) for terminal clients
- Shared `ChatHub` for unified rooms, broadcasts, private messages, kicks, and bans
- Live Socket Lifecycle panel in the web UI
- Newline-delimited UTF-8 JSON protocol (`\n` message framing)
- Encrypted messaging and key exchange (`cryptography`)
- Chunked file transfer with checksum verification
- Per-client rate limiting and SQLite persistence
