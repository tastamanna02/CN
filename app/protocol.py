"""Newline-delimited JSON protocol and TCP stream framing."""

import json
import zlib
from typing import Any


class ProtocolError(Exception):
    """Raised when a received line is not valid NetChat JSON protocol."""


def compute_crc32(text: str) -> int:
    """Return unsigned 32-bit CRC32 checksum of UTF-8 text."""
    return zlib.crc32(text.encode("utf-8")) & 0xFFFFFFFF


def verify_crc32(text: str, expected_crc: Any) -> bool:
    """Verify that text matches expected_crc (unsigned 32-bit integer)."""
    try:
        return compute_crc32(text) == (int(expected_crc) & 0xFFFFFFFF)
    except (TypeError, ValueError):
        return False


def build(msg_type: str, **fields: Any) -> bytes:
    """Serialize a protocol message dict to UTF-8 JSON bytes terminated by '\\n'.

    TCP is a byte stream without message boundaries; appending '\\n' frames each
    JSON message so the receiver can split complete messages reliably.
    """
    payload: dict[str, Any] = {"type": msg_type, **fields}
    return (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")


class LineReader:
    """Accumulates raw TCP recv() chunks and yields complete '\\n'-delimited lines."""

    def __init__(self) -> None:
        # Buffer incomplete bytes across recv() calls (also safe for multi-byte UTF-8).
        self._buffer = bytearray()

    def feed(self, data: bytes) -> list[str]:
        """Append incoming bytes and return any complete UTF-8 lines."""
        if not data:
            return []
        self._buffer.extend(data)
        lines: list[str] = []
        while True:
            newline_idx = self._buffer.find(b"\n")
            if newline_idx == -1:
                break
            raw_line = bytes(self._buffer[:newline_idx])
            del self._buffer[: newline_idx + 1]
            line = raw_line.decode("utf-8", errors="replace").strip("\r")
            if line:
                lines.append(line)
        return lines


def parse(line: str) -> dict[str, Any]:
    """Parse a single JSON line into a dict, raising ProtocolError if invalid."""
    try:
        obj = json.loads(line)
    except json.JSONDecodeError as exc:
        raise ProtocolError(f"Invalid JSON: {exc}") from exc

    if not isinstance(obj, dict):
        raise ProtocolError("Protocol message must be a JSON object.")

    msg_type = obj.get("type")
    if not isinstance(msg_type, str) or not msg_type.strip():
        raise ProtocolError("Protocol message missing non-empty string 'type'.")

    return obj
