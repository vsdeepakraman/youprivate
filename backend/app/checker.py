import json
import sqlite3
from typing import Any

from .db import utc_now_iso
from .llm import llm_check
from .schemas import CheckerResult, PolicySnapshot, Stage, VideoFacts


def _normalize_facts(video_facts: VideoFacts | dict[str, Any]) -> VideoFacts:
    if isinstance(video_facts, VideoFacts):
        return video_facts
    return VideoFacts.model_validate(video_facts)


def _find_keyword_match(facts: VideoFacts, keywords: list[str]) -> tuple[str, str] | None:
    title = (facts.title or "").lower()
    description = (facts.description or "").lower()
    tags_lower = [t.lower() for t in (facts.tags or [])]

    for raw_kw in keywords:
        kw = raw_kw.strip().lower()
        if not kw:
            continue
        if kw in title:
            return raw_kw, "title"
        if kw in description:
            return raw_kw, "description"
        if any(kw in tag for tag in tags_lower):
            return raw_kw, "tags"
    return None


def _missing_required_fields(facts: VideoFacts) -> list[str]:
    missing: list[str] = []
    if not (facts.id or "").strip():
        missing.append("id")
    if not (facts.title or "").strip():
        missing.append("title")
    if not (facts.channel_id or "").strip():
        missing.append("channel_id")
    if not (facts.category_id or "").strip():
        missing.append("category_id")
    if facts.madeForKids is None:
        missing.append("madeForKids")
    if facts.ageRestricted is None:
        missing.append("ageRestricted")
    if facts.embeddable is None:
        missing.append("embeddable")
    return missing


def _find_preferred_topic_match(facts: VideoFacts, preferred_topics: list[str]) -> str | None:
    haystack_parts = [
        (facts.title or "").lower(),
        (facts.description or "").lower(),
        " ".join(t.lower() for t in (facts.tags or [])),
    ]
    haystack = " ".join(haystack_parts)
    for raw_topic in preferred_topics:
        topic = raw_topic.strip().lower()
        if topic and topic in haystack:
            return raw_topic
    return None


def evaluate_pure_rules(
    video_facts: VideoFacts | dict[str, Any],
    policy: PolicySnapshot | dict[str, Any],
    policy_version: int,
) -> CheckerResult | None:
    """
    Pure Python deterministic rules 0-8 (zero network calls).
    Returns CheckerResult if rules 0-8 match, or None when rule 9 (LLM gray area) applies.
    """
    facts = _normalize_facts(video_facts)
    pol = policy if isinstance(policy, PolicySnapshot) else PolicySnapshot.model_validate(policy)

    # Rule 0: video on parent-blocked list -> BLOCK
    if facts.id in set(pol.blocked_videos):
        return CheckerResult(
            outcome="BLOCK",
            reason=f"Video '{facts.id}' is on parent-blocked list",
            rule_fired="rule_0_blocked_video",
            policy_version=policy_version,
            evidence=[f"blocked_videos:{facts.id}"],
        )

    # Rule 1: embeddable == false -> BLOCK
    if facts.embeddable is False:
        return CheckerResult(
            outcome="BLOCK",
            reason="Video is not embeddable",
            rule_fired="rule_1_not_embeddable",
            policy_version=policy_version,
            evidence=["embeddable:false"],
        )

    # Rule 2: channel on blocked list -> BLOCK
    if facts.channel_id and facts.channel_id in set(pol.blocked_channels):
        return CheckerResult(
            outcome="BLOCK",
            reason=f"Channel '{facts.channel_id}' is on blocked list",
            rule_fired="rule_2_blocked_channel",
            policy_version=policy_version,
            evidence=[f"blocked_channels:{facts.channel_id}"],
        )

    # Rule 3: blocked keyword in title/description/tags -> BLOCK
    kw_hit = _find_keyword_match(facts, pol.blocked_keywords)
    if kw_hit is not None:
        kw, location = kw_hit
        return CheckerResult(
            outcome="BLOCK",
            reason=f"Blocked keyword '{kw}' found in {location}",
            rule_fired="rule_3_blocked_keyword",
            policy_version=policy_version,
            evidence=[f"keyword:{kw}", f"field:{location}"],
        )

    # Rule 4: blocked category -> BLOCK
    if facts.category_id and facts.category_id in set(pol.blocked_categories):
        return CheckerResult(
            outcome="BLOCK",
            reason=f"Category '{facts.category_id}' is on blocked list",
            rule_fired="rule_4_blocked_category",
            policy_version=policy_version,
            evidence=[f"blocked_categories:{facts.category_id}"],
        )

    # Rule 5: ageRestricted == true -> BLOCK
    if facts.ageRestricted is True:
        return CheckerResult(
            outcome="BLOCK",
            reason="Video is age-restricted",
            rule_fired="rule_5_age_restricted",
            policy_version=policy_version,
            evidence=["ageRestricted:true"],
        )

    # Rule 6: parent-approved video, or channel on allowed list -> ALLOW
    if facts.id in set(pol.approved_videos):
        return CheckerResult(
            outcome="ALLOW",
            reason=f"Video '{facts.id}' is parent-approved",
            rule_fired="rule_6_approved_video",
            policy_version=policy_version,
            evidence=[f"approved_videos:{facts.id}"],
        )
    if facts.channel_id and facts.channel_id in set(pol.allowed_channels):
        return CheckerResult(
            outcome="ALLOW",
            reason=f"Channel '{facts.channel_id}' is on allowed list",
            rule_fired="rule_6_allowed_channel",
            policy_version=policy_version,
            evidence=[f"allowed_channels:{facts.channel_id}"],
        )

    # Rule 7: required metadata missing -> ASK_PARENT
    missing = _missing_required_fields(facts)
    if missing:
        return CheckerResult(
            outcome="ASK_PARENT",
            reason=f"Required metadata missing: {', '.join(missing)}",
            rule_fired="rule_7_missing_metadata",
            policy_version=policy_version,
            evidence=[f"missing:{field}" for field in missing],
        )

    # Rule 8: matches a preferred topic AND madeForKids == true -> ALLOW
    topic_hit = _find_preferred_topic_match(facts, pol.preferred_topics)
    if topic_hit is not None and facts.madeForKids is True:
        return CheckerResult(
            outcome="ALLOW",
            reason=f"Matches preferred topic '{topic_hit}' and madeForKids is true",
            rule_fired="rule_8_preferred_topic_kids",
            policy_version=policy_version,
            evidence=[f"topic:{topic_hit}", "madeForKids:true"],
        )

    return None


def _get_cached_llm_result(
    conn: sqlite3.Connection,
    video_id: str,
    policy_version: int,
) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT result_json FROM llm_cache
        WHERE video_id = ? AND policy_version = ?
        """,
        (video_id, policy_version),
    ).fetchone()
    if row is None:
        return None
    return json.loads(row["result_json"])


def _save_cached_llm_result(
    conn: sqlite3.Connection,
    video_id: str,
    policy_version: int,
    result: dict[str, Any],
) -> None:
    conn.execute(
        """
        INSERT OR REPLACE INTO llm_cache (video_id, policy_version, result_json, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (video_id, policy_version, json.dumps(result), utc_now_iso()),
    )


def check_video(
    video_facts: VideoFacts | dict[str, Any],
    policy: PolicySnapshot | dict[str, Any],
    policy_version: int,
    conn: sqlite3.Connection | None = None,
) -> CheckerResult:
    """Run deterministic rules 0-8, falling back to rule 9 (llm_check) for gray areas."""
    facts = _normalize_facts(video_facts)
    pure_result = evaluate_pure_rules(facts, policy, policy_version)
    if pure_result is not None:
        return pure_result

    # Rule 9: gray area -> llm_check (cached by video_id, policy_version)
    llm_res: dict[str, Any] | None = None
    if conn is not None:
        llm_res = _get_cached_llm_result(conn, facts.id, policy_version)

    if llm_res is None:
        llm_res = llm_check(facts.model_dump())
        if conn is not None:
            _save_cached_llm_result(conn, facts.id, policy_version, llm_res)

    outcome = llm_res.get("outcome", "ASK_PARENT")
    if outcome not in {"BLOCK", "ASK_PARENT"}:
        outcome = "ASK_PARENT"

    raw_reason = str(llm_res.get("reason", "Requires parent review")).strip()
    evidence = [str(e) for e in llm_res.get("evidence", [])]

    return CheckerResult(
        outcome=outcome,
        reason=f"AI assessment (metadata only): {raw_reason}",
        rule_fired="rule_9_llm",
        policy_version=policy_version,
        evidence=evidence,
    )


def log_decision(
    conn: sqlite3.Connection,
    family_id: str,
    video_id: str,
    result: CheckerResult,
    stage: Stage,
) -> None:
    conn.execute(
        """
        INSERT INTO decisions (
            family_id, video_id, outcome, reason, rule_fired,
            policy_version, stage, evidence_json, timestamp
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            family_id,
            video_id,
            result.outcome,
            result.reason,
            result.rule_fired,
            result.policy_version,
            stage,
            json.dumps(result.evidence),
            utc_now_iso(),
        ),
    )


def revalidate_approved_pool(
    conn: sqlite3.Connection,
    family_id: str,
    policy: PolicySnapshot,
    policy_version: int,
) -> list[str]:
    """
    On policy save, re-run pure rules over approved_pool and drop entries that now fail.
    Returns the list of dropped video_ids.
    """
    rows = conn.execute(
        """
        SELECT ap.video_id, vc.facts_json
        FROM approved_pool ap
        LEFT JOIN videos_cache vc ON vc.video_id = ap.video_id
        WHERE ap.family_id = ?
        """,
        (family_id,),
    ).fetchall()

    dropped: list[str] = []
    for row in rows:
        vid = row["video_id"]
        if row["facts_json"] is None:
            dropped.append(vid)
            continue
        facts = json.loads(row["facts_json"])
        pure_res = evaluate_pure_rules(facts, policy, policy_version)
        if pure_res is None or pure_res.outcome != "ALLOW":
            dropped.append(vid)

    if dropped:
        placeholders = ",".join("?" for _ in dropped)
        conn.execute(
            f"DELETE FROM approved_pool WHERE family_id = ? AND video_id IN ({placeholders})",
            [family_id, *dropped],
        )

    return dropped


def get_latest_policy(conn: sqlite3.Connection, family_id: str) -> tuple[int, PolicySnapshot, str] | None:
    row = conn.execute(
        """
        SELECT version, json_snapshot, created_at
        FROM policies
        WHERE family_id = ?
        ORDER BY version DESC
        LIMIT 1
        """,
        (family_id,),
    ).fetchone()
    if row is None:
        return None
    return (
        int(row["version"]),
        PolicySnapshot.model_validate(json.loads(row["json_snapshot"])),
        str(row["created_at"]),
    )


def save_policy_version(
    conn: sqlite3.Connection,
    family_id: str,
    policy: PolicySnapshot,
) -> tuple[int, PolicySnapshot, str]:
    latest = get_latest_policy(conn, family_id)
    next_version = 1 if latest is None else latest[0] + 1
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO policies (family_id, version, json_snapshot, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (family_id, next_version, json.dumps(policy.model_dump()), now),
    )
    revalidate_approved_pool(conn, family_id, policy, next_version)
    conn.commit()
    return next_version, policy, now

