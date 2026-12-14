"""System architecture is independent of research graphs and legacy document cards."""

from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from smartregression.contracts.explorer import GraphEvidence
from smartregression.contracts.repository import GitHubCommit, WebValue

Category = Literal[
    "frontend",
    "backend",
    "database",
    "security",
    "external",
    "infrastructure",
    "worker",
    "messaging",
    "library",
    "tooling",
    "mobile",
    "cli",
    "pipeline",
    "documentation",
    "other",
]


class ServiceInteraction(WebValue):
    operation: str = Field(min_length=1, max_length=24)
    target: str = Field(default="", max_length=160)
    summary: str = Field(min_length=1, max_length=280)
    fields_read: list[str] = Field(default_factory=list, max_length=12)
    fields_sent: list[str] = Field(default_factory=list, max_length=12)
    caller_fn: str = Field(default="", max_length=80)
    source_path: str = Field(default="", max_length=1024)
    line: int | None = Field(default=None, ge=1)


class SystemComponent(WebValue):
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")
    label: str = Field(min_length=1, max_length=100)
    role: str = Field(min_length=1, max_length=600)
    technology: str = Field(max_length=100)
    category: Category
    group_id: str
    environment: str = "application"
    basis: Literal["source", "configuration", "documentation"]
    evidence_ids: list[str] = Field(min_length=1, max_length=12)
    assessment: Literal["observed", "documented", "inferred"] = "observed"
    unit_kind: Literal["application", "package", "logical", "resource", "external"] = "logical"
    subsystem_id: str = ""
    exposed_endpoints: list[str] = Field(default_factory=list, max_length=20)


class SystemRelationship(WebValue):
    id: str
    source: str
    target: str
    label: str = Field(min_length=1, max_length=100)
    kind: Literal[
        "request",
        "storage",
        "integration",
        "authorization",
        "deployment",
        "configuration",
        "message",
    ]
    condition: str = Field(default="", max_length=300)
    protocol: str = Field(default="", max_length=40)
    evidence_ids: list[str] = Field(min_length=1, max_length=12)
    assessment: Literal["observed", "documented", "inferred"] = "observed"
    interactions: list[ServiceInteraction] = Field(default_factory=list, max_length=16)


class SystemGroup(WebValue):
    id: str
    label: str
    category: Category
    component_ids: list[str]


class SystemView(WebValue):
    id: str
    label: str
    description: str
    component_ids: list[str]
    relationship_ids: list[str]


class SystemFlow(WebValue):
    id: str
    label: str
    description: str
    relationship_ids: list[str] = Field(max_length=20)


class SystemCoverage(WebValue):
    indexed_files: int = Field(ge=0)
    inventory_entries: int = Field(ge=0)
    eligible_files: int = Field(ge=0)
    skipped: dict[str, int] = Field(default_factory=dict)
    partial: bool = False
    ast_files: int = 0
    limitations: list[str] = Field(default_factory=list)
    unsupported_files: list[str] = Field(default_factory=list)
    unresolved: list[str] = Field(default_factory=list)
    inventory_complete: bool = True
    read_files: int | None = Field(default=None, ge=0)


class SystemSubsystem(WebValue):
    id: str
    path: str
    label: str
    ecosystem: str
    project_types: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    component_ids: list[str] = Field(default_factory=list)


class ArchitectureScope(WebValue):
    scope: str = Field(default="", max_length=2048)

    @field_validator("scope")
    @classmethod
    def safe_scope(cls, value):
        from smartregression.core.git.snapshots import validate_snapshot_paths

        if value:
            validate_snapshot_paths([value])
        return value


class SystemDocument(WebValue):
    schema_version: Literal["1.0.0", "2.0.0"] = "1.0.0"
    artifact_kind: Literal["system_architecture"] = "system_architecture"
    repository_url: str
    commit: GitHubCommit
    profile: str = "system-architecture/1"
    title: str
    introduction: str
    components: list[SystemComponent] = Field(max_length=500)
    relationships: list[SystemRelationship] = Field(max_length=1000)
    groups: list[SystemGroup]
    views: list[SystemView]
    flows: list[SystemFlow]
    evidence: list[GraphEvidence]
    coverage: SystemCoverage
    origin: Literal["static", "gemini", "nvidia"] = "static"
    model: str | None = None
    context_hash: str = ""
    created_at: str = ""
    limitations: list[str] = Field(default_factory=list)
    subsystems: list[SystemSubsystem] = Field(default_factory=list)
    scope: str = ""
    revision: str = ""
    source_paths: list[str] = Field(default_factory=list)
    analyzer_version: str = ""
    ai_complete: bool = True
    readiness: Literal["inventory", "analysis"] = "analysis"

    @model_validator(mode="after")
    def coherent(self):
        if self.coverage.read_files is None and self.source_paths:
            self.coverage.read_files = len(self.source_paths)
        nodes = {n.id for n in self.components}
        edges = {e.id for e in self.relationships}
        proofs = {e.id for e in self.evidence}
        groups = {g.id for g in self.groups}
        if len({v.id for v in self.views}) != len(self.views) or len(
            {f.id for f in self.flows}
        ) != len(self.flows):
            raise ValueError("architecture_duplicate_identity")
        if len(nodes) != len(self.components) or len(edges) != len(self.relationships):
            raise ValueError("architecture_duplicate_identity")
        if len(proofs) != len(self.evidence) or len(groups) != len(self.groups):
            raise ValueError("architecture_duplicate_identity")
        if any(e.commit != self.commit for e in self.evidence):
            raise ValueError("architecture_wrong_snapshot")
        for item in [*self.components, *self.relationships]:
            if not set(item.evidence_ids) <= proofs:
                raise ValueError("architecture_invalid_evidence")
        if any(c.group_id not in groups for c in self.components):
            raise ValueError("architecture_invalid_group")
        subsystems = {s.id for s in self.subsystems}
        if len(subsystems) != len(self.subsystems) or any(
            c.subsystem_id and c.subsystem_id not in subsystems for c in self.components
        ):
            raise ValueError("architecture_invalid_subsystem")
        if any(
            not set(s.component_ids) <= nodes or not set(s.evidence_ids) <= proofs
            for s in self.subsystems
        ):
            raise ValueError("architecture_invalid_subsystem")
        for e in self.relationships:
            if e.source not in nodes or e.target not in nodes or e.source == e.target:
                raise ValueError("architecture_invalid_relationship")
        for g in self.groups:
            if not g.component_ids or not set(g.component_ids) <= nodes:
                raise ValueError("architecture_invalid_group")
            if set(g.component_ids) != {
                c.id for c in self.components if c.group_id == g.id and c.category == g.category
            }:
                raise ValueError("architecture_invalid_group")
        for v in self.views:
            if not set(v.component_ids) <= nodes or not set(v.relationship_ids) <= edges:
                raise ValueError("architecture_invalid_view")
            selected = set(v.component_ids)
            if any(
                e.id in v.relationship_ids and {e.source, e.target} - selected
                for e in self.relationships
            ):
                raise ValueError("architecture_invalid_view")
        if any(not set(f.relationship_ids) <= edges for f in self.flows):
            raise ValueError("architecture_invalid_flow")
        return self


class SystemJobInput(ArchitectureScope):
    commit: GitHubCommit | None = None
    idempotency_key: str = Field(pattern=r"^[A-Za-z0-9_-]{8,100}$")
    operation: Literal["overview", "subsystem"] = "overview"

    @model_validator(mode="after")
    def scoped_operation(self):
        if (self.operation == "subsystem") != bool(self.scope):
            raise ValueError("architecture_scope_required")
        return self


class SystemJob(WebValue):
    id: UUID
    project_id: UUID
    commit: GitHubCommit
    status: Literal["queued", "running", "completed", "partial", "interrupted", "failed"]
    phase: str
    processed: int
    total: int
    error_code: str | None = None
    created_at: str
    profile: str = "system-architecture/1"
    progress: dict = Field(default_factory=dict)


class SystemArchitectureView(WebValue):
    document: SystemDocument | None = None
    current_commit: GitHubCommit | None = None
    default_branch: str = ""
    update_available: bool = False
    job: SystemJob | None = None
    analyzer_version: str = ""


class SystemExcerpt(WebValue):
    evidence: GraphEvidence
    content: str


class SystemContext(ArchitectureScope):
    commit: GitHubCommit
    provider: str = "AI"
    context_hash: str
    packets: list[list[SystemExcerpt]] = Field(max_length=8)
    generation_limit: int = Field(default=10, le=10)
    bytes: int
    limitations: list[str]
    preview_id: str = ""
    expires_at: str = ""
    files: list[dict] = Field(default_factory=list)


class SystemGenerate(ArchitectureScope):
    commit: GitHubCommit
    context_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    allow_metadata_egress: bool = False
    allow_excerpt_egress: bool = False
    idempotency_key: str = Field(pattern=r"^[A-Za-z0-9_-]{8,100}$")
    preview_id: str = ""


class SystemPreviewRequest(ArchitectureScope):
    commit: GitHubCommit


class SystemInventory(WebValue):
    commit: GitHubCommit
    scope: str
    entries: list[dict]
    next_cursor: str | None = None
    complete: bool


class SystemEvidenceRequest(WebValue):
    file_id: str
    line_start: int = Field(default=1, ge=1)


class SystemProposal(WebValue):
    introduction: str = Field(min_length=1, max_length=900)
    components: list[SystemComponent] = Field(default_factory=list, max_length=30)
    relationships: list[SystemRelationship] = Field(default_factory=list, max_length=50)
    flows: list[SystemFlow] = Field(default_factory=list, max_length=8)
    limitations: list[str] = Field(default_factory=list, max_length=12)
    evidence_requests: list[SystemEvidenceRequest] = Field(default_factory=list, max_length=5)


class SystemRender(WebValue):
    html: str
    nonce: str
    truncated: bool
    components: int
