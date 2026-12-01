"""Consent is an exact bounded source manifest; model output cannot invent evidence."""

from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from smartregression.core.architecture_context import architecture_context, validate_proposal
from smartregression.core.architecture_system import discover_system


def test_packet_bounds_and_citations_are_checked():
    sources = {f"app{i}/package.json": '{"dependencies":{"express":"1"}}' for i in range(12)}
    sources.update({f"app{i}/main.js": "const app=express();" for i in range(12)})
    doc = discover_system("https://github.com/fixture/system", "a" * 40, sources)
    preview = architecture_context(doc, sources)
    assert 1 < len(preview.packets) <= 8
    assert preview.generation_limit == 9  # includes bounded adaptive reads and synthesis
    for packet in preview.packets:
        assert len({e.evidence.path for e in packet}) <= 5
        assert sum(len(e.content.encode()) for e in packet) <= 14000
    packet = SimpleNamespace(
        excerpts=preview.packets[0], context={"catalog": [], "stage": "evidence"}
    )
    component = doc.components[0].model_dump() | {"evidence_ids": ["foreign"]}
    with pytest.raises(ValueError, match="architecture_invalid_evidence"):
        validate_proposal({"introduction": "Overview", "components": [component]}, packet)
    component["evidence_ids"] = [packet.excerpts[0].evidence.id]
    component["role"] = "<script>attack()</script>"
    with pytest.raises(ValueError, match="architecture_invalid_content"):
        validate_proposal({"introduction": "Overview", "components": [component]}, packet)


def test_document_rejects_group_category_and_identity_mismatch():
    doc = discover_system(
        "https://github.com/fixture/system",
        "a" * 40,
        {"package.json": '{"dependencies":{"express":"1"}}', "app.js": "express();"},
    )
    value = doc.model_dump()
    value["groups"][0]["category"] = "frontend"
    with pytest.raises(ValidationError, match="architecture_invalid_group"):
        type(doc).model_validate(value)
    value = doc.model_dump()
    value["views"].append(value["views"][0])
    with pytest.raises(ValidationError, match="architecture_duplicate_identity"):
        type(doc).model_validate(value)
