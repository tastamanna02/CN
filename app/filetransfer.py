"""Chunked stop-and-wait file transfer with per-chunk CRC32 and final SHA-256."""

import base64
import hashlib
import os
import re
import threading
import uuid
import zlib
from dataclasses import dataclass, field
from pathlib import Path

from app import config, netstats

CHUNK_SIZE = 1024
UPLOADS_DIR = Path("/tmp/netchat/uploads") if os.getenv("VERCEL") else Path("uploads")


def sanitize_filename(raw_name: str) -> str:
    """Strip directory components and unsafe characters to prevent path traversal."""
    base = Path(raw_name.replace("\\", "/")).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    return cleaned or f"file_{uuid.uuid4().hex[:8]}"


def max_file_bytes() -> int:
    """Return configured maximum file size in bytes."""
    return config.MAX_FILE_MB * 1024 * 1024


@dataclass
class IncomingTransfer:
    """Tracks in-flight chunks for a single file upload."""

    file_id: str
    sender: str
    room: str
    filename: str
    expected_size: int
    total_chunks: int
    chunks: dict[int, bytes] = field(default_factory=dict)


class FileTransferManager:
    """Thread-safe server-side receiver for chunked file transfers."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._transfers: dict[str, IncomingTransfer] = {}

    def handle_start(
        self, sender: str, room: str, file_id: str, filename: str, size: int
    ) -> tuple[bool, str]:
        """Validate file size, sanitize filename, and register a new transfer."""
        if size <= 0 or size > max_file_bytes():
            return (
                False,
                f"File size {size} bytes exceeds limit of {config.MAX_FILE_MB} MB.",
            )
        safe_name = sanitize_filename(filename)
        fid = file_id or uuid.uuid4().hex[:10]
        total = (size + CHUNK_SIZE - 1) // CHUNK_SIZE
        with self._lock:
            self._transfers[fid] = IncomingTransfer(
                file_id=fid,
                sender=sender,
                room=room,
                filename=safe_name,
                expected_size=size,
                total_chunks=total,
            )
        return True, fid

    def handle_chunk(
        self, file_id: str, seq: int, data_b64: str, expected_crc: int
    ) -> tuple[bool, str]:
        """Verify chunk CRC32 and store it; returns (ok, reason)."""
        with self._lock:
            transfer = self._transfers.get(file_id)
        if transfer is None:
            return False, "Unknown file_id"

        try:
            raw = base64.b64decode(data_b64)
        except Exception:
            return False, "Invalid base64 chunk"

        actual_crc = zlib.crc32(raw) & 0xFFFFFFFF
        if actual_crc != (int(expected_crc) & 0xFFFFFFFF):
            netstats.record(
                "error",
                f"File chunk #{seq} CRC mismatch ({transfer.filename}) — sending NACK",
            )
            return False, "CRC mismatch"

        with self._lock:
            current_bytes = sum(len(c) for c in transfer.chunks.values())
            if current_bytes + len(raw) > max_file_bytes():
                return False, f"File exceeds {config.MAX_FILE_MB} MB limit"
            transfer.chunks[seq] = raw
        return True, "OK"

    def handle_end(self, file_id: str, expected_sha256: str) -> tuple[bool, dict | str]:
        """Assemble chunks, verify SHA-256, and save to uploads/."""
        with self._lock:
            transfer = self._transfers.pop(file_id, None)
        if transfer is None:
            return False, "Unknown file_id"

        if len(transfer.chunks) != transfer.total_chunks:
            return (
                False,
                f"Missing chunks: got {len(transfer.chunks)}/{transfer.total_chunks}",
            )

        assembled = b"".join(transfer.chunks[i] for i in range(transfer.total_chunks))
        actual_sha256 = hashlib.sha256(assembled).hexdigest()
        if actual_sha256.lower() != expected_sha256.strip().lower():
            netstats.record(
                "error",
                f"File SHA-256 mismatch for {transfer.filename}",
            )
            return False, "SHA-256 checksum mismatch"

        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        out_path = UPLOADS_DIR / transfer.filename
        if out_path.exists():
            stem = out_path.stem
            suffix = out_path.suffix
            out_path = UPLOADS_DIR / f"{stem}_{uuid.uuid4().hex[:6]}{suffix}"
        out_path.write_bytes(assembled)

        return True, {
            "filename": out_path.name,
            "size": len(assembled),
            "sha256": actual_sha256,
            "sender": transfer.sender,
            "room": transfer.room,
        }


file_manager = FileTransferManager()
