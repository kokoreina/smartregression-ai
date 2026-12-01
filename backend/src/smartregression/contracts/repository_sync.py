"""Public cache freshness is distinct from immutable source/AI artifacts."""

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime

from smartregression.contracts.repository import RepositoryOverview, WebValue
from smartregression.contracts.repository_jobs import RepositoryJob


class MetadataCheck(WebValue):
    id: UUID
    status: Literal["queued", "running", "completed", "failed"]
    error_code: str | None = None
    created_at: AwareDatetime
    finished_at: AwareDatetime | None = None


class RepositoryReadState(WebValue):
    prepared_commit: str | None = None
    read_job: RepositoryJob | None = None


class RepositorySyncStatus(RepositoryReadState):
    repository: RepositoryOverview | None = None
    cache_status: Literal["empty", "fresh", "stale"] = "empty"
    check: MetadataCheck | None = None
    last_checked_at: AwareDatetime | None = None
    last_success_at: AwareDatetime | None = None
    next_check_at: AwareDatetime | None = None
    retry_at: AwareDatetime | None = None
    automatic: bool = False
    paused: bool = False
    token_configured: bool = False
    worker_available: bool = False
    error_code: str | None = None
