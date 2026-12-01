"""Cross-project acceptance expectations, independent of discovery implementation."""

import pytest

from smartregression.adapters.architecture_syntax import capture_syntax
from smartregression.core.architecture_system import candidate_path, discover_system

SHA = "a" * 40
URL = "https://github.com/fixture/architecture"


def test_valid_javascript_nul_literal_is_jsonb_safe_and_lossless():
    import json

    from smartregression.core.architecture_literals import restore_literals

    facts = capture_syntax({"scripts/governance.mjs": "const paths = output.split('\\0');"})
    payload = json.dumps(facts, ensure_ascii=False)
    assert "\\u0000" not in payload
    restored = restore_literals(facts)
    assert restored["scripts/governance.mjs"]["calls"][0]["args"] == ["\0"]


def test_python_library_is_visible_even_when_ci_exists():
    doc = discover_system(
        URL,
        SHA,
        {
            "README.md": "# SQL tools\nA library for parsing SQL.",
            "pyproject.toml": '[project]\nname="sql-tools"\nversion="1"\n',
            "sqltools/__init__.py": "def parse(text):\n    return text\n",
            ".github/workflows/test.yml": (
                "name: tests\non: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps: []\n"
            ),
        },
    )
    overview = next(v for v in doc.views if v.id == "overview")
    assert any(c.category == "library" and c.id in overview.component_ids for c in doc.components)
    assert doc.schema_version == "2.0.0"


def test_example_and_test_applications_are_not_promoted_to_product_architecture():
    sources = {
        "README.md": "# Package",
        "tests/app.py": "from fastapi import FastAPI\napp=FastAPI()",
        "examples/site/package.json": '{"dependencies":{"react":"1"}}',
        "examples/site/main.jsx": "createRoot(document.body).render(<App/>);",
    }
    doc = discover_system(URL, SHA, sources, syntax=capture_syntax(sources))
    assert not {"backend", "frontend"} & {c.category for c in doc.components}


def test_readme_examples_are_not_runtime_request_or_route_evidence():
    sources = {
        "web/package.json": '{"dependencies":{"react":"1"}}',
        "web/main.jsx": "createRoot(document.body).render(<App/>); fetch('/api/fake');",
        "web/README.md": "Example: fetch('/api/real')",
        "api/package.json": '{"dependencies":{"express":"1"}}',
        "api/main.js": "const app=express(); app.get('/api/real',handler);",
        "api/README.md": "Example: app.get('/api/fake',handler)",
    }
    doc = discover_system(URL, SHA, sources, syntax=capture_syntax(sources))
    assert not doc.relationships


def test_encoded_import_literals_are_unresolved_instead_of_crashing_discovery():
    sources = {
        "web/package.json": '{"dependencies":{"react":"1"}}',
        "web/main.jsx": (
            "import client from './\\0client.js'; createRoot(document.body).render(<App/>); "
            "client.get('/api/real');"
        ),
        "api/package.json": '{"dependencies":{"express":"1"}}',
        "api/main.js": "const app=express(); app.get('/api/real',handler);",
    }
    doc = discover_system(URL, SHA, sources, syntax=capture_syntax(sources))
    assert doc.components and not doc.relationships


def test_toolkit_and_unknown_language_still_have_sourced_overview():
    doc = discover_system(
        URL,
        SHA,
        {
            "README.md": "# Market toolkit\nResearch workflows and skills.",
            "skills/research/SKILL.md": "# Research market\nUse price data to prepare a report.",
            "tools/convert.zig": "pub fn main() void {}",
        },
    )
    assert doc.components
    assert any(c.category == "tooling" for c in doc.components)
    assert any(p.path.endswith("SKILL.md") for p in doc.evidence)
    assert not {"database", "backend"} & {c.category for c in doc.components}


def test_java_mobile_and_ai_are_distinct_applications_without_invented_database():
    sources = {
        "backend/build.gradle": "plugins { id 'org.springframework.boot' version '3.4.0' }",
        "backend/src/main/java/Main.java": (
            "@SpringBootApplication\npublic class Main { public static void "
            "main(String[] args) { SpringApplication.run(Main.class, args); } "
            "}"
        ),
        "apps/student/package.json": (
            '{"name":"student","dependencies":{"expo":"1","react":"1","react-native":"1"}}'
        ),
        "apps/student/App.tsx": "export default function App(){return <View/>}",
        "ai/main.py": "from fastapi import FastAPI\napp = FastAPI()\n",
    }
    doc = discover_system(URL, SHA, sources, syntax=capture_syntax(sources))
    assert {"mobile", "backend"} <= {c.category for c in doc.components}
    assert any(c.technology == "Spring Boot" for c in doc.components)
    assert "database" not in {c.category for c in doc.components}
    assert len(doc.subsystems) >= 3


def test_generic_reader_accepts_other_ecosystems_without_accepting_secrets():
    for path in [
        "src/main.go",
        "app/Main.java",
        "Cargo.toml",
        "pubspec.yaml",
        "src/lib.rs",
        "project.csproj",
        "build.gradle",
        "src/main.zig",
    ]:
        assert candidate_path(path), path
    for path in [".env", "secret.key", "node_modules/package/a.js", "photo.png"]:
        assert not candidate_path(path), path


@pytest.mark.parametrize(
    "path,source,technology",
    [
        ("go.mod", "module example.com/demo\ngo 1.24", "Go"),
        ("Cargo.toml", '[package]\nname="demo"', "Rust"),
        ("composer.json", '{"name":"demo/library"}', "PHP"),
        ("Gemfile", 'source "https://rubygems.org"', "Ruby"),
        ("app.csproj", '<Project Sdk="Microsoft.NET.Sdk"/>', ".NET"),
        ("pubspec.yaml", "name: demo\ndependencies:\n  flutter:\n    sdk: flutter", "Dart/Flutter"),
        ("environment.yml", "name: model\ndependencies:\n  - pytorch", "Data/ML"),
    ],
)
def test_manifest_overview_without_specialized_parser(path, source, technology):
    doc = discover_system(URL, SHA, {path: source})
    assert any(c.technology == technology and c.basis == "configuration" for c in doc.components)
    assert not doc.relationships


def test_spring_route_link_requires_real_ast_and_both_sides_of_evidence():
    sources = {
        "web/package.json": '{"dependencies":{"react":"1"}}',
        "web/main.jsx": "createRoot(document.body).render(<App/>); fetch('/api/items');",
        "api/build.gradle": "plugins { id 'org.springframework.boot' }",
        "api/Main.java": "@SpringBootApplication public class Main {}",
        "api/Controller.java": (
            '@RestController @RequestMapping("/api") class Items { '
            '@GetMapping("/items") public String items(){return "ok";} }'
        ),
    }
    doc = discover_system(URL, SHA, sources, syntax=capture_syntax(sources))
    edge = next(e for e in doc.relationships if e.kind == "request")
    paths = {e.path for e in doc.evidence if e.id in edge.evidence_ids}
    assert paths == {"api/Controller.java", "web/main.jsx"}
    sources["api/Controller.java"] = (
        'class Items { String example="@GetMapping(\\"/api/items\\")"; }'
    )
    assert not discover_system(URL, SHA, sources, syntax=capture_syntax(sources)).relationships


def test_large_tree_returns_partial_inventory_instead_of_failing(tmp_path, monkeypatch):
    import httpx

    from smartregression.adapters.github_repository import GithubRepository

    source = GithubRepository(URL, tmp_path, httpx.Client())
    monkeypatch.setattr(
        source, "tree", lambda _: (_ for _ in ()).throw(ValueError("repository_tree_limit"))
    )

    def json_data(path):
        if "/git/commits/" in path:
            return {"sha": SHA, "tree": {"sha": "b" * 40}}
        return {
            "sha": "b" * 40,
            "truncated": False,
            "tree": [
                {
                    "path": f"file{i}.go",
                    "type": "blob",
                    "mode": "100644",
                    "sha": "c" * 40,
                    "size": 10,
                }
                for i in range(5001)
            ],
        }

    monkeypatch.setattr(source, "_json", json_data)
    tree, entries = source.architecture_manifest(SHA)
    assert len(tree.entries) == len(entries) == 5000
    assert source.architecture_complete is False
    source.client.close()


def test_ai_cannot_promote_documentation_to_observed_source_or_request_outside_scope():
    from types import SimpleNamespace

    from smartregression.core.architecture_context import architecture_context, validate_proposal

    sources = {"README.md": "# Toolkit\nProduces market reports."}
    doc = discover_system(URL, SHA, sources)
    preview = architecture_context(doc, sources)
    context = SimpleNamespace(
        excerpts=preview.packets[0],
        context={"catalog": [], "allowed_files": preview.files, "stage": "evidence"},
    )
    component = doc.components[0].model_dump() | {
        "basis": "source",
        "evidence_ids": [preview.packets[0][0].evidence.id],
    }
    with pytest.raises(ValueError, match="architecture_basis_mismatch"):
        validate_proposal({"introduction": "Tổng quan", "components": [component]}, context)
    with pytest.raises(ValueError, match="architecture_invalid_evidence_request"):
        validate_proposal(
            {"introduction": "Tổng quan", "evidence_requests": [{"file_id": "outside"}]}, context
        )


def test_model_additions_remain_inferred_and_scope_hash_covers_unselected_files():
    from smartregression.contracts.architecture_system import SystemProposal
    from smartregression.core.architecture_context import architecture_context, merge_proposal

    sources = {"README.md": "# Toolkit\nProduces market reports."}
    doc = discover_system(URL, SHA, sources)
    preview = architecture_context(doc, sources)
    proposal = SystemProposal(
        introduction="Tổng quan",
        components=[doc.components[0].model_copy(update={"id": "model-component"})],
    )
    merged = merge_proposal(doc, proposal, preview.packets[0])
    assert (
        next(c for c in merged.components if c.id not in {n.id for n in doc.components}).assessment
        == "inferred"
    )
    sources["other/main.zig"] = "pub fn main() void {}"
    assert architecture_context(doc, sources).context_hash != preview.context_hash


def test_adaptive_read_can_request_later_ranges_in_a_current_file():
    from smartregression.core.architecture_context import offered_files

    files = [{"id": str(i), "path": f"app/file{i}.go", "lines": 500} for i in range(70)]
    offered = offered_files(files, {"app/file0.go"}, 3)
    assert any(f["id"] == "0" for f in offered)
    assert len(offered) <= 20


def test_metadata_resume_reuses_completed_subtrees_after_network_failure(tmp_path, monkeypatch):
    import httpx

    from smartregression.adapters.github_repository import GithubRepository

    cached, calls = {}, {}
    source = GithubRepository(URL, tmp_path, httpx.Client())
    monkeypatch.setattr(
        source, "tree", lambda _: (_ for _ in ()).throw(ValueError("repository_tree_limit"))
    )

    def read(path):
        if "/git/commits/" in path:
            return {"sha": SHA, "tree": {"sha": "b" * 40}}
        oid = path.rsplit("/", 1)[-1]
        calls[oid] = calls.get(oid, 0) + 1
        if oid == "b" * 40:
            return {
                "sha": oid,
                "truncated": False,
                "tree": [
                    {"path": name, "type": "tree", "mode": "040000", "sha": char * 40}
                    for name, char in [("app", "c"), ("service", "d")]
                ],
            }
        if oid == "d" * 40 and calls[oid] == 1:
            raise ValueError("github_timeout")
        return {
            "sha": oid,
            "truncated": False,
            "tree": [
                {"path": "main.py", "type": "blob", "mode": "100644", "sha": "e" * 40, "size": 10}
            ],
        }

    monkeypatch.setattr(source, "_json", read)
    source.architecture_checkpoint = lambda key, value: cached.update({key: value})
    source.architecture_cached_trees = cached
    with pytest.raises(ValueError, match="github_timeout"):
        source.architecture_manifest(SHA)
    tree, entries = source.architecture_manifest(SHA)
    assert calls["b" * 40] == calls["c" * 40] == 1
    assert len(tree.entries) == 4 and len(entries) == 2
    assert source.architecture_complete
    source.client.close()
