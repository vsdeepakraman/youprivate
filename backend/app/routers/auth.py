from fastapi import APIRouter, HTTPException, Request, status

from ..auth import (
    check_pin_rate_limit,
    clear_pin_failures,
    create_session_token,
    get_handover_status,
    record_pin_failure,
)
from ..db import DEFAULT_FAMILY_ID, get_connection, verify_pin
from ..schemas import ParentLoginRequest, TokenResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/parent-login", response_model=TokenResponse)
def parent_login(body: ParentLoginRequest, request: Request) -> TokenResponse:
    client_host = request.client.host if request.client else "unknown"
    check_pin_rate_limit(client_host)

    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT id, family_id, role, display_name, pin_hash
            FROM users
            WHERE family_id = ? AND role = 'parent'
            LIMIT 1
            """,
            (DEFAULT_FAMILY_ID,),
        ).fetchone()
    finally:
        conn.close()

    if row is None or not row["pin_hash"] or not verify_pin(body.pin, row["pin_hash"]):
        record_pin_failure(client_host)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid parent PIN",
        )

    clear_pin_failures(client_host)
    token = create_session_token(
        user_id=row["id"],
        family_id=row["family_id"],
        role="parent",
        display_name=row["display_name"],
    )
    return TokenResponse(
        access_token=token,
        role="parent",
        family_id=row["family_id"],
        user_id=row["id"],
        display_name=row["display_name"],
    )


@router.post("/child-session", response_model=TokenResponse)
def child_session() -> TokenResponse:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT id, family_id, role, display_name
            FROM users
            WHERE family_id = ? AND role = 'child'
            LIMIT 1
            """,
            (DEFAULT_FAMILY_ID,),
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Child profile not found",
        )

    st = get_handover_status(row["family_id"])
    if st["locked"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="SCREEN_TIME_EXPIRED",
        )

    token = create_session_token(
        user_id=row["id"],
        family_id=row["family_id"],
        role="child",
        display_name=row["display_name"],
    )
    return TokenResponse(
        access_token=token,
        role="child",
        family_id=row["family_id"],
        user_id=row["id"],
        display_name=row["display_name"],
    )
