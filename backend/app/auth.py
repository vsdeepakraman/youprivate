import base64
from collections import defaultdict, deque
from dataclasses import dataclass
import hashlib
import hmac
import json
import time
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import get_settings
from .db import get_connection

bearer_scheme = HTTPBearer(auto_error=False)

# In-memory sliding window for parent PIN attempts: max 5 failures per 60s
_FAILED_PIN_ATTEMPTS: dict[str, deque[float]] = defaultdict(deque)
PIN_MAX_ATTEMPTS = 5
PIN_WINDOW_SECONDS = 60.0


@dataclass(frozen=True)
class AuthContext:
    user_id: str
    family_id: str
    role: str
    display_name: str


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def sign_payload(payload: dict) -> str:
    secret = get_settings().secret_key.encode("utf-8")
    body = _b64url_encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    sig = hmac.new(secret, body.encode("ascii"), hashlib.sha256).digest()
    return f"{body}.{_b64url_encode(sig)}"


def verify_signed_payload(token: str) -> dict:
    try:
        body, sig_b64 = token.split(".", 1)
    except ValueError as exc:
        raise ValueError("Invalid token format") from exc

    secret = get_settings().secret_key.encode("utf-8")
    expected_sig = hmac.new(secret, body.encode("ascii"), hashlib.sha256).digest()
    try:
        actual_sig = _b64url_decode(sig_b64)
    except Exception as exc:
        raise ValueError("Invalid token signature encoding") from exc

    if not hmac.compare_digest(actual_sig, expected_sig):
        raise ValueError("Invalid token signature")

    try:
        payload = json.loads(_b64url_decode(body).decode("utf-8"))
    except Exception as exc:
        raise ValueError("Invalid token payload") from exc

    exp = payload.get("exp")
    if not isinstance(exp, (int, float)) or time.time() > exp:
        raise ValueError("Token expired")

    return payload


def create_session_token(
    user_id: str,
    family_id: str,
    role: str,
    display_name: str,
    ttl_seconds: int = 86400,
) -> str:
    now = int(time.time())
    return sign_payload(
        {
            "typ": "session",
            "sub": user_id,
            "family_id": family_id,
            "role": role,
            "display_name": display_name,
            "iat": now,
            "exp": now + ttl_seconds,
        }
    )


def create_play_token(
    user_id: str,
    family_id: str,
    video_id: str,
    policy_version: int,
    ttl_seconds: int | None = None,
) -> tuple[str, int]:
    ttl = ttl_seconds if ttl_seconds is not None else get_settings().play_token_ttl_seconds
    now = int(time.time())
    exp = now + ttl
    token = sign_payload(
        {
            "typ": "play",
            "sub": user_id,
            "family_id": family_id,
            "video_id": video_id,
            "policy_version": policy_version,
            "iat": now,
            "exp": exp,
        }
    )
    return token, exp


def verify_play_token(
    token: str,
    expected_video_id: str,
    expected_family_id: str,
) -> dict:
    try:
        payload = verify_signed_payload(token)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    if payload.get("typ") != "play":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid play token type",
        )

    if payload.get("family_id") != expected_family_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Play token does not belong to this family",
        )

    if payload.get("video_id") != expected_video_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Play token is bound to a different video",
        )

    return payload


def check_pin_rate_limit(client_key: str) -> None:
    now = time.monotonic()
    q = _FAILED_PIN_ATTEMPTS[client_key]
    while q and now - q[0] > PIN_WINDOW_SECONDS:
        q.popleft()
    if len(q) >= PIN_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed PIN attempts. Please wait a minute and try again.",
        )


def record_pin_failure(client_key: str) -> None:
    _FAILED_PIN_ATTEMPTS[client_key].append(time.monotonic())


def clear_pin_failures(client_key: str) -> None:
    _FAILED_PIN_ATTEMPTS.pop(client_key, None)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthContext:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    try:
        payload = verify_signed_payload(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    if payload.get("typ") != "session":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid session token type",
        )

    role = payload.get("role")
    if role not in {"parent", "child"}:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid role in token",
        )

    return AuthContext(
        user_id=str(payload["sub"]),
        family_id=str(payload["family_id"]),
        role=role,
        display_name=str(payload.get("display_name", "")),
    )


def require_parent(user: AuthContext = Depends(get_current_user)) -> AuthContext:
    if user.role != "parent":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Parent role required",
        )
    return user


def get_handover_status(family_id: str) -> dict:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT expires_at, duration_minutes, started_at FROM handovers WHERE family_id = ?",
            (family_id,),
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        return {"active": False, "locked": False, "expires_at": None, "remaining_seconds": None}

    expires_at = int(row["expires_at"])
    remaining = int(expires_at - time.time())
    if remaining <= 0:
        return {"active": True, "locked": True, "expires_at": expires_at, "remaining_seconds": 0}
    return {
        "active": True,
        "locked": False,
        "expires_at": expires_at,
        "remaining_seconds": remaining,
    }


def require_child(user: AuthContext = Depends(get_current_user)) -> AuthContext:
    if user.role != "child":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Child role required",
        )
    st = get_handover_status(user.family_id)
    if st["locked"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="SCREEN_TIME_EXPIRED",
        )
    return user
