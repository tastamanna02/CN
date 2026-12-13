"""Tests for dual-backend Database layer, versioned migrations, persistence, and /health."""

import os
import pytest
from fastapi.testclient import TestClient

from app import auth, db
from app.main import app


@pytest.fixture()
def fresh_sqlite(tmp_path):
    path = tmp_path / "persist.db"
    db.reset_db(database_url="", db_path=path)
    db.init_db()
    yield path
    db.reset_db(database_url="", db_path=None)


def test_migrations_idempotent_and_schema_versions(fresh_sqlite):
    db.init_db()
    db.init_db()
    versions = [r[0] for r in db.database.fetchall("SELECT version FROM schema_migrations ORDER BY version")]
    assert versions == [1, 2, 3, 4]


def test_unique_violation_and_persistence_across_restart(fresh_sqlite):
    u = auth.register_account("PersistUser", "password123", "Persist Display")
    db.save_message("lab_room", "PersistUser", "persisted hello", 1234.5)

    # Direct duplicate username_key raises UniqueViolation
    with pytest.raises(db.UniqueViolation):
        db.database.insert_returning_id(
            "INSERT INTO users (username, username_key, display_name, password_hash, role, created_at) VALUES (%s, %s, %s, %s, 'user', 1.0)",
            ("persistuser", "persistuser", "Dup", "h"),
        )

    # Simulate process restart with a brand new Database instance
    db.reset_db(database_url="", db_path=fresh_sqlite)
    loaded = db.get_user_by_username("PERSISTUSER")
    assert loaded is not None
    assert loaded["id"] == u["id"]
    msgs = db.get_recent_messages("lab_room", 10)
    assert len(msgs) == 1 and msgs[0]["text"] == "persisted hello"


def test_health_endpoint_reports_db_and_handles_failure(fresh_sqlite, monkeypatch):
    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "db": "sqlite"}

    monkeypatch.setattr(db, "health_check", lambda: False)
    r_fail = client.get("/health")
    assert r_fail.status_code == 503
    assert r_fail.json()["status"] == "error"


def test_postgres_url_masking():
    assert db._mask_postgres_host("postgresql://user:supersecret@ep-cool-123.neon.tech/neondb?sslmode=require") == "ep-cool-123.neon.tech"


@pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL", "").strip().startswith("postgres"),
    reason="TEST_DATABASE_URL not set",
)
def test_postgres_backend_end_to_end():
    pg_url = os.getenv("TEST_DATABASE_URL", "").strip()
    db.reset_db(database_url=pg_url)
    try:
        db.init_db()
        db.init_db()  # idempotent with advisory lock
        assert db.backend_name() == "postgres"
        assert db.health_check() is True

        uname = f"pg_user_{int(os.getpid())}"
        if db.get_user_by_username(uname) is None:
            auth.register_account(uname, "password123")
        with pytest.raises(auth.AuthError) as exc_info:
            auth.register_account(uname.upper(), "password123")
        assert exc_info.value.status_code == 409

        # Re-open Database object to verify persistence
        db.reset_db(database_url=pg_url)
        assert db.get_user_by_username(uname.upper()) is not None
    finally:
        db.reset_db(database_url="", db_path=None)
