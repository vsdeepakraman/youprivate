from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
import sqlite3
from pathlib import Path

from .config import get_settings

DEFAULT_FAMILY_ID = "fam_demo"
DEFAULT_PARENT_ID = "usr_parent_demo"
DEFAULT_CHILD_ID = "usr_child_demo"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS families (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    family_id TEXT NOT NULL REFERENCES families(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK(role IN ('parent', 'child')),
    display_name TEXT NOT NULL,
    pin_hash TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS policies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    family_id TEXT NOT NULL REFERENCES families(id) ON DELETE CASCADE,
    version INTEGER NOT NULL,
    json_snapshot TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(family_id, version)
);

CREATE TABLE IF NOT EXISTS videos_cache (
    video_id TEXT PRIMARY KEY,
    facts_json TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    ttl INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    family_id TEXT NOT NULL REFERENCES families(id) ON DELETE CASCADE,
    video_id TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK(outcome IN ('ALLOW', 'BLOCK', 'ASK_PARENT')),
    reason TEXT NOT NULL,
    rule_fired TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    stage TEXT NOT NULL CHECK(stage IN ('feed', 'play', 'search')),
    evidence_json TEXT NOT NULL DEFAULT '[]',
    timestamp TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS approvals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    family_id TEXT NOT NULL REFERENCES families(id) ON DELETE CASCADE,
    video_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('pending', 'approved', 'blocked')),
    reason TEXT NOT NULL,
    rule_fired TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    decided_at TEXT,
    UNIQUE(family_id, video_id)
);

CREATE TABLE IF NOT EXISTS approved_pool (
    family_id TEXT NOT NULL REFERENCES families(id) ON DELETE CASCADE,
    video_id TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    decided_at TEXT NOT NULL,
    PRIMARY KEY(family_id, video_id)
);

CREATE TABLE IF NOT EXISTS shares (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    family_id TEXT NOT NULL REFERENCES families(id) ON DELETE CASCADE,
    video_id TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS llm_cache (
    video_id TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY(video_id, policy_version)
);

CREATE TABLE IF NOT EXISTS handovers (
    family_id TEXT PRIMARY KEY REFERENCES families(id) ON DELETE CASCADE,
    expires_at INTEGER NOT NULL,
    duration_minutes REAL NOT NULL,
    started_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_decisions_family_outcome
    ON decisions(family_id, outcome, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_approvals_family_status
    ON approvals(family_id, status);
CREATE INDEX IF NOT EXISTS idx_shares_family_created
    ON shares(family_id, created_at DESC);
"""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_pin(pin: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, 120_000)
    return f"pbkdf2_sha256${salt.hex()}${digest.hex()}"


def verify_pin(pin: str, stored_hash: str) -> bool:
    try:
        scheme, salt_hex, digest_hex = stored_hash.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, 120_000)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def get_default_policy_snapshot() -> dict:
    return {
        "blocked_videos": [],
        "approved_videos": [],
        "blocked_channels": [],
        "allowed_channels": [],
        "blocked_keywords": ["prank", "scary", "gore", "gambling"],
        "blocked_categories": ["20"],
        "preferred_topics": ["science", "space", "math", "animals"],
        "child_age_limit": 8,
    }


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    resolved_path = db_path or get_settings().database_path
    Path(resolved_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(resolved_path, timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=15000;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: str | None = None) -> None:
    settings = get_settings()
    conn = get_connection(db_path or settings.database_path)
    try:
        conn.executescript(SCHEMA_SQL)
        now = utc_now_iso()

        fam_exists = conn.execute(
            "SELECT 1 FROM families WHERE id = ?", (DEFAULT_FAMILY_ID,)
        ).fetchone()
        if not fam_exists:
            conn.execute(
                "INSERT INTO families (id, name, created_at) VALUES (?, ?, ?)",
                (DEFAULT_FAMILY_ID, "Demo Family", now),
            )

        parent_exists = conn.execute(
            "SELECT 1 FROM users WHERE id = ?", (DEFAULT_PARENT_ID,)
        ).fetchone()
        if not parent_exists:
            conn.execute(
                """
                INSERT INTO users (id, family_id, role, display_name, pin_hash, created_at)
                VALUES (?, ?, 'parent', ?, ?, ?)
                """,
                (
                    DEFAULT_PARENT_ID,
                    DEFAULT_FAMILY_ID,
                    "Parent",
                    hash_pin(settings.seed_parent_pin),
                    now,
                ),
            )

        child_exists = conn.execute(
            "SELECT 1 FROM users WHERE id = ?", (DEFAULT_CHILD_ID,)
        ).fetchone()
        if not child_exists:
            conn.execute(
                """
                INSERT INTO users (id, family_id, role, display_name, pin_hash, created_at)
                VALUES (?, ?, 'child', ?, NULL, ?)
                """,
                (DEFAULT_CHILD_ID, DEFAULT_FAMILY_ID, "Kiddo", now),
            )

        policy_exists = conn.execute(
            "SELECT 1 FROM policies WHERE family_id = ?", (DEFAULT_FAMILY_ID,)
        ).fetchone()
        if not policy_exists:
            conn.execute(
                """
                INSERT INTO policies (family_id, version, json_snapshot, created_at)
                VALUES (?, 1, ?, ?)
                """,
                (DEFAULT_FAMILY_ID, json.dumps(get_default_policy_snapshot()), now),
            )

        conn.commit()
    finally:
        conn.close()
