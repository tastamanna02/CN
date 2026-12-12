"""Token-bucket rate limiter and message/file size enforcement with QoS priority."""

import threading
import time
from dataclasses import dataclass

from app import config


@dataclass
class TokenBucket:
    """Per-client token bucket refilling at RATE_LIMIT_PER_SEC tokens/second."""

    tokens: float
    last_refill: float


class RateLimiter:
    """Thread-safe per-connection rate limiter with QoS exemptions."""

    def __init__(self, rate_per_sec: int | None = None) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, TokenBucket] = {}
        self.rate = float(rate_per_sec or config.RATE_LIMIT_PER_SEC)

    def allow(self, conn_id: str, is_admin: bool = False, msg_type: str = "") -> bool:
        """Return True if the message is allowed; False if rate limit is exceeded.

        QoS priority: heartbeat (ping/pong) and admin messages are never rate-limited.
        """
        if is_admin or msg_type in ("ping", "pong", "key", "file_chunk"):
            return True

        now = time.monotonic()
        with self._lock:
            bucket = self._buckets.get(conn_id)
            if bucket is None:
                bucket = TokenBucket(tokens=self.rate, last_refill=now)
                self._buckets[conn_id] = bucket

            elapsed = max(0.0, now - bucket.last_refill)
            bucket.tokens = min(self.rate, bucket.tokens + elapsed * self.rate)
            bucket.last_refill = now

            if bucket.tokens >= 1.0:
                bucket.tokens -= 1.0
                return True
            return False

    def remove(self, conn_id: str) -> None:
        """Clean up bucket state when a client disconnects."""
        with self._lock:
            self._buckets.pop(conn_id, None)


def check_message_length(text: str) -> bool:
    """Return True if text length is within MAX_MESSAGE_LEN."""
    return len(text) <= config.MAX_MESSAGE_LEN


rate_limiter = RateLimiter()
