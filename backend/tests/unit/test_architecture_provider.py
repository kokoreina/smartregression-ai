"""No network: structured Gemini boundary enforces citations, tools and one attempt."""

import json
from types import SimpleNamespace

from smartregression.adapters.llm.architecture import GeminiArchitectureGenerator
from smartregression.adapters.llm.budget import BudgetLedger
from smartregression.core.explorer.architecture import preview_sources, static_meaning


def make(tmp_path, invalid=False, quota=False):
    preview = preview_sources("a" * 40, {"README.md": {"source": "A library of useful examples."}})
    value = static_meaning(preview).model_dump()
    if invalid:
        value["components"][0]["evidence_ids"] = ["foreign-repo-proof"]

    class Models:
        calls = 0

        async def count_tokens(self, **kwargs):
            return SimpleNamespace(total_tokens=300)

        async def generate_content(self, **kwargs):
            self.calls += 1
            assert kwargs["config"].automatic_function_calling.disable
            request = kwargs["config"].http_options.extra_body
            assert request["generationConfig"]["maxOutputTokens"] == 2048
            assert "tools" not in request
            if quota:
                from google.genai.errors import ClientError

                raise ClientError(429, {"error": {"code": 429, "message": "Synthetic quota"}})
            return SimpleNamespace(
                candidates=[SimpleNamespace(finish_reason="STOP")],
                text=json.dumps(value),
                usage_metadata=None,
                model_version="synthetic-model",
            )

    models = Models()

    async def close(*_):
        pass

    provider = SimpleNamespace(
        settings=SimpleNamespace(model="gemini-3.8-flash"),
        client_factory=lambda _: SimpleNamespace(aio=SimpleNamespace(models=models)),
        _close=close,
    )
    return (
        GeminiArchitectureGenerator(
            provider, BudgetLedger(tmp_path / "budget.json", session_id="synthetic-test")
        ),
        preview,
        models,
    )


def test_structured_success_is_stored_separately_from_accounting_receipt(tmp_path):
    generator, preview, models = make(tmp_path)
    meaning, receipt = generator.generate(preview, "structured-success")
    assert meaning.project_type == "library" and receipt.status == "completed"
    assert receipt.model == "synthetic-model" and receipt.usage.cost_usd is None
    assert models.calls == 1


def test_foreign_citation_is_rejected_without_retry(tmp_path):
    generator, preview, models = make(tmp_path, invalid=True)
    meaning, receipt = generator.generate(preview, "foreign-citation")
    assert meaning is None and receipt.error_code == "provider_invalid_output"
    assert models.calls == 1


def test_quota_failure_is_not_retried(tmp_path):
    generator, preview, models = make(tmp_path, quota=True)
    meaning, receipt = generator.generate(preview, "quota-failure")
    assert meaning is None and receipt.error_code == "provider_quota"
    assert models.calls == 1
