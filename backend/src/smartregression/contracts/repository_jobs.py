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
    direct_dependents: list[str] = Field(default_factory=list, max_length=120)
    indirect_dependents: list[str] = Field(default_factory=list, max_length=80)
    indirect_chains: dict[str, list[str]] = Field(default_factory=dict)
    direct_impact_count: int = 0
    indirect_impact_count: int = 0
    semantic_impact: Literal["functional", "observational", "cosmetic"] = "functional"
    semantic_reason: str | None = Field(default=None, max_length=240)


class ImpactCodeLine(WebValue):
    line: int = Field(ge=1)
    text: str = Field(max_length=240)
    highlighted: bool = False


class ImpactUsageSite(WebValue):
    line: int = Field(ge=1)
    symbol: str = Field(min_length=1, max_length=120)
    enclosing_scope: str | None = Field(default=None, max_length=120)
    snippet: str = Field(max_length=220)


class ImpactHopStep(WebValue):
    step: int = Field(ge=1)
    from_path: str = Field(min_length=1, max_length=1024)
    to_path: str = Field(min_length=1, max_length=1024)
    line: int | None = Field(default=None, ge=1)
    imported_symbols: list[str] = Field(default_factory=list, max_length=20)
    explanation: str = Field(min_length=1, max_length=320)
    is_hub: bool = False


class ImpactedFileDetail(WebValue):
    path: str = Field(min_length=1, max_length=1024)
    source_path: str = Field(min_length=1, max_length=1024)
    relation: Literal["direct", "indirect"]
    distance: int = Field(ge=1, le=20)
    is_test: bool = False
    impact_strength: Literal["high", "medium", "low"]
    role_label: str = Field(min_length=1, max_length=80)
    role_category: str = Field(min_length=1, max_length=40)
    purpose_summary: str = Field(min_length=1, max_length=260)
    top_symbols: list[str] = Field(default_factory=list, max_length=8)
    imported_symbols: list[str] = Field(default_factory=list, max_length=20)
    matched_changed_symbols: list[str] = Field(default_factory=list, max_length=20)
    source_changed_symbols: list[str] = Field(default_factory=list, max_length=20)
    reason_text: str = Field(min_length=1, max_length=420)
    suggested_check: str = Field(min_length=1, max_length=320)
    evidence_line: int | None = Field(default=None, ge=1)
    evidence_context: list[ImpactCodeLine] = Field(default_factory=list, max_length=12)
    usage_lines: list[ImpactUsageSite] = Field(default_factory=list, max_length=8)
    hop_steps: list[ImpactHopStep] = Field(default_factory=list, max_length=16)
    via_hub: str | None = Field(default=None, max_length=1024)


class ImpactHub(WebValue):
    path: str = Field(min_length=1, max_length=1024)
    role_label: str = Field(min_length=1, max_length=80)
    dependent_count: int = Field(ge=1)
    summary: str = Field(min_length=1, max_length=320)


class ImpactEdgeFact(WebValue):
    source_path: str = Field(min_length=1, max_length=1024)
    target_path: str = Field(min_length=1, max_length=1024)
    line: int | None = Field(default=None, ge=1)
    imported_symbols: list[str] = Field(default_factory=list, max_length=20)
    snippet: str = Field(default="", max_length=220)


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
    impacted_files: list[ImpactedFileDetail] = Field(default_factory=list, max_length=240)
    hub_paths: list[ImpactHub] = Field(default_factory=list, max_length=20)
    edge_facts: list[ImpactEdgeFact] = Field(default_factory=list, max_length=500)


class ImpactAiExplanation(WebValue):
    schema_version: Literal["1.0.0"] = "1.0.0"
    target_commit: GitHubCommit
    base_commit: GitHubCommit | None = None
    source_path: str = Field(min_length=1, max_length=1024)
    impacted_path: str = Field(min_length=1, max_length=1024)
    provider: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=120)
    created_at: str
    ai_request_id: str | None = None
    role_summary: str = Field(min_length=4, max_length=360)
    why_impacted: str = Field(min_length=4, max_length=600)
    risk_assessment: Literal["high", "medium", "low"]
    risk_reason: str = Field(min_length=4, max_length=420)
    what_to_test: list[str] = Field(default_factory=list, max_length=6)
    limitations: list[str] = Field(default_factory=list, max_length=6)
    evidence_paths: list[str] = Field(default_factory=list, max_length=12)


class ImpactAiExplanationList(WebValue):
    items: list[ImpactAiExplanation] = Field(default_factory=list, max_length=200)


class ImpactAiPreviewRequest(WebValue):
    commit: GitHubCommit
    base: GitHubCommit | None = None
    source_path: str = Field(min_length=1, max_length=1024)
    impacted_path: str = Field(min_length=1, max_length=1024)


class ImpactAiPreview(WebValue):
    provider: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=120)
    context_hash: str = Field(pattern="^[0-9a-f]{64}$")
    files: list[str] = Field(default_factory=list, max_length=20)
    bytes: int = Field(ge=0)
    limitations: list[str] = Field(default_factory=list, max_length=8)
    existing: ImpactAiExplanation | None = None


class ImpactAiGenerateRequest(WebValue):
    commit: GitHubCommit
    base: GitHubCommit | None = None
    source_path: str = Field(min_length=1, max_length=1024)
    impacted_path: str = Field(min_length=1, max_length=1024)
    context_hash: str = Field(pattern="^[0-9a-f]{64}$")
    allow_metadata_egress: bool = False
    allow_excerpt_egress: bool = True
    idempotency_key: str = Field(pattern="^[A-Za-z0-9_-]{8,100}$")


class ServiceImpactNode(WebValue):
    id: str = Field(min_length=1, max_length=120)
    label: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=40)
    technology: str = Field(default="", max_length=120)
    status: Literal["changed", "caller", "dependency"]
    changed_file_count: int = Field(default=0, ge=0)
    direct_impact_count: int = Field(default=0, ge=0)
    indirect_impact_count: int = Field(default=0, ge=0)
    watch_path: str | None = Field(default=None, max_length=240)
    owner_names: list[str] = Field(default_factory=list, max_length=20)


class ServiceImpactEdge(WebValue):
    id: str = Field(min_length=1, max_length=160)
    source: str = Field(min_length=1, max_length=120)
    target: str = Field(min_length=1, max_length=120)
    protocol: str = Field(default="", max_length=60)
    relation: Literal["calls_changed", "used_by_changed", "changed_to_changed"]
    confidence: Literal["high", "medium", "low"] = "medium"


class ChangedServiceSummary(WebValue):
    id: str = Field(min_length=1, max_length=120)
    label: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=40)
    technology: str = Field(default="", max_length=120)
    watch_path: str | None = Field(default=None, max_length=240)
    filter_prefix: str = Field(default="", max_length=240)
    changed_file_count: int = Field(ge=0)
    added_files: int = Field(default=0, ge=0)
    modified_files: int = Field(default=0, ge=0)
    deleted_files: int = Field(default=0, ge=0)
    added_lines: int = Field(default=0, ge=0)
    removed_lines: int = Field(default=0, ge=0)
    touched_layers: list[str] = Field(default_factory=list, max_length=10)
    changed_symbols: list[str] = Field(default_factory=list, max_length=16)
    changed_files: list[str] = Field(default_factory=list, max_length=40)
    internal_direct_count: int = Field(default=0, ge=0)
    internal_indirect_count: int = Field(default=0, ge=0)
    boundary_scope: Literal["boundary", "internal_logic", "contained"] = "boundary"
    cosmetic_only: bool = False
    observational_only: bool = False
    impacted_endpoints: list[str] = Field(default_factory=list, max_length=12)
    what_changed_summary: str = Field(default="", max_length=500)
    upstream_callers: list[str] = Field(default_factory=list, max_length=20)
    downstream_dependencies: list[str] = Field(default_factory=list, max_length=20)
    owner_names: list[str] = Field(default_factory=list, max_length=20)


class CrossServiceImpactItem(WebValue):
    id: str = Field(min_length=1, max_length=120)
    label: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=40)
    technology: str = Field(default="", max_length=120)
    watch_path: str | None = Field(default=None, max_length=240)
    role: Literal["caller", "dependency"]
    confidence: Literal["high", "medium", "low"] = "medium"
    reasons: list[str] = Field(default_factory=list, max_length=12)
    matched_endpoints: list[str] = Field(default_factory=list, max_length=10)
    evidence_chain: list[str] = Field(default_factory=list, max_length=8)
    evidence_paths: list[str] = Field(default_factory=list, max_length=12)
    related_changed_services: list[str] = Field(default_factory=list, max_length=16)
    owner_names: list[str] = Field(default_factory=list, max_length=20)


class UnaffectedServiceItem(WebValue):
    id: str = Field(min_length=1, max_length=120)
    label: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=40)
    technology: str = Field(default="", max_length=120)
    owner_names: list[str] = Field(default_factory=list, max_length=20)


class ServiceAiItem(WebValue):
    service_label: str = Field(min_length=1, max_length=160)
    what_changed: str = Field(min_length=4, max_length=500)
    impact_summary: str = Field(min_length=4, max_length=500)
    who_should_care: str = Field(default="", max_length=300)


class ServiceOverviewAiSummary(WebValue):
    schema_version: Literal["1.0.0"] = "1.0.0"
    target_commit: GitHubCommit
    base_commit: GitHubCommit | None = None
    provider: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=120)
    created_at: str
    ai_request_id: str | None = None
    headline: str = Field(min_length=4, max_length=320)
    overall_risk: Literal["high", "medium", "low"]
    risk_reason: str = Field(min_length=4, max_length=480)
    service_summaries: list[ServiceAiItem] = Field(default_factory=list, max_length=20)
    recommended_checks: list[str] = Field(default_factory=list, max_length=8)
    limitations: list[str] = Field(default_factory=list, max_length=6)


class ServiceDeepAiExplanation(WebValue):
    schema_version: Literal["1.0.0"] = "1.0.0"
    target_commit: GitHubCommit
    base_commit: GitHubCommit | None = None
    service_id: str = Field(min_length=1, max_length=120)
    service_label: str = Field(min_length=1, max_length=160)
    provider: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=120)
    created_at: str
    ai_request_id: str | None = None
    overall_risk: Literal["high", "medium", "low"]
    headline: str = Field(min_length=4, max_length=320)
    what_changed: str = Field(min_length=4, max_length=700)
    impact_detail: str = Field(min_length=4, max_length=800)
    who_should_care: str = Field(default="", max_length=320)
    recommended_checks: list[str] = Field(default_factory=list, max_length=6)
    limitations: list[str] = Field(default_factory=list, max_length=4)


class CommitServiceImpactOverview(WebValue):
    schema_version: Literal["1.0.0"] = "1.0.0"
    target_commit: GitHubCommit
    base_commit: GitHubCommit | None = None
    architecture_ready: bool = False
    context_hash: str = Field(pattern="^[0-9a-f]{64}$")
    changed_services: list[ChangedServiceSummary] = Field(default_factory=list, max_length=60)
    cross_service_impacts: list[CrossServiceImpactItem] = Field(default_factory=list, max_length=60)
    unaffected_services: list[UnaffectedServiceItem] = Field(default_factory=list, max_length=120)
    graph_nodes: list[ServiceImpactNode] = Field(default_factory=list, max_length=80)
    graph_edges: list[ServiceImpactEdge] = Field(default_factory=list, max_length=160)
    limitations: list[str] = Field(default_factory=list, max_length=10)
    ai_summary: ServiceOverviewAiSummary | None = None
    service_ai_explanations: dict[str, ServiceDeepAiExplanation] = Field(default_factory=dict)


class ServiceOverviewAiRequest(WebValue):
    commit: GitHubCommit
    base: GitHubCommit | None = None
    idempotency_key: str = Field(pattern="^[A-Za-z0-9_-]{8,100}$")


class ServiceDeepAiRequest(WebValue):
    commit: GitHubCommit
    base: GitHubCommit | None = None
    service_id: str = Field(min_length=1, max_length=120)
    idempotency_key: str = Field(pattern="^[A-Za-z0-9_-]{8,100}$")
    force: bool = False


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


class CachedCommitImpactView(WebValue):
    schema_version: Literal["1.0.0"] = "1.0.0"
    available: bool = False
    job: RepositoryJob | None = None
    impact: CommitImpact | None = None
