"""Unit tests for generic source_roots resolution, per-file diff, AST symbols and clues."""

from smartregression.adapters.parsers.javascript import parse_javascript
from smartregression.contracts.explorer import UnresolvedRelation
from smartregression.core.explorer.change_details import (
    collect_unresolved_clues,
    dependents_for_file,
    reverse_import_map,
    summarize_file_change,
)
from smartregression.core.explorer.graph import build_graph, impact, python_source_roots

SHA = "a" * 40


def test_python_source_roots_resolves_src_and_nested_monorepo_layouts():
    sources = {
        "backend/src/myservice/__init__.py": "",
        "backend/src/myservice/storage/retention.py": "def prune():\n    return 1\n",
        "backend/src/myservice/api/main.py": (
            "from myservice.storage.retention import prune\ndef run():\n    return prune()\n"
        ),
        "backend/tests/test_retention.py": (
            "from myservice.storage.retention import prune\n"
            "def test_ok():\n    assert prune() == 1\n"
        ),
        "scripts/cli.py": "from myservice.api.main import run\nrun()\n",
    }
    roots = python_source_roots(sources)
    assert "" in roots and "backend/src" in roots
    graph = build_graph("owner/repo", SHA, sources, parse_javascript)
    res = impact(graph, {"backend/src/myservice/storage/retention.py"})
    assert set(res.direct) == {
        "backend/src/myservice/api/main.py",
        "backend/tests/test_retention.py",
    }
    assert res.indirect == ["scripts/cli.py"]


def test_python_source_roots_prefers_enclosing_root_and_rejects_cross_service_ambiguity():
    sources = {
        "svc_a/src/app/__init__.py": "",
        "svc_a/src/app/core.py": "x = 1\n",
        "svc_a/src/app/web.py": "from app.core import x\n",
        "svc_b/src/app/__init__.py": "",
        "svc_b/src/app/core.py": "x = 2\n",
        "tools/ambiguous.py": "from app.core import x\n",
    }
    graph = build_graph("owner/repo", SHA, sources, parse_javascript)
    edges = {(e.source_path, e.target_path) for e in graph.edges if e.kind == "imports"}
    assert ("svc_a/src/app/web.py", "svc_a/src/app/core.py") in edges
    assert not any(src == "tools/ambiguous.py" for src, _ in edges)


def test_summarize_file_change_extracts_diff_line_counts_and_ast_symbols():
    old_src = "def keep():\n    return 0\n\ndef prune(x):\n    return x\n"
    new_src = (
        "def keep():\n    return 0\n\n"
        "def prune(x):\n    return helper(x)\n\n"
        "def helper(v):\n    return v + 1\n"
    )
    info = summarize_file_change("pkg/mod.py", "modified", old_src, new_src, parse_javascript)
    assert info["added_lines"] == 4
    assert info["removed_lines"] == 1
    assert any(line.startswith("+") and "helper" in line for line in info["diff_excerpt"])
    by_name = {s.name: s for s in info["changed_symbols"]}
    assert set(by_name) == {"prune", "helper"}
    assert by_name["prune"].change == "modified"
    assert by_name["helper"].change == "added"


def test_summarize_file_change_redacts_secrets_and_handles_missing_sources():
    missing = summarize_file_change("img.png", "modified", None, None, parse_javascript)
    assert missing["added_lines"] is None and missing["removed_lines"] is None
    assert missing["diff_excerpt"] == []
    secret_src = "TOKEN = 'ghp_123456789012345678901234567890123456'\n"
    redacted = summarize_file_change("cfg.py", "added", None, secret_src, parse_javascript)
    assert redacted["diff_excerpt"] == []
    assert redacted["diff_truncated"] is True


def test_per_file_dependents_and_unresolved_clues():
    sources = {
        "a.py": "def f():\n    return 1\n",
        "b.py": "import a\n",
        "c.py": "import b\n",
    }
    graph = build_graph("owner/repo", SHA, sources, parse_javascript)
    rev = reverse_import_map(graph)
    direct, indirect, d_cnt, i_cnt = dependents_for_file(rev, "a.py")
    assert direct == ["b.py"] and indirect == ["c.py"]
    assert (d_cnt, i_cnt) == (1, 1)

    clues = collect_unresolved_clues(
        ["backend/src/pkg/work_admission.py"],
        [
            UnresolvedRelation(
                path="backend/src/pkg/jobs.py",
                reference="pkg.work_admission.admit",
                reason="external_or_unresolved_import",
                line=19,
            )
        ],
    )
    assert len(clues) == 1
    assert clues[0].referencing_path == "backend/src/pkg/jobs.py"
    assert clues[0].line == 19
