"""Owner authorization precedes cache, repository acquisition and trusted layout."""

import hashlib
import json
from subprocess import TimeoutExpired
from typing import Protocol

from smartregression.application.auth import AuthFailure
from smartregression.contracts.diagrams import (
    DiagramDocument,
    DiagramQuery,
    DiagramState,
    DiagramStateInput,
)
from smartregression.contracts.repository import RepositoryTree
from smartregression.core.diagrams import dependency_document, structure_document


class DiagramStore(Protocol):
    def load_tree(self, owner: str, project: str, key: str) -> RepositoryTree | None: ...
    def save_tree(self, owner: str, project: str, key: str, tree: RepositoryTree) -> None: ...
    def load(self, owner: str, project: str, key: str) -> DiagramDocument | None: ...
    def save(self, owner: str, project: str, key: str, document: DiagramDocument) -> None: ...
    def state(self, owner: str, project: str, commit: str, mode: str) -> DiagramState | None: ...
    def save_state(
        self, owner: str, project: str, commit: str, body: DiagramStateInput
    ) -> DiagramState: ...


class DiagramService:
    def __init__(self, projects, explorer, layout, store: DiagramStore | None = None):
        self.projects, self.explorer, self.layout, self.store = projects, explorer, layout, store

    def build(self, owner: str, project: str, commit: str, query: DiagramQuery) -> DiagramDocument:
        current = self.projects.get(owner, project)
        # Include parser and renderer versions, locale/font metrics, scope and filters.
        from smartregression.core.diagrams import VERSION
        from smartregression.core.explorer.graph import PARSER_CONFIG

        key = hashlib.sha256(
            json.dumps(
                [
                    current.repository_url,
                    commit,
                    query.model_dump(),
                    VERSION,
                    PARSER_CONFIG,
                    "archify-fe63737a/2",
                    "mono/2",
                ],
                sort_keys=True,
            ).encode()
        ).hexdigest()
        if self.store:
            cached = self.store.load(owner, project, key)
            if cached:
                if (
                    cached.commit != commit
                    or cached.repository_url != current.repository_url
                    or cached.mode != query.mode
                ):
                    raise AuthFailure("diagram_identity_mismatch", 503)
                return cached
        try:
            if query.mode == "structure":
                tree_key = hashlib.sha256(
                    json.dumps(["git-tree/1", current.repository_url, commit]).encode()
                ).hexdigest()
                tree = self.store.load_tree(owner, project, tree_key) if self.store else None
                if tree is None:
                    tree = self.projects.tree(owner, project, commit)
                    if tree.commit != commit or tree.repository_url != current.repository_url:
                        raise AuthFailure("diagram_identity_mismatch", 503)
                    if self.store:
                        self.store.save_tree(owner, project, tree_key, tree)
                if tree.commit != commit or tree.repository_url != current.repository_url:
                    raise AuthFailure("diagram_identity_mismatch", 503)
                document = structure_document(tree, query)
            else:
                snapshot, _ = self.explorer.read(owner, project, commit)
                document = dependency_document(snapshot.graph, current.repository_url, query)
            try:
                document = self.layout(document, query)
            except ValueError, OSError, TimeoutError, TimeoutExpired:
                # A failed renderer never erases readable topology or changes its meaning.
                document = self.simple(document)
                document.limitations.append(
                    "Layout Archify chưa sẵn sàng; đang dùng bố trí đơn giản."
                )
            if len(document.model_dump_json().encode()) > 2_000_000:
                raise ValueError("diagram_scope_limit")
            if self.store and document.layout_engine == "archify":
                self.store.save(owner, project, key, document)
            return document
        except AuthFailure:
            raise
        except ValueError as error:
            code = str(error)
            if code not in {"diagram_scope_limit", "unknown_focus_path"}:
                code = "diagram_build_failed"
            raise AuthFailure(code, 422) from None

    @staticmethod
    def simple(document: DiagramDocument) -> DiagramDocument:
        return DiagramDocument.model_validate(
            document.model_dump()
            | {
                "layout_engine": "simple",
                "nodes": [
                    n.model_dump()
                    | {"x": (i % 5) * 270, "y": (i // 5) * 140, "width": 230, "height": 84}
                    for i, n in enumerate(document.nodes)
                ],
            }
        )

    def state(self, owner: str, project: str, commit: str, mode: str) -> DiagramState | None:
        self.projects.get(owner, project)
        return self.store.state(owner, project, commit, mode) if self.store else None

    def save_state(
        self, owner: str, project: str, commit: str, body: DiagramStateInput
    ) -> DiagramState:
        self.projects.get(owner, project)
        if not self.store:
            raise AuthFailure("diagram_state_unavailable", 503)
        return self.store.save_state(owner, project, commit, body)
