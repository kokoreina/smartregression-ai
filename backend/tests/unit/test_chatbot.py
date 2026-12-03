"""Product help stays distinct from snapshot facts and hypothetical impact."""

from fastapi.testclient import TestClient

from smartregression.adapters.parsers.javascript import parse_javascript
from smartregression.ai_config import NVIDIA_MODEL
from smartregression.api.main import create_app
from smartregression.core.explorer.graph import build_graph
from smartregression.core.explorer.repository_assistant import answer

SHA = "a" * 40


def test_public_guide_describes_real_features_without_database_or_secrets():
    with TestClient(create_app(mode="local-demo")) as client:
        response = client.get("/api/v1/chatbot/guide")
    assert response.status_code == 200
    body = response.json()
    assert body["model"] == NVIDIA_MODEL
    assert len(body["topics"]) >= 5
    assert "PostgreSQL" not in body["introduction"]
    assert all(topic["route"].startswith("/") for topic in body["topics"])
    assert "API_KEY" not in response.text


def test_product_help_does_not_bypass_repository_evidence_scope():
    sources = {"app.py": "def main():\n    return 1\n"}
    graph = build_graph("owner/repo", SHA, sources, parse_javascript)
    reply = answer(graph, sources, "SmartRegression là gì và cách sử dụng?")
    assert reply.kind == "no_evidence"
    assert reply.facts == []
    what_if_reply = answer(graph, sources, "Baseline SHA là gì và What-if dùng thế nào?")
    assert what_if_reply.kind == "no_evidence"
    assert what_if_reply.facts == []
    assert "40 ký tự hex" in what_if_reply.summary


def test_file_question_gets_disjoint_reverse_dependency_impact_not_keyword_matches():
    sources = {
        "leaf.py": "def work():\n    return 1\n",
        "middle.py": "import leaf\n",
        "app.py": "import middle\n",
        "other.py": "x=1\n",
    }
    graph = build_graph("owner/repo", SHA, sources, parse_javascript)
    reply = answer(graph, sources, "Nếu sửa leaf.py thì ảnh hưởng file nào?")
    assert "Giả sử" in reply.summary
    assert "1 trực tiếp" in reply.summary and "1 gián tiếp" in reply.summary
    facts = " ".join(f.text for f in reply.facts)
    assert "middle.py" in facts and "app.py" in facts
    assert "other.py" not in facts
    assert all(p.commit == SHA and p.path in sources for f in reply.facts for p in f.evidence)


def test_unknown_file_cannot_invent_impact():
    sources = {"leaf.py": "x=1\n"}
    reply = answer(
        build_graph("owner/repo", SHA, sources, parse_javascript),
        sources,
        "Sửa missing.py ảnh hưởng gì?",
    )
    assert reply.kind == "no_evidence"


def test_followup_file_reference_keeps_thread_snapshot_and_actual_graph():
    sources = {"leaf.py": "x=1", "app.py": "import leaf"}
    graph = build_graph("owner/repo", SHA, sources, parse_javascript)
    reply = answer(graph, sources, "Nếu sửa file này thì ảnh hưởng gì?", ["leaf.py là gì?"])
    assert "1 trực tiếp" in reply.summary
    assert reply.commit == SHA
    mixed = answer(graph, sources, "Sửa leaf.py và missing.py ảnh hưởng gì?")
    assert mixed.kind == "no_evidence"
