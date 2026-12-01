"""Additive, snapshot-bound diagram contracts; canonical explorer facts stay unchanged."""

import math
from typing import Literal

from pydantic import Field, field_validator, model_validator

from smartregression.contracts.explorer import GraphCoverage, GraphEvidence
from smartregression.contracts.repository import GitHubCommit, WebValue
from smartregression.core.git.snapshots import validate_snapshot_paths

DiagramMode = Literal["structure", "architecture", "dependencies"]


class DiagramQuery(WebValue):
    mode: DiagramMode = "structure"
    scope: str = Field(default="", max_length=2048)
    focus: str = Field(default="", max_length=2048)
    expanded: list[str] = Field(default_factory=list, max_length=150)
    search: str = Field(default="", max_length=120)
    direction: Literal["both", "dependencies", "dependents"] = "both"
    depth: int = Field(default=2, ge=0, le=10)
    relation: Literal["imports", "calls"] = "imports"
    orientation: Literal["down", "right"] = "down"

    @field_validator("scope", "focus")
    @classmethod
    def safe_path(cls, value):
        if value:
            validate_snapshot_paths([value])
        return value

    @field_validator("expanded")
    @classmethod
    def safe_expanded(cls, values):
        for value in values:
            validate_snapshot_paths([value])
        return sorted(set(values))


class DiagramNode(WebValue):
    id: str
    path: str
    label: str
    kind: Literal[
        "repository",
        "directory",
        "file",
        "symlink",
        "submodule",
        "module",
        "function",
        "class",
        "method",
        "component",
    ]
    parent: str | None = None
    member_count: int = Field(default=0, ge=0)
    members: list[str] = Field(default_factory=list)
    evidence: list[GraphEvidence] = Field(default_factory=list)
    x: float = 0
    y: float = 0
    width: float = Field(default=200, gt=0)
    height: float = Field(default=72, gt=0)
    role: str | None = None
    component_type: str | None = None


class DiagramEdge(WebValue):
    id: str
    source: str
    target: str
    kind: Literal["contains", "imports", "calls", "interaction"]
    label: str | None = None
    weight: int = Field(default=1, ge=1)
    evidence: list[GraphEvidence] = Field(default_factory=list)
    points: list[tuple[float, float]] = Field(default_factory=list)
    label_at: tuple[float, float] | None = None


class DiagramStep(WebValue):
    title: str
    description: str
    node_ids: list[str]
    edge_ids: list[str]


class DiagramDocument(WebValue):
    schema_version: Literal["1.0.0"] = "1.0.0"
    repository_url: str
    commit: GitHubCommit
    config_digest: str
    mode: DiagramMode
    view_query: DiagramQuery | None = None
    scope: str = ""
    title: str
    nodes: list[DiagramNode] = Field(max_length=150)
    edges: list[DiagramEdge] = Field(max_length=1000)
    steps: list[DiagramStep] = Field(default_factory=list)
    coverage: GraphCoverage | None = None
    flow_kind: Literal["containment", "module_dependencies", "static_calls", "architecture"]
    total_nodes: int
    total_edges: int
    truncated: bool = False
    layout_engine: Literal["pending", "archify", "simple"] = "pending"
    layout_version: str = "archify-fe63737a/2"
    limitations: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def coherent(self):
        ids = {n.id for n in self.nodes}
        edge_ids = {e.id for e in self.edges}
        if len(ids) != len(self.nodes) or len(edge_ids) != len(self.edges):
            raise ValueError("duplicate_diagram_identity")
        for node in self.nodes:
            if not all(
                math.isfinite(v) and abs(v) < 1000000
                for v in (node.x, node.y, node.width, node.height)
            ):
                raise ValueError("invalid_diagram_geometry")
            if node.parent is not None and node.parent not in ids:
                raise ValueError("unknown_diagram_parent")
        for edge in self.edges:
            if edge.source not in ids or edge.target not in ids:
                raise ValueError("unknown_diagram_endpoint")
            if any(not math.isfinite(v) or abs(v) > 1000000 for p in edge.points for v in p):
                raise ValueError("invalid_diagram_geometry")
            if edge.label_at is not None and any(
                not math.isfinite(v) or abs(v) > 1000000 for v in edge.label_at
            ):
                raise ValueError("invalid_diagram_geometry")
        for proof in [
            *(p for n in self.nodes for p in n.evidence),
            *(p for e in self.edges for p in e.evidence),
        ]:
            if proof.commit != self.commit:
                raise ValueError("diagram_evidence_mismatch")
        for step in self.steps:
            if not set(step.node_ids) <= ids or not set(step.edge_ids) <= edge_ids:
                raise ValueError("unknown_walkthrough_identity")
        return self


class DiagramCamera(WebValue):
    x: float = Field(default=0, ge=-1000000, le=1000000, allow_inf_nan=False)
    y: float = Field(default=0, ge=-1000000, le=1000000, allow_inf_nan=False)
    zoom: float = Field(default=1, ge=0.1, le=3, allow_inf_nan=False)


class DiagramStateInput(WebValue):
    version: int = Field(default=0, ge=0)
    query: DiagramQuery
    selected: str = Field(default="", max_length=2048)
    camera: DiagramCamera | None = None


class DiagramState(DiagramStateInput):
    pass
