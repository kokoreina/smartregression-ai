"""Owner-scoped selected-source jobs, commit impact and semantic architecture."""

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from smartregression.contracts.diagrams import DiagramDocument
from smartregression.contracts.explorer import GraphEvidence, ImpactSummary
from smartregression.contracts.repository import GitHubCommit, WebValue


class RepositoryJobInput(WebValue):
    operation: Literal["index", "changes"] = "index"
    commit: GitHubCommit | None = None
    base: GitHubCommit | None = None
    idempotency_key: str = Field(pattern="^[A-Za-z0-9_-]{8,100}$")

    @model_validator(mode="after")
    def distinct(self):
        if self.base is not None and (self.operation != "changes" or self.base == self.commit):
            raise ValueError("invalid_comparison")
        return self


class RepositoryJob(WebValue):
    id: UUID
    project_id: UUID
    operation: Literal["index", "changes"]
    commit: GitHubCommit
    base: GitHubCommit | None
    status: Literal[
        "queued",
        "reading",
        "parsing",
        "summarizing",
        "completed",
        "partial",
        "interrupted",
        "failed",
    ]
    phase: str
    processed: int = 0
    total: int = 0
    error_code: str | None = None
    result: dict | None = None
    created_at: AwareDatetime | None = None


class RepositoryJobPage(WebValue):
    items: list[RepositoryJob]
    next_cursor: str | None = None


class ChangedSymbol(WebValue):
    name: str
    kind: Literal["function", "class", "method"]
    change: Literal["added", "modified", "deleted"]
    line_start: int | None = None
    line_end: int | None = None


class UnresolvedClue(WebValue):
    changed_path: str
    referencing_path: str
    reference: str
    reason: str
    line: int | None = None


class CommitChange(WebValue):
    path: str
    change: Literal["added", "modified", "deleted"]
    added_lines: int | None = None
    removed_lines: int | None = None
    changed_symbols: list[ChangedSymbol] = Field(default_factory=list, max_length=40)
    diff_excerpt: list[str] = Field(default_factory=list, max_length=80)
    diff_truncated: bool = False
    direct_dependents: list[str] = Field(default_factory=list, max_length=40)
    indirect_dependents: list[str] = Field(default_factory=list, max_length=40)
    direct_impact_count: int = 0
    indirect_impact_count: int = 0


class CommitImpact(WebValue):
    schema_version: Literal["1.0.0"] = "1.0.0"
    repository_url: str
    target: GitHubCommit
    base: GitHubCommit | None
    first_parent: bool
    merge_commit: bool
    changes: list[CommitChange]
    impact: ImpactSummary
    evidence: list[GraphEvidence]
    diagram: DiagramDocument
    limitations: list[str]
    source_roots: list[str] = Field(default_factory=list, max_length=32)
    unresolved_clues: list[UnresolvedClue] = Field(default_factory=list, max_length=80)


class ArchitectureComponent(WebValue):
    id: str = Field(pattern="^[A-Za-z][A-Za-z0-9_-]{0,39}$")
    label: str = Field(min_length=1, max_length=90)
    role: str = Field(min_length=1, max_length=300)
    kind: Literal[
        "user",
        "frontend",
        "backend",
        "library",
        "tool",
        "catalog",
        "data",
        "external",
        "workflow",
        "documentation",
    ]
    evidence_ids: list[str] = Field(min_length=1, max_length=3)
    basis: Literal["source", "documented"] = "documented"


class ArchitectureConnection(WebValue):
    id: str = Field(pattern="^[A-Za-z][A-Za-z0-9_-]{0,39}$")
    source: str
    target: str
    label: str = Field(min_length=1, max_length=90)
    evidence_ids: list[str] = Field(min_length=1, max_length=3)
    basis: Literal["source", "documented"] = "documented"


class ArchitectureMeaning(WebValue):
    project_type: Literal["web", "library", "cli", "toolkit", "documentation", "mixed", "unknown"]
    introduction: str = Field(min_length=1, max_length=900)
    components: list[ArchitectureComponent] = Field(max_length=16)
    connections: list[ArchitectureConnection] = Field(max_length=24)
    walkthrough: list[str] = Field(default_factory=list, max_length=24)
    limitations: list[str] = Field(default_factory=list, max_length=12)

    @model_validator(mode="after")
    def coherent(self):
        ids = {v.id for v in self.components}
        edges = {v.id for v in self.connections}
        if len(ids) != len(self.components) or len(edges) != len(self.connections):
            raise ValueError("duplicate_architecture_identity")
        if (
            any(e.source not in ids or e.target not in ids for e in self.connections)
            or not set(self.walkthrough) <= edges
        ):
            raise ValueError("architecture_unknown_reference")
        return self


class ArchitectureArtifact(WebValue):
    schema_version: Literal["2.0.0"] = "2.0.0"
    artifact_kind: Literal["semantic_architecture"] = "semantic_architecture"
    repository_url: str
    commit: GitHubCommit
    context_hash: str
    created_at: str
    model: str | None = None
    usage: dict | None = None
    origin: Literal["static", "gemini", "nvidia"] = "static"
    meaning: ArchitectureMeaning
    evidence: list[GraphEvidence]
    diagram: DiagramDocument


class ArchitectureView(WebValue):
    notice: str | None = None
    artifact: ArchitectureArtifact | None = None
    current_commit: GitHubCommit | None = None
    default_branch: str = ""
    update_available: bool = False
    active_job: RepositoryJob | None = None


class ArchitectureExcerpt(WebValue):
    evidence: GraphEvidence
    content: str


class ArchitecturePreview(WebValue):
    commit: GitHubCommit
    provider: str = "AI"
    context_hash: str
    excerpts: list[ArchitectureExcerpt] = Field(max_length=5)
    bytes: int
    limitations: list[str]


class ArchitectureGenerate(WebValue):
    commit: GitHubCommit
    context_hash: str = Field(pattern="^[0-9a-f]{64}$")
    allow_metadata_egress: bool = False
    allow_excerpt_egress: bool = False
    idempotency_key: str = Field(pattern="^[A-Za-z0-9_-]{8,100}$")
