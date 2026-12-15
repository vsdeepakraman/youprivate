import sqlite3
from fastapi.testclient import TestClient

from app.db import DEFAULT_FAMILY_ID, init_db
from app.main import create_app


EXPECTED_TABLES = {
    "families",
    "users",
    "policies",
    "videos_cache",
    "decisions",
    "approvals",
    "approved_pool",
    "shares",
    "llm_cache",
}

EXPECTED_ROUTES = {
    ("/api/auth/parent-login", "POST"),
    ("/api/auth/child-session", "POST"),
    ("/api/parent/policy", "GET"),
    ("/api/parent/policy", "PUT"),
    ("/api/parent/policies/{version}", "GET"),
    ("/api/parent/intent/parse", "POST"),
    ("/api/parent/intent/confirm", "POST"),
    ("/api/parent/approvals", "GET"),
    ("/api/parent/approvals/{approval_id}/decide", "POST"),
    ("/api/parent/decisions", "GET"),
    ("/api/parent/feed/refresh", "POST"),
    ("/api/parent/shared", "GET"),
    ("/api/child/feed", "GET"),
    ("/api/child/search", "GET"),
    ("/api/child/up-next", "GET"),
    ("/api/child/play-token", "POST"),
    ("/api/child/share", "POST"),
}


def test_migrations_and_seed(tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    init_db(str(db_file))

    conn = sqlite3.connect(db_file)
    try:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert EXPECTED_TABLES.issubset(tables)

        fam = conn.execute(
            "SELECT id FROM families WHERE id = ?", (DEFAULT_FAMILY_ID,)
        ).fetchone()
        assert fam is not None

        roles = {
            row[0]
            for row in conn.execute(
                "SELECT role FROM users WHERE family_id = ?", (DEFAULT_FAMILY_ID,)
            ).fetchall()
        }
        assert roles == {"parent", "child"}

        pol = conn.execute(
            "SELECT version FROM policies WHERE family_id = ?", (DEFAULT_FAMILY_ID,)
        ).fetchone()
        assert pol is not None and pol[0] == 1
    finally:
        conn.close()


def test_app_boots_and_openapi_lists_all_endpoints(tmp_path, monkeypatch):
    db_file = tmp_path / "app.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    app = create_app()

    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}

        docs = client.get("/docs")
        assert docs.status_code == 200

        schema = client.get("/openapi.json").json()
        discovered = set()
        for path, methods in schema["paths"].items():
            for method in methods:
                discovered.add((path, method.upper()))

        assert EXPECTED_ROUTES.issubset(discovered)
