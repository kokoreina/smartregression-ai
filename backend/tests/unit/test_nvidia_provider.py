"""NVIDIA wire contract and existing application consumers; no live network."""

import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest

from smartregression.adapters.llm.architecture import GeminiArchitectureGenerator
from smartregression.adapters.llm.budget import BudgetLedger
from smartregression.adapters.llm.nvidia import NvidiaFailure, NvidiaProvider
from smartregression.adapters.llm.repository_summary import GeminiRepositoryNarrator
from smartregression.ai_config import NVIDIA_MODEL, AiSettings, NvidiaCredential
from smartregression.core.explorer.architecture import preview_sources, static_meaning
from smartregression.core.retrieval.exclusions import contains_recognized_secret


def make_provider(output, *, status=200, finish="stop", usage=None, **message_extra):
    calls = []

    def handle(request):
        wire = json.loads(request.content)
        calls.append(wire)
        assert request.url.host == "integrate.api.nvidia.com"
        assert request.url.path == "/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer nvapi-synthetic-test"
        assert wire["model"] == NVIDIA_MODEL
        assert wire["chat_template_kwargs"] == {"enable_thinking": False}
        assert wire["response_format"]["type"] == "json_schema"
        assert "tools" not in wire and "systemInstruction" not in wire
        return httpx.Response(
            status,
            json={
                "model": NVIDIA_MODEL,
                "choices": [
                    {
                        "finish_reason": finish,
                        "message": {
                            "role": "assistant",
                            "content": json.dumps(output),
                            **message_extra,
                        },
                    }
                ],
                "usage": usage,
            },
        )

    return NvidiaProvider("nvapi-synthetic-test", transport=httpx.MockTransport(handle)), calls


def test_narrative_uses_nvidia_with_canonical_evidence_and_unknown_cost(tmp_path):
    payload = {"files": ["app.py"], "observations": [{"id": "proof-1", "path": "app.py"}]}
    provider, calls = make_provider(
        {
            "summary": "Ứng dụng xử lý yêu cầu.",
            "findings": [
                {
                    "path": "app.py",
                    "explanation": "Nên kiểm tra phần xử lý này.",
                    "evidence_ids": ["proof-1"],
                }
            ],
            "limitations": ["Chưa chạy kiểm thử."],
        },
        usage={
            "prompt_tokens": 50,
            "completion_tokens": 40,
            "total_tokens": 90,
            "completion_tokens_details": {"reasoning_tokens": 0},
        },
    )
    ledger = BudgetLedger(tmp_path / "budget.json", session_id="nvidia-test")
    result = GeminiRepositoryNarrator(provider, ledger).explain(payload, run_id="narrative-1")
    assert result.status == "completed" and result.model == NVIDIA_MODEL
    assert result.usage.input_tokens == 50 and result.usage.cost_usd is None
    assert len(calls) == 1
    entry = ledger.read()["runs"][0]["entries"][-1]
    assert entry["state"] == "unknown" and entry["actual_micro_usd"] is None


@pytest.mark.parametrize("foreign", [False, True])
def test_architecture_validates_nvidia_evidence_and_never_retries(tmp_path, foreign):
    preview = preview_sources("a" * 40, {"README.md": {"source": "A library of useful examples."}})
    output = static_meaning(preview).model_dump()
    if foreign:
        output["components"][0]["evidence_ids"] = ["foreign-proof"]
    provider, calls = make_provider(output)
    generator = GeminiArchitectureGenerator(
        provider, BudgetLedger(tmp_path / "b.json", session_id="test")
    )
    meaning, receipt = generator.generate(preview, "architecture-1")
    assert (receipt.status == "completed") is not foreign
    assert (meaning is None) is foreign
    if foreign:
        assert receipt.error_code == "provider_invalid_output"
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (401, "provider_auth"),
        (403, "provider_permission"),
        (429, "provider_rate_limit"),
        (503, "provider_unavailable"),
        (302, "provider_configuration"),
    ],
)
def test_errors_are_safe_and_single_attempt(tmp_path, status, code):
    preview = preview_sources("a" * 40, {"README.md": {"source": "A library."}})
    provider, calls = make_provider({}, status=status)
    generator = GeminiArchitectureGenerator(
        provider, BudgetLedger(tmp_path / "b.json", session_id="test")
    )
    _, receipt = generator.generate(preview, "failure-1")
    assert receipt.status == "failed" and receipt.error_code == code
    assert "nvapi" not in receipt.model_dump_json() and len(calls) == 1


@pytest.mark.parametrize(
    "extra", [{"tool_calls": [{"id": "bad"}]}, {"function_call": {"name": "bad"}}]
)
def test_nvidia_rejects_tool_output(tmp_path, extra):
    preview = preview_sources("a" * 40, {"README.md": {"source": "A library."}})
    provider, calls = make_provider({}, **extra)
    generator = GeminiArchitectureGenerator(
        provider, BudgetLedger(tmp_path / "b.json", session_id="test")
    )
    _, receipt = generator.generate(preview, "tool-1")
    assert receipt.error_code == "provider_invalid_output" and len(calls) == 1


def test_large_input_rejected_before_dispatch(tmp_path):
    provider, calls = make_provider({})
    result = GeminiRepositoryNarrator(
        provider, BudgetLedger(tmp_path / "b.json", session_id="test")
    ).explain({"files": [], "observations": [], "padding": "x" * 12000}, run_id="big")
    assert result.error_code == "provider_budget" and not calls


def test_configuration_has_no_silent_fallback(monkeypatch, tmp_path):
    assert AiSettings.load({}).model == NVIDIA_MODEL
    assert AiSettings.load({}).provider == "nvidia"
    with pytest.raises(ValueError, match="invalid_ai_model"):
        AiSettings.load({"SMARTREGRESSION_AI_MODEL": "unknown"})
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    with pytest.raises(ValueError, match="missing_nvidia_api_key"):
        NvidiaCredential.load({})
    key = "nvapi-" + "x" * 40
    secret = tmp_path / "private.env"
    secret.write_text("NVIDIA_API_KEY=" + key)
    credential = NvidiaCredential.load({"SMARTREGRESSION_NVIDIA_ENV_FILE": str(secret)})
    assert credential.api_key == key and key not in repr(credential)
    assert contains_recognized_secret(key)


def test_tokenizer_tampering_is_rejected_before_dispatch(tmp_path):
    path = tmp_path / "tokenizer.json"
    path.write_text("{}")
    provider, _ = make_provider({})
    provider.tokenizer_path = path
    with pytest.raises(ValueError, match="invalid_nvidia_tokenizer"):
        provider.count_structured(
            {
                "model": "models/" + NVIDIA_MODEL,
                "systemInstruction": {"parts": [{"text": "test"}]},
                "contents": [],
                "generationConfig": {"maxOutputTokens": 128, "responseJsonSchema": {}},
            }
        )


def test_timeout_does_not_retry_or_leak_request():
    calls = []

    def timeout(request):
        calls.append(request)
        raise httpx.ReadTimeout("synthetic", request=request)

    provider = NvidiaProvider("nvapi-synthetic-test", transport=httpx.MockTransport(timeout))
    with pytest.raises(NvidiaFailure, match="provider_timeout") as failure:
        asyncio.run(
            provider.generate_structured(
                {
                    "model": "models/" + NVIDIA_MODEL,
                    "systemInstruction": {"parts": [{"text": "test"}]},
                    "contents": [],
                    "generationConfig": {"maxOutputTokens": 128, "responseJsonSchema": {}},
                }
            )
        )
    assert len(calls) == 1 and "nvapi" not in str(failure.value)


def test_changing_provider_invalidates_chat_consent_context():
    from smartregression.application.project_chat import ProjectChatService

    doc = SimpleNamespace(readiness="analysis", analyzer_version="fixture/1", revision="saved")
    store = SimpleNamespace(
        document=lambda *_a, **_k: doc,
        source_version=lambda *_: "v1",
        sources=lambda *_: {"app.py": {"source": "def main(): return 1"}},
    )
    ai = SimpleNamespace(identity="gemini:previous-model")
    service = ProjectChatService(None, SimpleNamespace(store=store), None, ai, None)
    _, _, previous = service.knowledge("owner", "project", "a" * 40)
    ai.identity = "nvidia:" + NVIDIA_MODEL
    _, _, current = service.knowledge("owner", "project", "a" * 40)
    assert previous != current


def test_changing_provider_invalidates_architecture_consent_context():
    from smartregression.application.architecture_system import SystemArchitectureService
    from smartregression.core.architecture_system import discover_system

    sources = {"app.py": "def main(): return 1"}
    doc = discover_system("https://github.com/example/fixture", "a" * 40, sources)
    store = SimpleNamespace(
        document=lambda *_a, **_k: doc,
        sources=lambda *_: {p: {"source": s} for p, s in sources.items()},
    )
    ai = SimpleNamespace(identity="gemini:previous-model", provider_label="Google Gemini")
    service = SystemArchitectureService(
        store, SimpleNamespace(get=lambda *_: None), None, None, None, ai
    )
    previous = service.context("owner", "project", "a" * 40, persist=False)
    ai.identity, ai.provider_label = "nvidia:" + NVIDIA_MODEL, "NVIDIA Nemotron"
    current = service.context("owner", "project", "a" * 40, persist=False)
    assert previous.context_hash != current.context_hash
    assert current.provider == "NVIDIA Nemotron"
