"""Shared authentication, password hashing (scrypt), session tokens, and login rate limiting."""

import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from collections import deque

from app import config, db

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
SESSION_COOKIE_NAME = "netchat_session"
SESSION_TTL_SECONDS = 7 * 24 * 60 * 60  # 7 days

_LOGIN_WINDOW_SEC = 300.0  # 5 minutes
_MAX_FAILED_LOGINS = 5
_failed_lock = threading.Lock()
_failed_attempts: dict[tuple[str, str], deque[float]] = {}


class AuthError(Exception):
    """Authentication/validation error with an HTTP status code and safe user message."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def hash_password(password: str) -> str:
    """Hash a password with a random 16-byte salt using hashlib.scrypt."""
    salt = os.urandom(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=16384,
        r=8,
        p=1,
        dklen=32,
    )
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored 'salt$hash' using constant-time compare."""
    try:
        salt_hex, digest_hex = stored_hash.split("$", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, TypeError):
        return False

    actual = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=16384,
        r=8,
        p=1,
        dklen=len(expected),
    )
    return hmac.compare_digest(actual, expected)


def hash_token(token: str) -> str:
    """Return SHA-256 hex digest of a session token (only hashes are stored in SQLite)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_session(user_id: int) -> str:
    """Create a 7-day random session token, persist its SHA-256 hash, and return raw token."""
    token = secrets.token_urlsafe(32)
    expires_at = time.time() + SESSION_TTL_SECONDS
    db.create_session(hash_token(token), user_id, expires_at)
    return token


def validate_username(username: str) -> str:
    """Validate username: 3-20 chars, letters, digits, underscore only."""
    cleaned = username.strip()
    if not USERNAME_RE.match(cleaned):
        raise AuthError(
            "Username must be 3 to 20 characters (letters, digits, underscore only).",
            status_code=400,
        )
    return cleaned


def validate_display_name(display_name: str | None, fallback_username: str) -> str:
    """Validate optional display_name (1-30 chars, defaults to username)."""
    if display_name is None or not display_name.strip():
        return fallback_username
    cleaned = display_name.strip()
    if len(cleaned) > 30:
        raise AuthError("Display name must be 1 to 30 characters.", status_code=400)
    return cleaned


def validate_password(password: str) -> str:
    """Validate password length (minimum 8 characters)."""
    if not isinstance(password, str) or len(password) < 8:
        raise AuthError("Password must be at least 8 characters.", status_code=400)
    return password


def _check_login_rate_limit(ip: str, username: str) -> None:
    key = (ip, username.lower())
    now = time.monotonic()
    with _failed_lock:
        q = _failed_attempts.get(key)
        if q is None:
            return
        while q and now - q[0] > _LOGIN_WINDOW_SEC:
            q.popleft()
        if len(q) >= _MAX_FAILED_LOGINS:
            raise AuthError(
                "Too many attempts. Try again in a few minutes.",
                status_code=429,
            )


def _record_failed_login(ip: str, username: str) -> None:
    key = (ip, username.lower())
    now = time.monotonic()
    with _failed_lock:
        q = _failed_attempts.setdefault(key, deque())
        while q and now - q[0] > _LOGIN_WINDOW_SEC:
            q.popleft()
        q.append(now)


def _clear_failed_logins(ip: str, username: str) -> None:
    key = (ip, username.lower())
    with _failed_lock:
        _failed_attempts.pop(key, None)


def register_account(
    username: str, password: str, display_name: str | None = None
) -> dict:
    """Create a new user account; returns user dict or raises AuthError."""
    uname = validate_username(username)
    dname = validate_display_name(display_name, uname)
    pwd = validate_password(password)

    role = "admin" if config.ADMIN_USERNAME and uname.lower() == config.ADMIN_USERNAME else "user"
    pw_hash = hash_password(pwd)
    user = db.create_user(uname, dname, pw_hash, role=role)
    if user is None:
        raise AuthError("That username is taken", status_code=409)
    return user


def login_account(username: str, password: str, client_ip: str = "local") -> dict:
    """Authenticate a user by username and password; enforces bans and rate limit."""
    uname = username.strip()
    _check_login_rate_limit(client_ip, uname)

    user = db.get_user_by_username(uname)
    if user is None or not verify_password(password, user["password_hash"]):
        _record_failed_login(client_ip, uname)
        raise AuthError("Wrong username or password", status_code=401)

    if db.is_banned(user["username"]):
        raise AuthError("This account is banned", status_code=403)

    _clear_failed_logins(client_ip, uname)
    return {
        "id": user["id"],
        "username": user["username"],
        "display_name": user["display_name"],
        "role": user["role"],
    }


def get_user_from_token(token: str | None) -> dict | None:
    """Resolve a raw session token to a user dict, or None if missing/expired."""
    if not token:
        return None
    return db.get_session_user(hash_token(token))


_ACTION_WINDOW_SEC = 60.0
_MAX_ACTIONS_PER_MIN = 10
_action_lock = threading.Lock()
_action_history: dict[tuple[int, str], deque[float]] = {}


def check_user_action_rate(user_id: int, bucket: str) -> None:
    """Enforce max 10 requests per minute per user for lookup and invite redemption."""
    key = (user_id, bucket)
    now = time.monotonic()
    with _action_lock:
        q = _action_history.setdefault(key, deque())
        while q and now - q[0] > _ACTION_WINDOW_SEC:
            q.popleft()
        if len(q) >= _MAX_ACTIONS_PER_MIN:
            raise AuthError("Too many requests. Please wait a minute.", status_code=429)
        q.append(now)
