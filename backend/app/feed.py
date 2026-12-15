import json
import sqlite3

from .checker import check_video, get_latest_policy, log_decision
from .config import get_settings
from .db import utc_now_iso
from .schemas import (
    CheckerResult,
    ChildSearchResponse,
    ChildVideoCard,
    FeedRefreshResponse,
    VideoFacts,
)
from .youtube import (
    fetch_channel_videos,
    get_all_mock_candidates,
    get_cached_video_facts,
    get_videos_facts_batch,
    search_youtube_candidates,
)


def card_from_facts(facts: VideoFacts) -> ChildVideoCard:
    return ChildVideoCard(
        video_id=facts.id,
        title=facts.title or "Untitled video",
        channel_id=facts.channel_id,
        channel_title=facts.channel_title,
        thumbnail_url=facts.thumbnail_url,
        tags=list(facts.tags or []),
    )


def enqueue_approval(
    conn: sqlite3.Connection,
    family_id: str,
    video_id: str,
    result: CheckerResult,
) -> None:
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO approvals (
            family_id, video_id, status, reason, rule_fired,
            policy_version, created_at, decided_at
        )
        VALUES (?, ?, 'pending', ?, ?, ?, ?, NULL)
        ON CONFLICT(family_id, video_id) DO UPDATE SET
            status = 'pending',
            reason = excluded.reason,
            rule_fired = excluded.rule_fired,
            policy_version = excluded.policy_version,
            created_at = excluded.created_at,
            decided_at = NULL
        """,
        (family_id, video_id, result.reason, result.rule_fired, result.policy_version, now),
    )


def add_to_approved_pool(
    conn: sqlite3.Connection,
    family_id: str,
    video_id: str,
    policy_version: int,
) -> None:
    conn.execute(
        """
        INSERT OR REPLACE INTO approved_pool (family_id, video_id, policy_version, decided_at)
        VALUES (?, ?, ?, ?)
        """,
        (family_id, video_id, policy_version, utc_now_iso()),
    )


def remove_from_approved_pool(
    conn: sqlite3.Connection,
    family_id: str,
    video_id: str,
) -> None:
    conn.execute(
        "DELETE FROM approved_pool WHERE family_id = ? AND video_id = ?",
        (family_id, video_id),
    )


def refresh_family_feed(conn: sqlite3.Connection, family_id: str) -> FeedRefreshResponse:
    latest = get_latest_policy(conn, family_id)
    if latest is None:
        return FeedRefreshResponse(
            policy_version=0,
            evaluated_count=0,
            allowed_count=0,
            blocked_count=0,
            asked_count=0,
        )
    version, policy, _ = latest
    settings = get_settings()

    candidates_by_id: dict[str, VideoFacts] = {}
    if settings.mock_mode:
        for v in get_all_mock_candidates(conn):
            candidates_by_id[v.id] = v
    else:
        # Remove mock placeholder entries when refreshing in live mode
        conn.execute(
            "DELETE FROM approved_pool WHERE family_id = ? AND video_id LIKE 'DEMO_%'",
            (family_id,),
        )
        for topic in policy.preferred_topics[:5]:
            search_q = topic if "kid" in topic.lower() else f"{topic} for kids"
            try:
                for v in search_youtube_candidates(conn, search_q, max_results=6):
                    candidates_by_id[v.id] = v
            except Exception:
                continue
        for cid in policy.allowed_channels[:5]:
            try:
                for v in fetch_channel_videos(conn, cid, max_results=6):
                    candidates_by_id[v.id] = v
            except Exception:
                continue
        if policy.approved_videos:
            try:
                for vid, facts in get_videos_facts_batch(conn, policy.approved_videos).items():
                    candidates_by_id[vid] = facts
            except Exception:
                pass
        # If YouTube API timed out / failed for all queries, fall back to cached live videos
        if not candidates_by_id:
            cached_rows = conn.execute(
                "SELECT facts_json FROM videos_cache WHERE video_id NOT LIKE 'DEMO_%' LIMIT 40"
            ).fetchall()
            for r in cached_rows:
                facts = VideoFacts.model_validate(json.loads(r["facts_json"]))
                candidates_by_id[facts.id] = facts

    allowed_count = 0
    blocked_count = 0
    asked_count = 0

    for vid, facts in candidates_by_id.items():
        res = check_video(facts, policy, version, conn=conn)
        log_decision(conn, family_id, vid, res, stage="feed")
        if res.outcome == "ALLOW":
            allowed_count += 1
            add_to_approved_pool(conn, family_id, vid, version)
        elif res.outcome == "BLOCK":
            blocked_count += 1
            remove_from_approved_pool(conn, family_id, vid)
        else:
            asked_count += 1
            remove_from_approved_pool(conn, family_id, vid)
            enqueue_approval(conn, family_id, vid, res)

    conn.commit()
    return FeedRefreshResponse(
        policy_version=version,
        evaluated_count=len(candidates_by_id),
        allowed_count=allowed_count,
        blocked_count=blocked_count,
        asked_count=asked_count,
    )


def get_child_feed_cards(conn: sqlite3.Connection, family_id: str) -> list[ChildVideoCard]:
    rows = conn.execute(
        """
        SELECT ap.video_id, vc.facts_json
        FROM approved_pool ap
        JOIN videos_cache vc ON vc.video_id = ap.video_id
        WHERE ap.family_id = ?
        ORDER BY ap.decided_at DESC, ap.video_id ASC
        """,
        (family_id,),
    ).fetchall()
    return [card_from_facts(VideoFacts.model_validate(json.loads(r["facts_json"]))) for r in rows]


def get_child_up_next(
    conn: sqlite3.Connection,
    family_id: str,
    video_id: str,
    limit: int = 6,
) -> list[ChildVideoCard]:
    current_facts = get_cached_video_facts(conn, video_id, allow_stale=True)
    current_channel = current_facts.channel_id if current_facts else None
    current_tags = {t.lower() for t in (current_facts.tags or [])} if current_facts else set()

    rows = conn.execute(
        """
        SELECT ap.video_id, vc.facts_json
        FROM approved_pool ap
        JOIN videos_cache vc ON vc.video_id = ap.video_id
        WHERE ap.family_id = ? AND ap.video_id != ?
        """,
        (family_id, video_id),
    ).fetchall()

    scored: list[tuple[int, ChildVideoCard]] = []
    for row in rows:
        facts = VideoFacts.model_validate(json.loads(row["facts_json"]))
        score = 0
        if current_channel and facts.channel_id == current_channel:
            score += 3
        overlap = current_tags & {t.lower() for t in (facts.tags or [])}
        score += len(overlap)
        scored.append((score, card_from_facts(facts)))

    scored.sort(key=lambda item: (-item[0], item[1].title.lower()))
    return [card for _, card in scored[:limit]]


def search_child_pool_and_youtube(
    conn: sqlite3.Connection,
    family_id: str,
    query: str,
) -> ChildSearchResponse:
    q = query.strip()
    latest = get_latest_policy(conn, family_id)
    if latest is None:
        return ChildSearchResponse(query=q, results=[], message="No videos found.")
    version, policy, _ = latest

    if not q:
        return ChildSearchResponse(query=q, results=get_child_feed_cards(conn, family_id))

    # Check query for blocked keywords first
    q_lower = q.lower()
    for raw_kw in policy.blocked_keywords:
        kw = raw_kw.strip().lower()
        if kw and kw in q_lower:
            blocked_res = CheckerResult(
                outcome="BLOCK",
                reason=f"Blocked keyword '{raw_kw}' found in search query",
                rule_fired="rule_3_blocked_keyword",
                policy_version=version,
                evidence=[f"keyword:{raw_kw}", "field:query"],
            )
            log_decision(conn, family_id, f"query:{q[:64]}", blocked_res, stage="search")
            conn.commit()
            return ChildSearchResponse(query=q, results=[], message="No videos found.")

    # Match approved pool first
    pool_cards = get_child_feed_cards(conn, family_id)
    matched: list[ChildVideoCard] = []
    seen_ids: set[str] = set()
    for card in pool_cards:
        haystack = " ".join(
            [card.title, card.channel_title or "", " ".join(card.tags)]
        ).lower()
        if q_lower in haystack:
            matched.append(card)
            seen_ids.add(card.video_id)

    # Call YouTube search only if approved pool results are few (< 3), capped and cached
    asked_count = 0
    if len(matched) < 3:
        try:
            candidates = search_youtube_candidates(conn, q, max_results=5)
        except Exception:
            candidates = []
        for facts in candidates:
            if facts.id in seen_ids:
                continue
            res = check_video(facts, policy, version, conn=conn)
            log_decision(conn, family_id, facts.id, res, stage="search")
            if res.outcome == "ALLOW":
                add_to_approved_pool(conn, family_id, facts.id, version)
                matched.append(card_from_facts(facts))
                seen_ids.add(facts.id)
            elif res.outcome == "ASK_PARENT":
                asked_count += 1
                enqueue_approval(conn, family_id, facts.id, res)
        conn.commit()

    if matched:
        msg = None
    elif asked_count > 0:
        msg = "We asked your parent"
    else:
        msg = "No videos found."

    return ChildSearchResponse(
        query=q,
        results=matched,
        message=msg,
    )
