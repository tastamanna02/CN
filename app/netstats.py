"""Thread-safe socket lifecycle event bus for live network visibility."""

import threading
import time
from collections import deque
from typing import Any, Callable

STEP_NUMBERS: dict[str, str] = {
    "socket": "01",
    "bind": "02",
    "listen": "03",
    "accept": "04",
    "recv": "05",
    "send": "06",
    "close": "07",
}

_lock = threading.Lock()
_events: deque[dict[str, Any]] = deque(maxlen=200)
_subscribers: list[Callable[[dict[str, Any]], None]] = []


def record(step: str, detail: str) -> dict[str, Any]:
    """Record a socket lifecycle event and notify all live subscribers."""
    event = {
        "num": STEP_NUMBERS.get(step, "00"),
        "step": step,
        "detail": detail,
        "ts": time.time(),
    }
    with _lock:
        _events.append(event)
        subs = list(_subscribers)

    for cb in subs:
        try:
            cb(event)
        except Exception:
            pass
    return event


def recent_events() -> list[dict[str, Any]]:
    """Return a snapshot of up to the last 200 socket events."""
    with _lock:
        return list(_events)


def subscribe(callback: Callable[[dict[str, Any]], None]) -> None:
    """Register a callback invoked on each new socket event."""
    with _lock:
        if callback not in _subscribers:
            _subscribers.append(callback)


def unsubscribe(callback: Callable[[dict[str, Any]], None]) -> None:
    """Remove a previously registered event callback."""
    with _lock:
        if callback in _subscribers:
            _subscribers.remove(callback)
