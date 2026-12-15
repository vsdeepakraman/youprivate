from fastapi import APIRouter, Depends, HTTPException, Query, status

from ..auth import (
    AuthContext,
    create_play_token,
    get_handover_status,
    require_child,
    verify_play_token,
)
from ..checker import check_video, get_latest_policy, log_decision
from ..db import get_connection, utc_now_iso
from ..feed import (
    add_to_approved_pool,
    card_from_facts,
    enqueue_approval,
    get_child_feed_cards,
    get_child_up_next,
    remove_from_approved_pool,
    search_child_pool_and_youtube,
)
from ..schemas import (
    ChildSearchResponse,
    ChildShareRequest,
    ChildShareResponse,
    ChildVideoCard,
    PlayTokenRequest,
    PlayTokenResponse,
    PlayVerifyRequest,
    PlayVerifyResponse,
    ScreentimeStatusResponse,
    VideoFacts,
)
from ..youtube import get_video_facts

router = APIRouter(prefix="/api/child", tags=["child"])


@router.get("/screentime", response_model=ScreentimeStatusResponse)
def get_child_screentime(
    user: AuthContext = Depends(require_child),
) -> ScreentimeStatusResponse:
    return ScreentimeStatusResponse(**get_handover_status(user.family_id))


@router.get("/feed", response_model=list[ChildVideoCard])
def get_child_feed(user: AuthContext = Depends(require_child)) -> list[ChildVideoCard]:
    conn = get_connection()
    try:
        return get_child_feed_cards(conn, user.family_id)
    finally:
        conn.close()


@router.get("/search", response_model=ChildSearchResponse)
def search_child_videos(
    q: str = Query(default="", max_length=200),
    user: AuthContext = Depends(require_child),
) -> ChildSearchResponse:
    conn = get_connection()
    try:
        return search_child_pool_and_youtube(conn, user.family_id, q)
    finally:
        conn.close()


@router.get("/up-next", response_model=list[ChildVideoCard])
def get_up_next(
    video_id: str = Query(min_length=1, max_length=64),
    user: AuthContext = Depends(require_child),
) -> list[ChildVideoCard]:
    conn = get_connection()
    try:
        return get_child_up_next(conn, user.family_id, video_id)
    finally:
        conn.close()


@router.post("/play-token", response_model=PlayTokenResponse)
def issue_play_token(
    body: PlayTokenRequest,
    user: AuthContext = Depends(require_child),
) -> PlayTokenResponse:
    conn = get_connection()
    try:
        latest = get_latest_policy(conn, user.family_id)
        if latest is None:
            return PlayTokenResponse(
                allowed=False,
                status="BLOCK",
                message="Not available",
            )
        version, policy, _ = latest
        facts = get_video_facts(conn, body.video_id)
        if facts is None:
            facts = VideoFacts(id=body.video_id)

        res = check_video(facts, policy, version, conn=conn)
        log_decision(conn, user.family_id, body.video_id, res, stage="play")

        if res.outcome == "ALLOW":
            add_to_approved_pool(conn, user.family_id, body.video_id, version)
            conn.commit()
            token, exp = create_play_token(
                user_id=user.user_id,
                family_id=user.family_id,
                video_id=body.video_id,
                policy_version=version,
            )
            return PlayTokenResponse(
                allowed=True,
                status="ALLOW",
                message="Ready to play",
                play_token=token,
                expires_at=exp,
                video=card_from_facts(facts),
            )

        remove_from_approved_pool(conn, user.family_id, body.video_id)
        if res.outcome == "ASK_PARENT":
            enqueue_approval(conn, user.family_id, body.video_id, res)
            conn.commit()
            return PlayTokenResponse(
                allowed=False,
                status="ASK_PARENT",
                message="We asked your parent",
            )

        conn.commit()
        return PlayTokenResponse(
            allowed=False,
            status="BLOCK",
            message="Not available",
        )
    finally:
        conn.close()


@router.post("/play-verify", response_model=PlayVerifyResponse)
def verify_child_play_token(
    body: PlayVerifyRequest,
    user: AuthContext = Depends(require_child),
) -> PlayVerifyResponse:
    payload = verify_play_token(
        body.play_token,
        expected_video_id=body.video_id,
        expected_family_id=user.family_id,
    )
    conn = get_connection()
    try:
        latest = get_latest_policy(conn, user.family_id)
        if latest is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No active policy",
            )
        version, policy, _ = latest
        facts = get_video_facts(conn, body.video_id)
        if facts is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Video unavailable",
            )
        res = check_video(facts, policy, version, conn=conn)
        if res.outcome != "ALLOW":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not available",
            )
        return PlayVerifyResponse(
            valid=True,
            video_id=body.video_id,
            policy_version=int(payload.get("policy_version", version)),
            video=card_from_facts(facts),
        )
    finally:
        conn.close()


@router.post("/share", response_model=ChildShareResponse)
def share_video(
    body: ChildShareRequest,
    user: AuthContext = Depends(require_child),
) -> ChildShareResponse:
    conn = get_connection()
    try:
        in_pool = conn.execute(
            "SELECT 1 FROM approved_pool WHERE family_id = ? AND video_id = ?",
            (user.family_id, body.video_id),
        ).fetchone()
        if in_pool is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only approved videos can be shared",
            )
        conn.execute(
            "INSERT INTO shares (family_id, video_id, created_at) VALUES (?, ?, ?)",
            (user.family_id, body.video_id, utc_now_iso()),
        )
        conn.commit()
        return ChildShareResponse(
            shared=True,
            video_id=body.video_id,
            message="Shared with Mom!",
        )
    finally:
        conn.close()
