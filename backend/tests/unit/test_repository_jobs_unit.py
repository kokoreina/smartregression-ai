"""Commit comparison uses true parent identity, Git hashes, and immutable base evidence."""

from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from smartregression.adapters.parsers.javascript import parse_javascript
from smartregression.application.auth import AuthFailure
from smartregression.application.repository_jobs import RepositoryJobService
from smartregression.contracts.repository import RepositoryTree
from smartregression.contracts.repository_jobs import ArchitectureGenerate, RepositoryJobInput
from smartregression.contracts.snapshots import ExplorerSnapshot
from smartregression.core.explorer.graph import build_graph

A = "a" * 40
B = "b" * 40
URL = "https://github.com/example/repo"


def snapshot(sha, sources, blob="c"):
    tree = RepositoryTree(
        repository_url=URL,
        commit=sha,
        tree_sha="d" * 40,
        entries=[
            {
                "path": path,
                "kind": "file",
                "size": len(raw),
                "blob_sha": (blob if path == "c.py" else "e") * 40,
            }
            for path, raw in sources.items()
        ],
    )
    return ExplorerSnapshot(
        tree=tree, graph=build_graph("repo", sha, sources, parse_javascript), excluded_paths=[]
    )


class Projects:
    def get(self, *_):
        return SimpleNamespace(repository_url=URL, archived=False)

    def repository(self, *_):
        return SimpleNamespace(commits=[SimpleNamespace(sha=B)])


def service(parents=None):
    source = SimpleNamespace(
        commit_info=lambda sha: SimpleNamespace(parents=parents if parents is not None else [A])
    )
    return RepositoryJobService(
        None,
        Projects(),
        None,
        lambda url: nullcontext(source),
        parse_javascript,
        lambda doc, query: doc,
    )


def test_changed_file_uses_blob_identity_even_when_size_is_equal():
    old = snapshot(A, {"a.py": "import b\n", "b.py": "import c\n", "c.py": "value=1\n"})
    new = snapshot(B, {"a.py": "import b\n", "b.py": "import c\n", "c.py": "value=2\n"}, "f")
    result = service().compare("owner", "project", SimpleNamespace(commit=B, base=A), new, old)
    assert [(c.path, c.change) for c in result.changes] == [("c.py", "modified")]
    assert result.impact.direct == ["b.py"] and result.impact.indirect == ["a.py"]
    assert result.impact.paths["a.py"] == ["c.py", "b.py", "a.py"]


def test_deleted_origin_uses_base_evidence():
    old = snapshot(A, {"a.py": "import b\n", "b.py": "import c\n", "c.py": "value=1\n"})
    new = snapshot(B, {"a.py": "import b\n", "b.py": "import c\n"})
    result = service().compare("owner", "project", SimpleNamespace(commit=B, base=A), new, old)
    assert "b.py" in result.impact.direct and "a.py" in result.impact.indirect
    assert any(p.commit == A for p in result.evidence)


def test_first_parent_is_not_next_commit_in_recent_history():
    seen = []
    s = service([A, "c" * 40])
    s.store = SimpleNamespace(
        create=lambda owner, project, body, commit, base, url: seen.append(base)
    )
    s.create(
        "owner",
        "project",
        RepositoryJobInput(operation="changes", commit=B, idempotency_key="parent-test"),
    )
    assert seen == [A]


def test_root_commit_has_empty_baseline():
    new = snapshot(B, {"a.py": "x=1"})
    result = service([]).compare(
        "owner", "project", SimpleNamespace(commit=B, base=None), new, None
    )
    assert result.base is None and all(c.change == "added" for c in result.changes)


def test_consent_is_checked_before_reading_or_provider():
    s = service()
    with pytest.raises(AuthFailure, match="metadata_egress_consent_required"):
        s.generate(
            "owner",
            "project",
            ArchitectureGenerate(commit=B, context_hash="a" * 64, idempotency_key="consent-test"),
        )
    with pytest.raises(AuthFailure, match="excerpt_egress_consent_required"):
        s.generate(
            "owner",
            "project",
            ArchitectureGenerate(
                commit=B,
                context_hash="a" * 64,
                idempotency_key="consent-test",
                allow_metadata_egress=True,
            ),
        )


def test_base_partial_coverage_is_not_reported_as_complete():
    old = snapshot(A, {"a.py": "import b\n", "b.py": "x=1"})
    new = snapshot(B, {"a.py": "import b\n", "b.py": "x=2"}, "f")
    old.graph.coverage.status = "partial"
    result = service().compare("owner", "project", SimpleNamespace(commit=B, base=A), new, old)
    assert result.impact.coverage.status == "partial"
    assert "Chưa đủ dữ liệu" in " ".join(result.limitations)


def test_architecture_source_checks_owner_path_range_and_available_content():
    s = service()
    s.store = SimpleNamespace(files=lambda *_: {"README.md": {"source": "one\ntwo\nthree"}})
    assert s.source("owner", "project", B, "README.md", 2, 3).content == "two\nthree"
    for path, start, end, code in [
        ("../secret", 1, 2, "invalid_source_path"),
        ("README.md", 1, 201, "source_range_limit"),
        ("README.md", 4, 5, "source_range_invalid"),
        ("missing.py", 1, 2, "source_not_available"),
    ]:
        with pytest.raises(AuthFailure, match=code):
            s.source("owner", "project", B, path, start, end)
    s.projects.get = lambda *_: (_ for _ in ()).throw(AuthFailure("project_not_found", 404))
    with pytest.raises(AuthFailure, match="project_not_found"):
        s.source("stranger", "project", B, "README.md", 1, 2)


def test_generation_reconstructs_only_approved_excerpt_after_more_files_arrive():
    from smartregression.contracts.repository import NarrativeResult
    from smartregression.core.explorer.architecture import preview_sources

    records = {"README.md": {"source": "This is a library.\nRead the API."}}
    approved = preview_sources(B, records)
    records["package.json"] = {"source": '{"name":"newly-read-file"}'}
    seen, finished = [], []
    s = service()
    s.store = SimpleNamespace(files=lambda *_: records)
    s.ai = SimpleNamespace(
        store=SimpleNamespace(
            start=lambda *_: True,
            scoped_get=lambda *_: SimpleNamespace(
                context_hash=approved.context_hash,
                provenance={"excerpt_ranges": [e.evidence.model_dump() for e in approved.excerpts]},
            ),
            finish=lambda *args: finished.append(args[-1]),
        )
    )
    s.generator = lambda preview, *_: (
        seen.append(preview),
        NarrativeResult(status="failed", error_code="provider_timeout"),
    )
    s.execute_architecture("owner", "project", "identity", 1, "campaign", B)
    assert seen[0].context_hash == approved.context_hash
    assert [e.evidence.path for e in seen[0].excerpts] == ["README.md"]
    assert finished[0].error_code == "provider_timeout"


def test_graph_capacity_preserves_sources_without_claiming_zero_impact(monkeypatch):
    import smartregression.application.repository_jobs as jobs

    s = service()
    tree = snapshot(B, {"a.py": "x=1"}).tree
    entry = SimpleNamespace(path="a.py", blob_id="e" * 40, size=3)
    source = SimpleNamespace(
        web_manifest=lambda _: (tree, [entry]),
        verify_public=lambda: None,
        prepare_web_batch=lambda *_: None,
        web_blob=lambda *_: b"x=1",
    )
    records = {"old-doc.md": {"blob_sha": "f" * 40, "source": "No longer selected"}}

    def save(_, __, ___, values):
        records.update({path: {"blob_sha": blob, **value} for path, blob, value in values})

    s.store = SimpleNamespace(
        files=lambda *_: dict(records),
        reusable_files=lambda *_: [],
        save_files=save,
        architecture=lambda *_, **__: True,
    )
    saved = []
    s.explorer = SimpleNamespace(
        store=SimpleNamespace(
            load=lambda *_: None,
            save=lambda *args: saved.append(args),
        )
    )
    s.source_factory = lambda _: nullcontext(source)

    def limited(*args, **kwargs):
        assert set(args[2]) == {"a.py"}
        raise ValueError("graph_timeout")

    monkeypatch.setattr(jobs, "build_graph", limited)
    result = s.index("owner", "project", B, lambda *_: None)
    assert result.graph.coverage.status == "partial"
    assert result.graph.coverage.analyzed_files == []
    assert result.graph.coverage.unparsed_files == ["a.py"]
    assert result.graph.unresolved[0].reason == "graph_timeout"
    assert saved[0][-1] == {"a.py": "x=1"}
