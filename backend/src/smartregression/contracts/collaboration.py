"""Project collaboration, GitHub attribution, invites and commit notification contracts."""

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, EmailStr, Field, field_validator

from smartregression.contracts.repository import GitHubCommit, WebValue


class ProjectMember(WebValue):
    user_id: UUID
    display_name: str
    email: str | None = None
    role: Literal["owner", "member"]
    github_login: str | None = None
    github_user_id: int | None = None
    github_avatar_url: str | None = None
    github_source: Literal["owner_mapped", "profile_link", "unlinked"] = "unlinked"
    watch_paths: list[str] = Field(default_factory=list, max_length=20)
    joined_at: AwareDatetime


class ProjectMemberList(WebValue):
    schema_version: Literal["1.0.0"] = "1.0.0"
    project_id: UUID
    your_role: Literal["owner", "member"]
    items: list[ProjectMember]


class ProjectMemberGithubUpdate(WebValue):
    github_profile: str = Field(max_length=200)


class MemberWatchPathsUpdate(WebValue):
    paths: list[str] = Field(default_factory=list, max_length=20)


class ProjectInviteCreate(WebValue):
    invited_email: EmailStr | None = None

    @field_validator("invited_email", mode="before")
    @classmethod
    def normalize_email(cls, value):
        if isinstance(value, str):
            stripped = value.strip().lower()
            return stripped or None
        return value


class ProjectInvite(WebValue):
    id: UUID
    project_id: UUID
    invited_email: str | None = None
    status: Literal["pending", "accepted", "revoked", "expired"]
    expires_at: AwareDatetime
    created_at: AwareDatetime
    accepted_at: AwareDatetime | None = None


class ProjectInviteCreated(WebValue):
    schema_version: Literal["1.0.0"] = "1.0.0"
    invite: ProjectInvite
    invite_token: str
    invite_path: str


class PendingInviteView(WebValue):
    id: UUID
    project_id: UUID
    project_title: str
    repository_url: str
    owner_display_name: str
    expires_at: AwareDatetime
    created_at: AwareDatetime


class InviteAcceptInput(WebValue):
    token: str | None = Field(default=None, min_length=20, max_length=256)
    invite_id: UUID | None = None
    github_profile: str | None = Field(default=None, max_length=200)


class InviteAcceptResult(WebValue):
    schema_version: Literal["1.0.0"] = "1.0.0"
    project_id: UUID
    project_title: str
    role: Literal["owner", "member"]
    github_login: str | None = None


class CommitAuthorView(WebValue):
    display_name: str
    user_id: UUID | None = None
    role: Literal["owner", "member"] | None = None
    github_login: str | None = None
    avatar_url: str | None = None
    attribution: Literal["owner_mapped", "profile_link", "github_unlinked"]
    committer_login: str | None = None


class CommitBatchEntry(WebValue):
    sha: GitHubCommit
    message: str
    date: str = ""
    author: CommitAuthorView


class CommitAreaSummary(WebValue):
    area: str
    file_count: int
    added: int = 0
    modified: int = 0
    deleted: int = 0


class CommitSymbolHighlight(WebValue):
    path: str
    name: str
    kind: Literal["function", "class", "method"]
    change: Literal["added", "modified", "deleted"]
    line_start: int | None = None


class CommitDigestAiSummary(WebValue):
    schema_version: Literal["1.0.0"] = "1.0.0"
    provider: str
    model: str
    created_at: str
    ai_request_id: str | None = None
    headline: str
    what_changed: list[str]
    attention_areas: list[str] = Field(default_factory=list)
    suggested_checks: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    evidence_paths: list[str] = Field(default_factory=list)


class CommitNotificationSummary(WebValue):
    coverage_status: Literal["complete", "partial", "metadata_only"] = "metadata_only"
    changed_file_count: int = 0
    total_added_lines: int | None = None
    total_removed_lines: int | None = None
    areas: list[CommitAreaSummary] = Field(default_factory=list)
    changed_paths: list[str] = Field(default_factory=list)
    top_symbols: list[CommitSymbolHighlight] = Field(default_factory=list)
    direct_impact_paths: list[str] = Field(default_factory=list)
    indirect_impact_paths: list[str] = Field(default_factory=list)
    direct_impact_count: int = 0
    indirect_impact_count: int = 0
    unresolved_clue_count: int = 0
    source_roots: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class CommitNotificationItem(WebValue):
    id: UUID
    project_id: UUID
    project_title: str
    repository_url: str
    your_role: Literal["owner", "member"]
    branch: str
    base_commit: GitHubCommit | None = None
    target_commit: GitHubCommit
    commit_count: int
    authors: list[CommitAuthorView]
    commits: list[CommitBatchEntry]
    summary: CommitNotificationSummary
    ai_summary: CommitDigestAiSummary | None = None
    read_at: AwareDatetime | None = None
    touches_my_scope: bool = False
    matched_watch_paths: list[str] = Field(default_factory=list)
    matched_reason: Literal["direct_change", "impact_propagation"] | None = None
    created_at: AwareDatetime


class CommitNotificationPage(WebValue):
    schema_version: Literal["1.0.0"] = "1.0.0"
    items: list[CommitNotificationItem]
    next_cursor: str | None = None


class UnreadCountView(WebValue):
    schema_version: Literal["1.0.0"] = "1.0.0"
    unread_notifications: int
    pending_invites: int
    total_badge: int


class CommitDigestAiPreview(WebValue):
    schema_version: Literal["1.0.0"] = "1.0.0"
    notification_id: UUID
    provider: str
    model: str
    context_hash: str = Field(pattern="^[0-9a-f]{64}$")
    files: list[str] = Field(default_factory=list)
    bytes: int
    limitations: list[str] = Field(default_factory=list)


class CommitDigestAiGenerate(WebValue):
    context_hash: str = Field(pattern="^[0-9a-f]{64}$")
    allow_metadata_egress: bool = False
    allow_excerpt_egress: bool = False
    idempotency_key: str = Field(pattern="^[A-Za-z0-9_-]{8,100}$")
