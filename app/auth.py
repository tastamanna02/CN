"""Shared authentication, password hashing (scrypt), session tokens, and login rate limiting."""

import hashlib
import hmac
import os
import re
import secrets
import threading
import time
import unicodedata
from collections import deque

from app import config, db

USERNAME_RE = re.compile(r"^[a-z0-9_]{3,20}$", re.ASCII)
RESERVED_USERNAMES = frozenset(
    {
        "admin",
        "administrator",
        "root",
        "system",
        "support",
        "netchat",
        "moderator",
        "null",
        "undefined",
        "me",
        "you",
        "everyone",
        "all",
    }
)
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


def normalize_username(raw: str) -> str:
    """Canonicalize username: strip, NFKC normalize, casefold, ASCII [a-z0-9_]{3,20}."""
    if not isinstance(raw, str):
        raise AuthError(
            "Username must be 3 to 20 letters, numbers or underscore.",
            status_code=400,
        )
    cleaned = unicodedata.normalize("NFKC", raw.strip()).casefold()
    if not USERNAME_RE.match(cleaned):
        raise AuthError(
            "Username must be 3 to 20 letters, numbers or underscore.",
            status_code=400,
        )
    return cleaned


def validate_username(username: str) -> str:
    """Validate and canonicalize a new username, rejecting reserved names."""
    if isinstance(username, str) and unicodedata.normalize("NFKC", username.strip()).casefold() in RESERVED_USERNAMES:
        raise AuthError("That username is not available.", status_code=400)
    return normalize_username(username)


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
    username: str, password: str, display_name: str | None = None, client_ip: str = "local"
) -> dict:
    """Create a new user account; returns user dict or raises AuthError."""
    from app import admin_service

    if not admin_service.get_setting("registration_open", True):
        raise AuthError("Registration is closed", status_code=403)
    ukey = validate_username(username)
    if admin_service.get_setting("maintenance_mode", False) and not (config.ADMIN_USERNAME and ukey == config.ADMIN_USERNAME):
        msg = admin_service.get_setting("maintenance_message", "") or "Server is in maintenance mode."
        raise AuthError(msg, status_code=503)
    typed_username = username.strip()
    if db.is_banned(ukey):
        raise AuthError("That username is not available.", status_code=400)
    dname = validate_display_name(display_name, typed_username)
    pwd = validate_password(password)

    role = "owner" if config.ADMIN_USERNAME and ukey == config.ADMIN_USERNAME else "user"
    pw_hash = hash_password(pwd)
    user = db.create_user(typed_username, dname, pw_hash, role=role, username_key=ukey)
    if user is None:
        raise AuthError("That username is taken", status_code=409)
    return user


def login_account(username: str, password: str, client_ip: str = "local") -> dict:
    """Authenticate a user by username and password; enforces bans, suspensions, maintenance, and rate limit."""
    from app import admin_service, netstats, permissions

    try:
        uname = normalize_username(username)
    except AuthError:
        fallback = (username or "").strip().lower() if isinstance(username, str) else ""
        _check_login_rate_limit(client_ip, fallback)
        _record_failed_login(client_ip, fallback)
        raise AuthError("Wrong username or password", status_code=401)

    if admin_service.is_username_autolocked(uname):
        raise AuthError("Too many failed logins. Account locked for 15 minutes.", status_code=429)
    _check_login_rate_limit(client_ip, uname)

    user = db.get_user_by_username(uname)
    if user is None or not verify_password(password, user["password_hash"]):
        _record_failed_login(client_ip, uname)
        admin_service.record_login_attempt(uname, client_ip, False)
        netstats.record("error", f"failed login ({uname})")
        raise AuthError("Wrong username or password", status_code=401)

    ok_status, status_msg = admin_service.check_and_refresh_user_status(user)
    if not ok_status:
        raise AuthError(status_msg, status_code=403)

    if admin_service.get_setting("maintenance_mode", False) and not permissions.is_admin_role(user["role"]):
        msg = admin_service.get_setting("maintenance_message", "") or "Server is in maintenance mode."
        raise AuthError(msg, status_code=503)

    _clear_failed_logins(client_ip, uname)
    admin_service.record_login_attempt(uname, client_ip, True)
    return {
        "id": user["id"],
        "username": user["username"],
        "display_name": user["display_name"],
        "role": user["role"],
    }


def check_username_available(raw: str) -> tuple[bool, str | None]:
    """Return (available, reason) for live registration availability checks."""
    try:
        canonical = validate_username(raw)
    except AuthError as exc:
        return False, exc.message
    if db.is_banned(canonical):
        return False, "That username is not available."
    if db.get_user_by_username(canonical) is not None:
        return False, "That username is taken"
    return True, None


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


_ip_action_history: dict[tuple[str, str], deque[float]] = {}


def check_ip_rate_limit(
    ip: str, bucket: str, limit: int = 20, window_sec: float = 60.0
) -> None:
    """Enforce a per-IP rate limit (e.g. 20/min for username availability checks)."""
    key = (ip, bucket)
    now = time.monotonic()
    with _action_lock:
        q = _ip_action_history.setdefault(key, deque())
        while q and now - q[0] > window_sec:
            q.popleft()
        if len(q) >= limit:
            raise AuthError("Too many requests. Please wait a minute.", status_code=429)
        q.append(now)
