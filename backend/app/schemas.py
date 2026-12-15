from typing import Literal
from pydantic import BaseModel, Field


Outcome = Literal["ALLOW", "BLOCK", "ASK_PARENT"]
Stage = Literal["feed", "play", "search"]
Role = Literal["parent", "child"]
ApprovalStatus = Literal["pending", "approved", "blocked"]


class PolicySnapshot(BaseModel):
    blocked_videos: list[str] = Field(default_factory=list)
    approved_videos: list[str] = Field(default_factory=list)
    blocked_channels: list[str] = Field(default_factory=list)
    allowed_channels: list[str] = Field(default_factory=list)
    blocked_keywords: list[str] = Field(default_factory=list)
    blocked_categories: list[str] = Field(default_factory=list)
    preferred_topics: list[str] = Field(default_factory=list)
    child_age_limit: int = Field(default=8, ge=1, le=17)


class PolicyResponse(BaseModel):
    family_id: str
    version: int
    policy: PolicySnapshot
    created_at: str


class ParentLoginRequest(BaseModel):
    pin: str = Field(min_length=1, max_length=32)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: Role
    family_id: str
    user_id: str
    display_name: str


class VideoFacts(BaseModel):
    id: str
    title: str | None = None
    description: str | None = ""
    tags: list[str] = Field(default_factory=list)
    channel_id: str | None = None
    channel_title: str | None = None
    category_id: str | None = None
    madeForKids: bool | None = None
    ageRestricted: bool | None = None
    embeddable: bool | None = None
    thumbnail_url: str | None = None


class CheckerResult(BaseModel):
    outcome: Outcome
    reason: str
    rule_fired: str
    policy_version: int
    evidence: list[str] = Field(default_factory=list)


class ChannelCandidate(BaseModel):
    channel_id: str
    title: str
    description: str = ""


class ChannelResolutionItem(BaseModel):
    query: str
    target_list: Literal["blocked_channels", "allowed_channels"]
    status: Literal["resolved", "ambiguous", "unresolved"]
    candidates: list[ChannelCandidate] = Field(default_factory=list)
    selected_channel_id: str | None = None


class PolicyDiffItem(BaseModel):
    field: str
    added: list[str] = Field(default_factory=list)
    removed: list[str] = Field(default_factory=list)
    old_value: int | None = None
    new_value: int | None = None


class IntentParseRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class IntentParseResponse(BaseModel):
    proposed_policy: PolicySnapshot
    diff: list[PolicyDiffItem]
    channel_resolutions: list[ChannelResolutionItem] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    summary: str = ""


class IntentConfirmRequest(BaseModel):
    proposed_policy: PolicySnapshot
    channel_selections: dict[str, str] = Field(default_factory=dict)
    channel_targets: dict[str, Literal["blocked_channels", "allowed_channels"]] = Field(
        default_factory=dict
    )


class ApprovalItem(BaseModel):
    id: int
    family_id: str
    video_id: str
    status: ApprovalStatus
    reason: str
    rule_fired: str
    policy_version: int
    created_at: str
    decided_at: str | None = None
    video: VideoFacts | None = None


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approved", "blocked"]


class DecisionLogItem(BaseModel):
    id: int
    family_id: str
    video_id: str
    outcome: Outcome
    reason: str
    rule_fired: str
    policy_version: int
    stage: Stage
    evidence: list[str] = Field(default_factory=list)
    timestamp: str
    video: VideoFacts | None = None


class FeedRefreshResponse(BaseModel):
    policy_version: int
    evaluated_count: int
    allowed_count: int
    blocked_count: int
    asked_count: int


class SharedItem(BaseModel):
    id: int
    family_id: str
    video_id: str
    created_at: str
    video: VideoFacts | None = None


class ChildVideoCard(BaseModel):
    video_id: str
    title: str
    channel_id: str | None = None
    channel_title: str | None = None
    thumbnail_url: str | None = None
    tags: list[str] = Field(default_factory=list)


class ChildSearchResponse(BaseModel):
    query: str
    results: list[ChildVideoCard]
    message: str | None = None


class PlayTokenRequest(BaseModel):
    video_id: str = Field(min_length=1, max_length=64)


class PlayTokenResponse(BaseModel):
    allowed: bool
    status: Literal["ALLOW", "BLOCK", "ASK_PARENT"]
    message: str
    play_token: str | None = None
    expires_at: int | None = None
    video: ChildVideoCard | None = None


class PlayVerifyRequest(BaseModel):
    video_id: str = Field(min_length=1, max_length=64)
    play_token: str = Field(min_length=1)


class PlayVerifyResponse(BaseModel):
    valid: bool
    video_id: str
    policy_version: int
    video: ChildVideoCard | None = None


class ChildShareRequest(BaseModel):
    video_id: str = Field(min_length=1, max_length=64)


class ChildShareResponse(BaseModel):
    shared: bool
    video_id: str
    message: str


class HandoverRequest(BaseModel):
    minutes: float = Field(gt=0, le=240)


class HandoverResponse(TokenResponse):
    expires_at: int
    duration_minutes: float
    remaining_seconds: int


class ScreentimeStatusResponse(BaseModel):
    active: bool
    locked: bool
    expires_at: int | None = None
    remaining_seconds: int | None = None
