from datetime import datetime, timezone
import json
import sqlite3
from typing import Any
import httpx

from .config import ROOT_DIR, get_settings
from .db import utc_now_iso
from .schemas import ChannelCandidate, VideoFacts

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"


def _youtube_get(client: httpx.Client, endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    keys = [k for k in [settings.youtube_api_key, settings.youtube_backup_api_key] if k]
    if not keys:
        raise RuntimeError("YOUTUBE_API_KEY is required when MOCK_MODE=false")

    # Deduplicate while preserving primary -> backup order
    ordered_keys = list(dict.fromkeys(keys))
    last_exc: Exception | None = None
    for api_key in ordered_keys:
        try:
            resp = client.get(
                f"{YOUTUBE_API_BASE}/{endpoint}",
                params={**params, "key": api_key},
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_exc = exc
            continue
    assert last_exc is not None
    raise last_exc


def _load_fixture_videos() -> list[VideoFacts]:
    path = ROOT_DIR / "backend" / "fixtures" / "videos.json"
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [VideoFacts.model_validate(item) for item in raw]


def _load_fixture_channels() -> list[ChannelCandidate]:
    path = ROOT_DIR / "backend" / "fixtures" / "channels.json"
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [ChannelCandidate.model_validate(item) for item in raw]


def _is_cache_fresh(fetched_at_iso: str, ttl_seconds: int) -> bool:
    try:
        fetched = datetime.fromisoformat(fetched_at_iso)
        if fetched.tzinfo is None:
            fetched = fetched.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - fetched).total_seconds()
        return age < ttl_seconds
    except Exception:
        return False


def cache_video_facts(conn: sqlite3.Connection, facts: VideoFacts, ttl: int | None = None) -> None:
    resolved_ttl = ttl if ttl is not None else get_settings().youtube_cache_ttl_seconds
    conn.execute(
        """
        INSERT OR REPLACE INTO videos_cache (video_id, facts_json, fetched_at, ttl)
        VALUES (?, ?, ?, ?)
        """,
        (facts.id, json.dumps(facts.model_dump()), utc_now_iso(), resolved_ttl),
    )


def get_cached_video_facts(
    conn: sqlite3.Connection,
    video_id: str,
    allow_stale: bool = False,
) -> VideoFacts | None:
    row = conn.execute(
        "SELECT facts_json, fetched_at, ttl FROM videos_cache WHERE video_id = ?",
        (video_id,),
    ).fetchone()
    if row is None:
        return None
    if not allow_stale and not _is_cache_fresh(row["fetched_at"], int(row["ttl"])):
        return None
    return VideoFacts.model_validate(json.loads(row["facts_json"]))


def _parse_youtube_video_item(item: dict[str, Any]) -> VideoFacts:
    snippet = item.get("snippet") or {}
    status_obj = item.get("status") or {}
    content_details = item.get("contentDetails") or {}
    rating = content_details.get("contentRating") or {}
    thumbs = snippet.get("thumbnails") or {}
    thumb_url = (
        (thumbs.get("high") or {}).get("url")
        or (thumbs.get("medium") or {}).get("url")
        or (thumbs.get("default") or {}).get("url")
    )
    return VideoFacts(
        id=str(item.get("id", "")),
        title=snippet.get("title"),
        description=snippet.get("description") or "",
        tags=list(snippet.get("tags") or []),
        channel_id=snippet.get("channelId"),
        channel_title=snippet.get("channelTitle"),
        category_id=str(snippet["categoryId"]) if snippet.get("categoryId") is not None else None,
        madeForKids=status_obj.get("madeForKids"),
        ageRestricted=(rating.get("ytRating") == "ytAgeRestricted") if content_details else None,
        embeddable=status_obj.get("embeddable"),
        thumbnail_url=thumb_url,
    )


def get_videos_facts_batch(
    conn: sqlite3.Connection,
    video_ids: list[str],
) -> dict[str, VideoFacts]:
    unique_ids = [vid for vid in dict.fromkeys(video_ids) if vid]
    if not unique_ids:
        return {}

    results: dict[str, VideoFacts] = {}
    missing_ids: list[str] = []

    for vid in unique_ids:
        cached = get_cached_video_facts(conn, vid)
        if cached is not None:
            results[vid] = cached
        else:
            missing_ids.append(vid)

    if not missing_ids:
        return results

    settings = get_settings()
    if settings.mock_mode:
        fixture_map = {v.id: v for v in _load_fixture_videos()}
        for vid in missing_ids:
            if vid in fixture_map:
                facts = fixture_map[vid]
                cache_video_facts(conn, facts)
                results[vid] = facts
        conn.commit()
        return results

    if not settings.youtube_api_key and not settings.youtube_backup_api_key:
        raise RuntimeError("YOUTUBE_API_KEY is required when MOCK_MODE=false")

    # Batch up to 50 IDs per videos.list call (~1 quota unit)
    with httpx.Client(timeout=20.0) as client:
        for i in range(0, len(missing_ids), 50):
            batch = missing_ids[i : i + 50]
            data = _youtube_get(
                client,
                "videos",
                {
                    "part": "snippet,status,contentDetails",
                    "id": ",".join(batch),
                },
            )
            for item in data.get("items", []):
                facts = _parse_youtube_video_item(item)
                if facts.id:
                    cache_video_facts(conn, facts)
                    results[facts.id] = facts
    conn.commit()
    return results


def get_video_facts(conn: sqlite3.Connection, video_id: str) -> VideoFacts | None:
    return get_videos_facts_batch(conn, [video_id]).get(video_id)


def search_youtube_candidates(
    conn: sqlite3.Connection,
    query: str,
    max_results: int = 8,
) -> list[VideoFacts]:
    settings = get_settings()
    q = query.strip().lower()

    if settings.mock_mode:
        fixtures = _load_fixture_videos()
        matched: list[VideoFacts] = []
        for v in fixtures:
            if not q:
                matched.append(v)
            else:
                haystack = " ".join(
                    [
                        v.title or "",
                        v.description or "",
                        v.channel_title or "",
                        " ".join(v.tags or []),
                    ]
                ).lower()
                if q in haystack:
                    matched.append(v)
        for v in matched[:max_results]:
            cache_video_facts(conn, v)
        conn.commit()
        return matched[:max_results]

    if not settings.youtube_api_key and not settings.youtube_backup_api_key:
        raise RuntimeError("YOUTUBE_API_KEY is required when MOCK_MODE=false")

    capped = max(1, min(max_results, 10))
    with httpx.Client(timeout=20.0) as client:
        data = _youtube_get(
            client,
            "search",
            {
                "part": "snippet",
                "type": "video",
                "safeSearch": "strict",
                "q": query,
                "maxResults": capped,
            },
        )
        ids = [
            item["id"]["videoId"]
            for item in data.get("items", [])
            if item.get("id", {}).get("videoId")
        ]
    facts_map = get_videos_facts_batch(conn, ids)
    return [facts_map[vid] for vid in ids if vid in facts_map]


def fetch_channel_videos(
    conn: sqlite3.Connection,
    channel_id: str,
    max_results: int = 6,
) -> list[VideoFacts]:
    settings = get_settings()
    if settings.mock_mode:
        fixtures = _load_fixture_videos()
        matched = [v for v in fixtures if v.channel_id == channel_id][:max_results]
        for v in matched:
            cache_video_facts(conn, v)
        conn.commit()
        return matched

    if not settings.youtube_api_key and not settings.youtube_backup_api_key:
        raise RuntimeError("YOUTUBE_API_KEY is required when MOCK_MODE=false")

    capped = max(1, min(max_results, 10))
    with httpx.Client(timeout=20.0) as client:
        data = _youtube_get(
            client,
            "search",
            {
                "part": "snippet",
                "type": "video",
                "channelId": channel_id,
                "order": "date",
                "safeSearch": "strict",
                "maxResults": capped,
            },
        )
        ids = [
            item["id"]["videoId"]
            for item in data.get("items", [])
            if item.get("id", {}).get("videoId")
        ]
    facts_map = get_videos_facts_batch(conn, ids)
    return [facts_map[vid] for vid in ids if vid in facts_map]


def get_all_mock_candidates(conn: sqlite3.Connection) -> list[VideoFacts]:
    fixtures = _load_fixture_videos()
    for v in fixtures:
        cache_video_facts(conn, v)
    conn.commit()
    return fixtures


def resolve_channel_candidates(query: str) -> list[ChannelCandidate]:
    settings = get_settings()
    q = query.strip().lower()
    if not q:
        return []

    if settings.mock_mode:
        channels = _load_fixture_channels()
        exact_id = [c for c in channels if c.channel_id.lower() == q]
        if len(exact_id) == 1:
            return exact_id
        return [
            c
            for c in channels
            if q in c.title.lower() or q in c.channel_id.lower() or q in c.description.lower()
        ]

    if not settings.youtube_api_key and not settings.youtube_backup_api_key:
        raise RuntimeError("YOUTUBE_API_KEY is required when MOCK_MODE=false")

    try:
        with httpx.Client(timeout=20.0) as client:
            data = _youtube_get(
                client,
                "search",
                {
                    "part": "snippet",
                    "type": "channel",
                    "q": query,
                    "maxResults": 5,
                },
            )
    except Exception:
        return []
    candidates: list[ChannelCandidate] = []
    for item in data.get("items", []):
        snippet = item.get("snippet") or {}
        cid = (item.get("id") or {}).get("channelId") or snippet.get("channelId")
        if cid:
            candidates.append(
                ChannelCandidate(
                    channel_id=cid,
                    title=snippet.get("title") or cid,
                    description=snippet.get("description") or "",
                )
            )
    return candidates
