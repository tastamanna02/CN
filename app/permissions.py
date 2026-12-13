"""Centralized RBAC roles and permission matrix for NetChat admin & moderation."""

from fastapi import HTTPException

ROLES = ("user", "moderator", "admin", "owner")
ADMIN_ROLES = frozenset({"moderator", "admin", "owner"})

_MOD_PERMS = frozenset(
    {
        "admin.panel",
        "overview.view",
        "users.view",
        "users.warn",
        "users.suspend",
        "reports.view",
        "reports.resolve_mod",
        "network.view",
        "health.view",
    }
)

_ADMIN_PERMS = _MOD_PERMS | frozenset(
    {
        "users.ban",
        "users.unban",
        "users.force_logout",
        "users.reset_password",
        "users.delete",
        "reports.resolve_ban",
        "groups.view",
        "groups.manage",
        "network.kick",
        "network.ip_block",
        "security.view",
        "security.unlock",
        "announcements.manage",
        "settings.view",
        "audit.view",
        "audit.export",
        "audit.verify",
    }
)

_OWNER_PERMS = _ADMIN_PERMS | frozenset(
    {
        "users.role",
        "settings.edit",
    }
)

PERMISSION_MATRIX: dict[str, frozenset[str]] = {
    "user": frozenset(),
    "moderator": _MOD_PERMS,
    "admin": _ADMIN_PERMS,
    "owner": _OWNER_PERMS,
}


def is_admin_role(role: str | None) -> bool:
    return (role or "").lower() in ADMIN_ROLES


def has_permission(role: str | None, perm: str) -> bool:
    perms = PERMISSION_MATRIX.get((role or "user").lower(), frozenset())
    return perm in perms


def require_permission(user: dict | None, perm: str) -> dict:
    """Enforce permission from DB-backed user record; raises 401/403 on failure."""
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if not has_permission(user.get("role"), perm):
        raise HTTPException(status_code=403, detail=f"Missing permission: {perm}")
    return user
