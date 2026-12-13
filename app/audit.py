"""Immutable hash-chained admin audit log and verification utilities."""

import csv
import hashlib
import io
import json
import time
from typing import Any

from app import db

GENESIS_HASH = "0" * 64


def hash_ip(ip: str | None) -> str:
    """Return a salted/canonical SHA-256 hex prefix for an IP address."""
    raw = (ip or "unknown").strip()
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def _canonical_row_hash(
    prev_hash: str,
    actor_id: int | None,
    actor_name: str,
    action: str,
    target_type: str,
    target_id: str,
    target_name: str,
    details_json: str,
    ip_hash: str,
    created_at: float,
) -> str:
    payload = json.dumps(
        [
            prev_hash,
            actor_id,
            actor_name,
            action,
            target_type,
            target_id,
            target_name,
            details_json,
            ip_hash,
            f"{created_at:.6f}",
        ],
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def record_audit_tx(
    tx: db._Tx,
    actor_id: int | None,
    actor_name: str,
    action: str,
    target_type: str,
    target_id: str | int = "",
    target_name: str = "",
    details: dict[str, Any] | None = None,
    ip: str = "",
) -> int:
    """Append an immutable audit row inside an existing DB transaction."""
    prev_row = tx.fetchone("SELECT row_hash FROM admin_audit ORDER BY id DESC LIMIT 1")
    prev_hash = prev_row[0] if prev_row else GENESIS_HASH
    created_at = round(time.time(), 6)
    tid = str(target_id)
    details_json = json.dumps(details or {}, sort_keys=True, ensure_ascii=False)
    ip_h = hash_ip(ip)
    row_hash = _canonical_row_hash(
        prev_hash,
        actor_id,
        actor_name,
        action,
        target_type,
        tid,
        target_name,
        details_json,
        ip_h,
        created_at,
    )
    return tx.insert_returning_id(
        """
        INSERT INTO admin_audit
            (actor_id, actor_name, action, target_type, target_id, target_name, details, ip_hash, prev_hash, row_hash, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            actor_id,
            actor_name,
            action,
            target_type,
            tid,
            target_name,
            details_json,
            ip_h,
            prev_hash,
            row_hash,
            created_at,
        ),
    )


def record_audit(
    actor_id: int | None,
    actor_name: str,
    action: str,
    target_type: str,
    target_id: str | int = "",
    target_name: str = "",
    details: dict[str, Any] | None = None,
    ip: str = "",
) -> int:
    """Append an audit row in its own transaction."""
    with db.database.transaction() as tx:
        return record_audit_tx(
            tx,
            actor_id=actor_id,
            actor_name=actor_name,
            action=action,
            target_type=target_type,
            target_id=target_id,
            target_name=target_name,
            details=details,
            ip=ip,
        )


def query_audit(
    actor: str = "",
    action: str = "",
    target: str = "",
    from_ts: float | None = None,
    to_ts: float | None = None,
    page: int = 1,
    page_size: int = 50,
) -> dict[str, Any]:
    """Query filterable audit entries (newest first)."""
    clauses = ["1=1"]
    params: list[Any] = []
    if actor.strip():
        clauses.append("LOWER(actor_name) LIKE LOWER(%s)")
        params.append(f"%{actor.strip()}%")
    if action.strip():
        clauses.append("LOWER(action) LIKE LOWER(%s)")
        params.append(f"%{action.strip()}%")
    if target.strip():
        clauses.append("(LOWER(target_name) LIKE LOWER(%s) OR target_id = %s)")
        params.extend([f"%{target.strip()}%", target.strip()])
    if from_ts is not None:
        clauses.append("created_at >= %s")
        params.append(from_ts)
    if to_ts is not None:
        clauses.append("created_at <= %s")
        params.append(to_ts)

    where = " AND ".join(clauses)
    total_row = db.database.fetchone(f"SELECT COUNT(*) FROM admin_audit WHERE {where}", tuple(params))
    total = int(total_row[0]) if total_row else 0
    offset = max(0, (page - 1) * page_size)
    rows = db.database.fetchall(
        f"""
        SELECT id, actor_id, actor_name, action, target_type, target_id, target_name, details, ip_hash, prev_hash, row_hash, created_at
        FROM admin_audit
        WHERE {where}
        ORDER BY id DESC
        LIMIT %s OFFSET %s
        """,
        tuple(params + [page_size, offset]),
    )
    entries = []
    for r in rows:
        try:
            det = json.loads(r[7]) if r[7] else {}
        except Exception:
            det = {}
        entries.append(
            {
                "id": r[0],
                "actor_id": r[1],
                "actor_name": r[2],
                "action": r[3],
                "target_type": r[4],
                "target_id": r[5],
                "target_name": r[6],
                "details": det,
                "ip_hash": r[8],
                "prev_hash": r[9],
                "row_hash": r[10],
                "created_at": r[11],
            }
        )
    return {"entries": entries, "total": total, "page": page, "page_size": page_size}


def verify_audit_chain() -> dict[str, Any]:
    """Walk admin_audit in ascending order and return the first broken link, if any."""
    rows = db.database.fetchall(
        """
        SELECT id, actor_id, actor_name, action, target_type, target_id, target_name, details, ip_hash, prev_hash, row_hash, created_at
        FROM admin_audit
        ORDER BY id ASC
        """
    )
    expected_prev = GENESIS_HASH
    for r in rows:
        rid, actor_id, actor_name, action, target_type, target_id, target_name, details, ip_h, prev_hash, row_hash, created_at = r
        if prev_hash != expected_prev:
            return {"ok": False, "count": len(rows), "broken_id": rid, "reason": "prev_hash mismatch"}
        expected_hash = _canonical_row_hash(
            prev_hash,
            actor_id,
            actor_name,
            action,
            target_type,
            target_id,
            target_name,
            details,
            ip_h,
            float(created_at),
        )
        if row_hash != expected_hash:
            return {"ok": False, "count": len(rows), "broken_id": rid, "reason": "row_hash mismatch"}
        expected_prev = row_hash
    return {"ok": True, "count": len(rows)}


def export_audit_csv(limit: int = 5000) -> str:
    """Export audit log entries as CSV (never contains secrets)."""
    data = query_audit(page=1, page_size=limit)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "created_at", "actor_name", "action", "target_type", "target_id", "target_name", "details", "ip_hash", "row_hash"])
    for e in data["entries"]:
        writer.writerow([
            e["id"],
            e["created_at"],
            e["actor_name"],
            e["action"],
            e["target_type"],
            e["target_id"],
            e["target_name"],
            json.dumps(e["details"], ensure_ascii=False),
            e["ip_hash"],
            e["row_hash"],
        ])
    return buf.getvalue()
