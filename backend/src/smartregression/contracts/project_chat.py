"""Snapshot-bound product conversations, independent of impact parser support."""

from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from smartregression.contracts.repository import GitHubCommit, WebValue
from smartregression.core.git.snapshots import validate_snapshot_paths


class ChatChange(WebValue):
    title: str = Field(min_length=1, max_length=120)
    kind: Literal["existing", "modify", "add", "uncertain"]
    explanation: str = Field(min_length=1, max_length=700)
    paths: list[str] = Field(default_factory=list, max_length=5)
    evidence_ids: list[str] = Field(default_factory=list, max_length=8)


class ChatAnswer(WebValue):
    schema_version: Literal["2.0.0"] = "2.0.0"
    summary: str = Field(min_length=1, max_length=1600)
    changes: list[ChatChange] = Field(default_factory=list, max_length=8)
    flow: list[str] = Field(default_factory=list, max_length=8)
    next_steps: list[str] = Field(default_factory=list, max_length=8)
    limitations: list[str] = Field(default_factory=list, max_length=8)

    @property
    def introduction(self):
        # The shared bounded provider emits an accounting receipt with this property.
        return self.summary


class ChatThreadInput(WebValue):
    commit: GitHubCommit
    idempotency_key: str = Field(pattern=r"^[A-Za-z0-9_-]{8,100}$")


class ChatSend(WebValue):
    question: str = Field(min_length=1, max_length=2000)
    consent_id: UUID
    idempotency_key: str = Field(pattern=r"^[A-Za-z0-9_-]{8,100}$")


class ChatConsentInput(WebValue):
    commit: GitHubCommit
    context_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    allow_metadata: bool
    allow_source: bool = False


class ChatConsentPreview(WebValue):
    commit: GitHubCommit
    context_hash: str
    files: list[str]
    provider: str = "AI"
    limits: str = "Mỗi câu hỏi dùng tối đa 5 file và 16 KiB trích đoạn đã được duyệt."
    consent_id: UUID | None = None
    allow_source: bool = False


class ChatThread(WebValue):
    id: UUID
    commit: GitHubCommit
    title: str
    created_at: str
    legacy: bool = False


class ChatEvidence(WebValue):
    id: str
    path: str
    commit: GitHubCommit
    line_start: int
    line_end: int


class ChatMessage(WebValue):
    id: UUID
    question: str
    status: Literal["queued", "running", "completed", "failed"]
    answer: ChatAnswer | None = None
    evidence: list[ChatEvidence] = Field(default_factory=list)
    error_code: str | None = None
    created_at: str
    technical: dict = Field(default_factory=dict)


class ChatContext(WebValue):
    commit: GitHubCommit | None = None
    latest_commit: GitHubCommit | None = None
    ready: bool = False
    partial: bool = True
    files_read: int = 0
    job_id: UUID | None = None
    archived: bool = False


class DirectoryEntry(WebValue):
    path: str
    name: str
    kind: str
    files_inside: int | None = None


class DirectoryPage(WebValue):
    commit: GitHubCommit
    path: str
    entries: list[DirectoryEntry]
    total: int
    hidden_count: int
    next_cursor: str | None = None
    complete: bool = True

    @field_validator("path")
    @classmethod
    def valid_path(cls, value):
        if value:
            validate_snapshot_paths([value])
        return value
