import json
import time
from fastapi import APIRouter, Depends, HTTPException, Query, status

from ..auth import AuthContext, create_session_token, get_handover_status, require_parent
from ..checker import get_latest_policy, save_policy_version
from ..db import get_connection, utc_now_iso
from ..feed import add_to_approved_pool, refresh_family_feed
from ..llm import parse_parent_intent
from ..schemas import (
    ApprovalDecisionRequest,
    ApprovalItem,
    DecisionLogItem,
    FeedRefreshResponse,
    HandoverRequest,
    HandoverResponse,
    IntentConfirmRequest,
    IntentParseRequest,
    IntentParseResponse,
    Outcome,
    PolicyResponse,
    PolicySnapshot,
    ScreentimeStatusResponse,
    SharedItem,
)
from ..youtube import get_cached_video_facts

router = APIRouter(prefix="/api/parent", tags=["parent"])


@router.get("/policy", response_model=PolicyResponse)
def get_current_policy(user: AuthContext = Depends(require_parent)) -> PolicyResponse:
    conn = get_connection()
    try:
        latest = get_latest_policy(conn, user.family_id)
    finally:
        conn.close()

    if latest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No policy found for family",
        )

    version, policy, created_at = latest
    return PolicyResponse(
        family_id=user.family_id,
        version=version,
        policy=policy,
        created_at=created_at,
    )


@router.get("/policies/{version}", response_model=PolicyResponse)
def get_policy_version(
    version: int,
    user: AuthContext = Depends(require_parent),
) -> PolicyResponse:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT family_id, version, json_snapshot, created_at
            FROM policies
            WHERE family_id = ? AND version = ?
            LIMIT 1
            """,
            (user.family_id, version),
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Policy version {version} not found",
        )

    return PolicyResponse(
        family_id=row["family_id"],
        version=row["version"],
        policy=PolicySnapshot.model_validate(json.loads(row["json_snapshot"])),
        created_at=row["created_at"],
    )


@router.put("/policy", response_model=PolicyResponse)
def update_policy(
    body: PolicySnapshot,
    user: AuthContext = Depends(require_parent),
) -> PolicyResponse:
    conn = get_connection()
    try:
        version, policy, created_at = save_policy_version(conn, user.family_id, body)
    finally:
        conn.close()

    return PolicyResponse(
        family_id=user.family_id,
        version=version,
        policy=policy,
        created_at=created_at,
    )


@router.post("/intent/parse", response_model=IntentParseResponse)
def parse_intent(
    body: IntentParseRequest,
    user: AuthContext = Depends(require_parent),
) -> IntentParseResponse:
    conn = get_connection()
    try:
        latest = get_latest_policy(conn, user.family_id)
    finally:
        conn.close()

    if latest is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No policy found")

    _, current_policy, _ = latest
    return parse_parent_intent(body.text, current_policy)


@router.post("/intent/confirm", response_model=PolicyResponse)
def confirm_intent(
    body: IntentConfirmRequest,
    user: AuthContext = Depends(require_parent),
) -> PolicyResponse:
    proposed = body.proposed_policy.model_copy(deep=True)
    for query_key, channel_id in body.channel_selections.items():
        if not channel_id:
            continue
        target = body.channel_targets.get(query_key, "blocked_channels")
        target_list = getattr(proposed, target)
        if channel_id not in target_list:
            target_list.append(channel_id)

    conn = get_connection()
    try:
        version, policy, created_at = save_policy_version(conn, user.family_id, proposed)
    finally:
        conn.close()

    return PolicyResponse(
        family_id=user.family_id,
        version=version,
        policy=policy,
        created_at=created_at,
    )


@router.get("/approvals", response_model=list[ApprovalItem])
def list_approvals(
    status_filter: str = Query(default="pending", alias="status"),
    user: AuthContext = Depends(require_parent),
) -> list[ApprovalItem]:
    conn = get_connection()
    try:
        if status_filter == "all":
            rows = conn.execute(
                """
                SELECT * FROM approvals
                WHERE family_id = ?
                ORDER BY created_at DESC, id DESC
                """,
                (user.family_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM approvals
                WHERE family_id = ? AND status = ?
                ORDER BY created_at DESC, id DESC
                """,
                (user.family_id, status_filter),
            ).fetchall()

        items: list[ApprovalItem] = []
        for row in rows:
            facts = get_cached_video_facts(conn, row["video_id"], allow_stale=True)
            items.append(
                ApprovalItem(
                    id=int(row["id"]),
                    family_id=row["family_id"],
                    video_id=row["video_id"],
                    status=row["status"],
                    reason=row["reason"],
                    rule_fired=row["rule_fired"],
                    policy_version=int(row["policy_version"]),
                    created_at=row["created_at"],
                    decided_at=row["decided_at"],
                    video=facts,
                )
            )
        return items
    finally:
        conn.close()


@router.post("/approvals/{approval_id}/decide", response_model=ApprovalItem)
def decide_approval(
    approval_id: int,
    body: ApprovalDecisionRequest,
    user: AuthContext = Depends(require_parent),
) -> ApprovalItem:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM approvals WHERE id = ? AND family_id = ?",
            (approval_id, user.family_id),
        ).fetchone()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Approval item not found",
            )

        latest = get_latest_policy(conn, user.family_id)
        if latest is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No policy found")

        _, current_policy, _ = latest
        updated_policy = current_policy.model_copy(deep=True)
        vid = row["video_id"]

        if body.decision == "approved":
            updated_policy.blocked_videos = [v for v in updated_policy.blocked_videos if v != vid]
            if vid not in updated_policy.approved_videos:
                updated_policy.approved_videos.append(vid)
        else:
            updated_policy.approved_videos = [v for v in updated_policy.approved_videos if v != vid]
            if vid not in updated_policy.blocked_videos:
                updated_policy.blocked_videos.append(vid)

        now = utc_now_iso()
        conn.execute(
            "UPDATE approvals SET status = ?, decided_at = ? WHERE id = ?",
            (body.decision, now, approval_id),
        )
        new_version, _, _ = save_policy_version(conn, user.family_id, updated_policy)

        if body.decision == "approved":
            add_to_approved_pool(conn, user.family_id, vid, new_version)
            conn.commit()

        updated_row = conn.execute(
            "SELECT * FROM approvals WHERE id = ?",
            (approval_id,),
        ).fetchone()
        facts = get_cached_video_facts(conn, vid, allow_stale=True)
        return ApprovalItem(
            id=int(updated_row["id"]),
            family_id=updated_row["family_id"],
            video_id=updated_row["video_id"],
            status=updated_row["status"],
            reason=updated_row["reason"],
            rule_fired=updated_row["rule_fired"],
            policy_version=int(updated_row["policy_version"]),
            created_at=updated_row["created_at"],
            decided_at=updated_row["decided_at"],
            video=facts,
        )
    finally:
        conn.close()


@router.get("/decisions", response_model=list[DecisionLogItem])
def list_decisions(
    outcome: Outcome | None = Query(default=None),
    user: AuthContext = Depends(require_parent),
) -> list[DecisionLogItem]:
    conn = get_connection()
    try:
        if outcome is not None:
            rows = conn.execute(
                """
                SELECT * FROM decisions
                WHERE family_id = ? AND outcome = ?
                ORDER BY id DESC
                LIMIT 200
                """,
                (user.family_id, outcome),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM decisions
                WHERE family_id = ?
                ORDER BY id DESC
                LIMIT 200
                """,
                (user.family_id,),
            ).fetchall()

        return [
            DecisionLogItem(
                id=int(row["id"]),
                family_id=row["family_id"],
                video_id=row["video_id"],
                outcome=row["outcome"],
                reason=row["reason"],
                rule_fired=row["rule_fired"],
                policy_version=int(row["policy_version"]),
                stage=row["stage"],
                evidence=json.loads(row["evidence_json"]),
                timestamp=row["timestamp"],
                video=get_cached_video_facts(conn, row["video_id"], allow_stale=True),
            )
            for row in rows
        ]
    finally:
        conn.close()


@router.post("/feed/refresh", response_model=FeedRefreshResponse)
def refresh_feed(
    user: AuthContext = Depends(require_parent),
) -> FeedRefreshResponse:
    conn = get_connection()
    try:
        return refresh_family_feed(conn, user.family_id)
    finally:
        conn.close()


@router.get("/shared", response_model=list[SharedItem])
def list_shared(
    user: AuthContext = Depends(require_parent),
) -> list[SharedItem]:
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT * FROM shares
            WHERE family_id = ?
            ORDER BY id DESC
            LIMIT 100
            """,
            (user.family_id,),
        ).fetchall()
        return [
            SharedItem(
                id=int(row["id"]),
                family_id=row["family_id"],
                video_id=row["video_id"],
                created_at=row["created_at"],
                video=get_cached_video_facts(conn, row["video_id"], allow_stale=True),
            )
            for row in rows
        ]
    finally:
        conn.close()


@router.get("/screentime", response_model=ScreentimeStatusResponse)
def get_parent_screentime_status(
    user: AuthContext = Depends(require_parent),
) -> ScreentimeStatusResponse:
    return ScreentimeStatusResponse(**get_handover_status(user.family_id))


@router.post("/handover", response_model=HandoverResponse)
def handover_to_child(
    body: HandoverRequest,
    user: AuthContext = Depends(require_parent),
) -> HandoverResponse:
    duration_seconds = max(1, int(round(body.minutes * 60)))
    expires_at = int(time.time()) + duration_seconds
    now = utc_now_iso()

    conn = get_connection()
    try:
        child = conn.execute(
            """
            SELECT id, family_id, display_name
            FROM users
            WHERE family_id = ? AND role = 'child'
            LIMIT 1
            """,
            (user.family_id,),
        ).fetchone()
        if child is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Child profile not found",
            )

        conn.execute(
            """
            INSERT INTO handovers (family_id, expires_at, duration_minutes, started_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(family_id) DO UPDATE SET
                expires_at = excluded.expires_at,
                duration_minutes = excluded.duration_minutes,
                started_at = excluded.started_at
            """,
            (user.family_id, expires_at, body.minutes, now),
        )
        conn.commit()
    finally:
        conn.close()

    token = create_session_token(
        user_id=child["id"],
        family_id=child["family_id"],
        role="child",
        display_name=child["display_name"],
        ttl_seconds=max(3600, duration_seconds + 300),
    )
    return HandoverResponse(
        access_token=token,
        role="child",
        family_id=child["family_id"],
        user_id=child["id"],
        display_name=child["display_name"],
        expires_at=expires_at,
        duration_minutes=body.minutes,
        remaining_seconds=duration_seconds,
    )


@router.post("/unlock-child", response_model=ScreentimeStatusResponse)
def unlock_child_device(
    user: AuthContext = Depends(require_parent),
) -> ScreentimeStatusResponse:
    conn = get_connection()
    try:
        conn.execute("DELETE FROM handovers WHERE family_id = ?", (user.family_id,))
        conn.commit()
    finally:
        conn.close()
    return ScreentimeStatusResponse(active=False, locked=False, expires_at=None, remaining_seconds=None)
