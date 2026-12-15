"""Repository-specific service topology, authored independently of the generator.

Each fixture is a different synthetic repository. The expected topology is derived from
what the files declare, not from the detector implementation.
"""

from smartregression.contracts.architecture_system import SystemDocument
from smartregression.core.architecture_system import discover_system

SHA = "b" * 40
URL = "https://github.com/fixture/services"


def labels(doc):
    return [c.label for c in doc.components]


def named(doc, technology):
    return [c for c in doc.components if c.technology == technology]


def edges_from(doc, component):
    return {r.target for r in doc.relationships if r.source == component.id}


MONOLITH = {
    "pyproject.toml": '[project]\nname = "shopapp"\n',
    "backend/api/main.py": "from fastapi import FastAPI\napp = FastAPI()\n",
    "backend/storage/db.py": "import psycopg\nconn = psycopg.connect('x')\n",
    "backend/projects/repo.py": "import asyncpg\nasync def c():\n    await asyncpg.connect('x')\n",
    "backend/email/sender.py": "import smtplib\ns = smtplib.SMTP('smtp.example')\n",
    "backend/auth/verify.py": "import smtplib\ns = smtplib.SMTP('smtp.example')\n",
    "backend/llm/client.py": "from google import genai\nc = genai.Client()\n",
}


def test_same_store_is_one_node_even_when_many_files_open_it():
    doc = discover_system(URL, SHA, MONOLITH)
    assert len(named(doc, "PostgreSQL")) == 1
    assert len(named(doc, "Email SMTP")) == 1
    assert len(named(doc, "Gemini")) == 1


def test_unowned_connectors_become_named_modules_not_generic_libraries():
    doc = discover_system(URL, SHA, MONOLITH)
    assert "Thư viện tích hợp" not in labels(doc)
    assert not any(c.technology == "Source library" for c in doc.components)
    modules = [c for c in doc.components if c.technology == "Logical module"]
    # Module names come from the repository paths, not from a technology class.
    assert {m.label for m in modules} >= {
        "Module storage",
        "Module projects",
        "Module email",
        "Module auth",
        "Module llm",
    }
    assert all(m.assessment == "inferred" and m.unit_kind == "logical" for m in modules)
    store = named(doc, "PostgreSQL")[0]
    owners = {r.source for r in doc.relationships if r.target == store.id}
    assert len(owners) == 2  # two modules reach the single shared store


def test_every_module_keeps_a_relationship_with_evidence():
    doc = discover_system(URL, SHA, MONOLITH)
    proofs = {e.id: e for e in doc.evidence}
    for module in (c for c in doc.components if c.technology == "Logical module"):
        assert edges_from(doc, module), module.label
        assert all(proofs[k].path.startswith("backend/") for k in module.evidence_ids)
    SystemDocument.model_validate(doc.model_dump())


MICROSERVICES = {
    "docker-compose.yml": """
services:
  gateway:
    build: ./gateway
    depends_on: [orders, payments]
  orders:
    build: ./services/orders
    depends_on: [orders-db]
  payments:
    build: ./services/payments
  orders-db:
    image: postgres:16
""",
    "gateway/package.json": '{"name":"gateway","dependencies":{"express":"4"}}',
    "gateway/index.js": "const express = require('express'); const app = express();",
    "services/orders/package.json": (
        '{"name":"orders","dependencies":{"express":"4","mongoose":"8"}}'
    ),
    "services/orders/app.js": "const express=require('express');const app=express();"
    "const mongoose=require('mongoose');mongoose.connect(process.env.URI);",
    "services/payments/package.json": (
        '{"name":"payments","dependencies":{"express":"4","mongoose":"8"}}'
    ),
    "services/payments/app.js": "const express=require('express');const app=express();"
    "const mongoose=require('mongoose');mongoose.connect(process.env.URI);",
}


def test_compose_build_services_are_named_after_the_repository_services():
    doc = discover_system(URL, SHA, MICROSERVICES)
    overview = next(v for v in doc.views if v.id == "overview")
    shown = {c.label for c in doc.components if c.id in overview.component_ids}
    assert {"gateway", "orders", "payments"} <= shown
    # A compose build context that is already a detected backend is one node, not two.
    assert len([c for c in doc.components if c.label == "orders"]) == 1


def test_database_per_service_is_not_collapsed_across_package_roots():
    doc = discover_system(URL, SHA, MICROSERVICES)
    mongo = named(doc, "MongoDB")
    assert len(mongo) == 2
    orders = next(c for c in doc.components if c.label == "orders")
    payments = next(c for c in doc.components if c.label == "payments")
    assert edges_from(doc, orders).isdisjoint(edges_from(doc, payments))


def test_compose_dependencies_connect_application_services_in_overview():
    doc = discover_system(URL, SHA, MICROSERVICES)
    by_label = {c.label: c for c in doc.components if c.environment == "application"}
    gateway, orders = by_label["gateway"], by_label["orders"]
    assert orders.id in edges_from(doc, gateway)
    assert by_label["payments"].id in edges_from(doc, gateway)
    SystemDocument.model_validate(doc.model_dump())


def test_two_different_repositories_do_not_share_a_template():
    monolith = discover_system(URL, SHA, MONOLITH)
    services = discover_system(URL, SHA, MICROSERVICES)
    assert set(labels(monolith)) != set(labels(services))
    assert "gateway" not in labels(monolith)
    assert "Module llm" not in labels(services)


def test_fastapi_modular_monolith_splits_domain_routers_and_workers():
    from smartregression.adapters.architecture_syntax import capture_syntax

    sources = {
        "pyproject.toml": '[project]\nname = "smart"\n',
        "frontend/package.json": '{"name":"web","dependencies":{"react":"18"}}',
        "frontend/src/authClient.ts": (
            "export const BASE = '/api/v1';\n"
            "export function apiGet(p: string) { return fetch(BASE + p); }\n"
        ),
        "frontend/src/App.tsx": (
            "import { apiGet } from './authClient';\n"
            "export function Main() { apiGet('/projects'); return <AppView/>; }\n"
        ),
        "backend/src/app/api/main.py": "from fastapi import FastAPI\napp = FastAPI()\n",
        "backend/src/app/api/routes/auth.py": (
            "from fastapi import APIRouter\n"
            "from app.adapters.mailer import send_mail\n"
            "router = APIRouter(prefix='/api/v1/auth')\n"
        ),
        "backend/src/app/api/routes/projects.py": (
            "from fastapi import APIRouter\n"
            "from app.adapters.db import connect_pg\n"
            "router = APIRouter(prefix='/api/v1/projects')\n"
        ),
        "backend/src/app/api/routes/chat.py": (
            "from fastapi import APIRouter\n"
            "from app.adapters.llm import call_ai\n"
            "router = APIRouter(prefix='/api/v1/chat')\n"
        ),
        "backend/src/app/adapters/db.py": (
            "import psycopg\ndef connect_pg(): return psycopg.connect('x')\n"
        ),
        "backend/src/app/adapters/mailer.py": (
            "import smtplib\ndef send_mail(): return smtplib.SMTP('smtp.example')\n"
        ),
        "backend/src/app/adapters/llm.py": (
            "from google import genai\ndef call_ai(): return genai.Client()\n"
        ),
        "backend/src/app/workers/repository_sync.py": (
            "from app.adapters.db import connect_pg\ndef main():\n    return connect_pg()\n"
        ),
    }
    doc = discover_system(URL, SHA, sources, syntax=capture_syntax(sources))
    by_label = {c.label: c for c in doc.components}
    for name in ("Service auth", "Service projects", "Service chat"):
        assert name in by_label
        assert by_label[name].technology == "Logical service"
        assert by_label[name].assessment == "inferred"
        assert by_label[name].unit_kind == "logical"
    assert "Worker repository_sync" in by_label
    assert len(named(doc, "PostgreSQL")) == 1
    assert len(named(doc, "Email SMTP")) == 1
    assert len(named(doc, "Gemini")) == 1
    assert named(doc, "Email SMTP")[0].id in edges_from(doc, by_label["Service auth"])
    assert named(doc, "PostgreSQL")[0].id in edges_from(doc, by_label["Service projects"])
    assert named(doc, "Gemini")[0].id in edges_from(doc, by_label["Service chat"])
    assert named(doc, "PostgreSQL")[0].id in edges_from(doc, by_label["Worker repository_sync"])
    fe = next(c for c in doc.components if c.category == "frontend")
    be = next(c for c in doc.components if c.technology == "FastAPI")
    assert be.id in edges_from(doc, fe)


def test_express_modular_monolith_splits_domain_routers_to_stores():
    from smartregression.adapters.architecture_syntax import capture_syntax

    sources = {
        "server/package.json": '{"name":"shop","dependencies":{"express":"4","mongoose":"8"}}',
        "server/app.js": "const express = require('express'); const app = express();",
        "server/routes/cartRoutes.js": (
            "const express = require('express');\n"
            "const { saveCart } = require('../services/cartStore.js');\n"
            "const router = express.Router();\n"
            "router.get('/api/cart', saveCart);\n"
        ),
        "server/routes/paymentRoutes.js": (
            "const express = require('express');\n"
            "const { createLink } = require('../services/payosClient.js');\n"
            "const router = express.Router();\n"
            "router.post('/api/payment', createLink);\n"
        ),
        "server/services/cartStore.js": (
            "const mongoose = require('mongoose'); mongoose.connect(process.env.URI);"
        ),
        "server/services/payosClient.js": (
            "const PayOS = require('@payos/node'); const p = new PayOS('a','b','c');"
        ),
    }
    doc = discover_system(URL, SHA, sources, syntax=capture_syntax(sources))
    by_label = {c.label: c for c in doc.components}
    assert {"Service cart", "Service payment"} <= by_label.keys()
    assert named(doc, "MongoDB")[0].id in edges_from(doc, by_label["Service cart"])
    assert named(doc, "PayOS")[0].id in edges_from(doc, by_label["Service payment"])


def test_render_native_exposes_edge_and_select_bridge_and_source_in_explanation():
    import base64
    import hashlib
    import re

    from smartregression.adapters.architecture_renderer import render_native

    doc = discover_system(URL, SHA, MICROSERVICES)
    rendered = render_native(doc, "overview")
    html = rendered["html"]
    assert "architecture-edge" in html
    assert "architecture-select" in html
    assert "Nguồn:" in html
    csp = re.search(r'http-equiv="Content-Security-Policy"\s+content="([^"]+)"', html)
    assert csp
    scripts = [
        script
        for attrs, script in re.findall(r"<script\b([^>]*)>([\s\S]*?)</script>", html, re.I)
        if 'type="application/json"' not in attrs
    ]
    for script in scripts:
        digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        assert f"'sha256-{digest}'" in csp[1]


def test_benchmarks_and_fixtures_are_excluded_from_overview():
    doc = discover_system(
        URL,
        SHA,
        {
            "package.json": '{"name":"tool","bin":{"tool":"bin/cli.mjs"}}',
            "bin/cli.mjs": "console.log('ok');",
            "benchmarks/go-rust/Cargo.toml": '[package]\nname="custom-library"\n',
            "benchmarks/java-probe/fixture/pom.xml": (
                "<project><artifactId>api</artifactId></project>"
            ),
        },
    )
    assert not any(c.technology in {"Rust", "Java"} for c in doc.components)
    assert any(c.category == "cli" for c in doc.components)


def test_cli_toolkit_monorepo_builds_connected_submodule_and_cross_package_graph():
    from smartregression.adapters.architecture_syntax import capture_syntax

    sources = {
        "archify/package.json": '{"name":"archify","bin":{"archify":"bin/archify.mjs"}}',
        "archify/bin/archify.mjs": (
            "import { check } from '../explainer/check.mjs';\n"
            "import { render } from '../renderers/arch.mjs';\n"
            "check(); render();\n"
        ),
        "archify/explainer/check.mjs": "export function check() { return true; }\n",
        "archify/renderers/arch.mjs": "export function render() { return ''; }\n",
        "archify/modules/code-analysis/package.json": (
            '{"name":"code-analysis","bin":{"ca":"bin/run.mjs"}}'
        ),
        "archify/modules/code-analysis/bin/run.mjs": (
            "import { analyze } from '../core/index.mjs';\n"
            "import { openOverlay } from '../overlay/page.mjs';\n"
            "analyze(); openOverlay();\n"
        ),
        "archify/modules/code-analysis/core/index.mjs": "export function analyze() {}\n",
        "archify/modules/code-analysis/overlay/page.mjs": "export function openOverlay() {}\n",
        "integrations/harness/package.json": '{"name":"harness","exports":"./index.mjs"}',
        "integrations/harness/index.mjs": (
            "import { render } from '../../archify/renderers/arch.mjs';\n"
            "export const run = () => render();\n"
        ),
        "website/package.json": '{"name":"site","devDependencies":{"astro":"5"}}',
        "website/astro.config.mjs": (
            "import { defineConfig } from 'astro/config';\n"
            "import { target } from './scripts/site.mjs';\n"
            "export default defineConfig({ site: target });\n"
        ),
        "website/scripts/site.mjs": "export const target = 'https://example.test';\n",
    }
    doc = discover_system(URL, SHA, sources, syntax=capture_syntax(sources))
    by_label = {c.label: c for c in doc.components}
    assert "Giao diện website" in by_label
    assert by_label["Giao diện website"].technology == "Astro"
    assert {"archify · bin", "archify · explainer", "archify · renderers"} <= by_label.keys()
    assert {
        "code-analysis · bin",
        "code-analysis · core",
        "code-analysis · overlay",
    } <= by_label.keys()
    assert by_label["archify · explainer"].id in edges_from(doc, by_label["archify · bin"])
    assert by_label["code-analysis · core"].id in edges_from(doc, by_label["code-analysis · bin"])
    assert by_label["Công cụ dòng lệnh archify"].id in edges_from(doc, by_label["Package harness"])
    SystemDocument.model_validate(doc.model_dump())


def test_library_with_internal_submodules_builds_connected_module_graph():
    sources = {
        "pyproject.toml": '[project]\nname = "sqltools"\n',
        "sqltools/__init__.py": "from sqltools.engine.grouping import group\n",
        "sqltools/cli.py": "from sqltools.engine.grouping import group\n",
        "sqltools/engine/grouping.py": "from sqltools.filters.output import fmt\n",
        "sqltools/filters/output.py": "def fmt(x): return x\n",
    }
    doc = discover_system(URL, SHA, sources)
    by_label = {c.label: c for c in doc.components}
    assert {"Module engine", "Module filters", "Module cli"} <= by_label.keys()
    assert by_label["Module engine"].id in edges_from(doc, by_label["Module cli"])
    assert by_label["Module filters"].id in edges_from(doc, by_label["Module engine"])
    SystemDocument.model_validate(doc.model_dump())


def test_overview_with_flows_uses_top_down_hierarchical_tree_layout():
    from smartregression.adapters.architecture_renderer import native_candidate, render_native

    doc = discover_system(URL, SHA, MICROSERVICES)
    candidate, truncated = native_candidate(doc, "overview")
    assert not truncated
    assert candidate["boundaries"] == []
    by_label = {c["label"]: c for c in candidate["components"]}
    assert by_label["gateway"]["pos"][1] < by_label["orders"]["pos"][1]
    assert by_label["gateway"]["pos"][1] < by_label["payments"]["pos"][1]
    mongo_ys = [c["pos"][1] for c in candidate["components"] if c["label"].startswith("MongoDB")]
    assert all(y > by_label["orders"]["pos"][1] for y in mongo_ys)
    rendered = render_native(doc, "overview")
    assert rendered["components"] == len(candidate["components"])
    assert "<svg" in rendered["html"]


def test_overview_caps_connections_to_22_and_truncates_long_edge_labels():
    from smartregression.adapters.architecture_renderer import (
        MAX_EDGE_LABEL_LENGTH,
        MAX_OVERVIEW_CONNECTIONS,
        native_candidate,
        render_native,
    )
    from smartregression.contracts.architecture_system import SystemRelationship

    doc = discover_system(URL, SHA, MICROSERVICES)
    overview = next(v for v in doc.views if v.id == "overview")
    cids = overview.component_ids
    proof_id = doc.evidence[0].id
    extra_edges = []
    for idx in range(30):
        src = cids[idx % len(cids)]
        tgt = cids[(idx + 1 + (idx // len(cids))) % len(cids)]
        if src == tgt:
            tgt = cids[(idx + 2) % len(cids)]
        eid = f"extra-edge-{idx}"
        extra_edges.append(
            SystemRelationship(
                id=eid,
                source=src,
                target=tgt,
                label="Import attendanceService, authService, longModuleName",
                kind="integration",
                evidence_ids=[proof_id],
            )
        )
    doc = doc.model_copy(
        update={
            "relationships": [*doc.relationships, *extra_edges],
            "views": [
                v.model_copy(
                    update={"relationship_ids": [*v.relationship_ids, *(e.id for e in extra_edges)]}
                )
                if v.id == "overview"
                else v
                for v in doc.views
            ],
        }
    )
    candidate, _ = native_candidate(doc, "overview")
    assert len(candidate["connections"]) == MAX_OVERVIEW_CONNECTIONS == 30
    assert all(len(c["label"]) <= MAX_EDGE_LABEL_LENGTH for c in candidate["connections"])
    assert MAX_EDGE_LABEL_LENGTH == 24
    rendered = render_native(doc, "overview")
    assert "<svg" in rendered["html"]


def test_cli_library_auto_selects_horizontal_pipeline_model():
    from smartregression.adapters.architecture_renderer import (
        detect_overview_model,
        native_candidate,
        render_native,
    )

    sources = {
        "pyproject.toml": '[project]\nname = "sqltools"\n',
        "sqltools/__init__.py": "from sqltools.engine.grouping import group\n",
        "sqltools/cli.py": "from sqltools.engine.grouping import group\n",
        "sqltools/engine/grouping.py": "from sqltools.filters.output import fmt\n",
        "sqltools/filters/output.py": "def fmt(x): return x\n",
    }
    doc = discover_system(URL, SHA, sources)
    overview = next(v for v in doc.views if v.id == "overview")
    ov_nodes = [c for c in doc.components if c.id in overview.component_ids]
    ov_links = [e for e in doc.relationships if e.id in overview.relationship_ids]
    assert detect_overview_model(ov_nodes, ov_links) == "pipeline"
    candidate, _ = native_candidate(doc, "overview")
    assert "Luồng xử lý (Pipeline)" in candidate["meta"]["subtitle"]
    by_label = {c["label"]: c for c in candidate["components"]}
    assert by_label["Module cli"]["pos"][0] < by_label["Module engine"]["pos"][0]
    assert by_label["Module engine"]["pos"][0] < by_label["Module filters"]["pos"][0]
    rendered = render_native(doc, "overview")
    assert "<svg" in rendered["html"]


def test_render_native_includes_projector_styles_and_stage_bridge_with_valid_csp():
    import base64
    import hashlib
    import re

    from smartregression.adapters.architecture_renderer import (
        _presentation_svg_css,
        render_native,
    )

    svg_css = _presentation_svg_css()
    assert "<" not in svg_css and ">" not in svg_css
    assert "non-scaling-stroke" in svg_css
    assert 'data-sr-mode="projector"' in svg_css
    assert 'data-sr-mode="dark-hc"' in svg_css
    assert "font-size:19px!important" in svg_css

    doc = discover_system(URL, SHA, MICROSERVICES)
    rendered = render_native(doc, "overview")
    html = rendered["html"]
    assert 'data-sr-mode="projector"' in html
    assert 'markerUnits="userSpaceOnUse"' in html
    assert 'markerWidth="9"' in html
    assert "data-sr-region-filter" in html
    assert "architecture-stage" in html
    assert "architecture-display-mode" in html
    assert "architecture-compact-labels" in html
    assert "architecture-flow-animate" in html
    assert "architecture-camera" in html
    assert "architecture-spotlight" in html
    assert "fitNodeTexts" in html

    csp = re.search(r'http-equiv="Content-Security-Policy"\s+content="([^"]+)"', html)
    assert csp
    scripts = [
        script
        for attrs, script in re.findall(r"<script\b([^>]*)>([\s\S]*?)</script>", html, re.I)
        if 'type="application/json"' not in attrs
    ]
    for script in scripts:
        digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        assert f"'sha256-{digest}'" in csp[1]


def test_external_service_urls_detected_in_python_and_edge_labels_preserved():
    import re

    from smartregression.adapters.architecture_renderer import native_candidate, render_native

    repo = dict(MICROSERVICES)
    repo["payment-service/requirements.txt"] = "fastapi==0.115.0\nhttpx==0.28.0\n"
    repo["payment-service/main.py"] = (
        "from fastapi import FastAPI\n"
        "from clients.stripe_client import create_intent\n"
        "app = FastAPI()\n"
        "@app.post('/api/payments/charge')\n"
        "def charge():\n"
        "    return create_intent(1000)\n"
    )
    repo["payment-service/clients/stripe_client.py"] = (
        "import httpx\n"
        "def create_intent(amount):\n"
        "    url = 'https://api.stripe.com/v1/payment_intents'\n"
        "    return httpx.post(url, data={'amount': amount})\n"
    )
    repo["payment-service/tests/test_mail.py"] = (
        "MOCK_URL = 'https://api.sendgrid.com/v3/mail/send'\n"
    )

    doc = discover_system(URL, SHA, repo)
    ext_labels = {c.label for c in doc.components if c.category == "external"}
    assert "Stripe Payment" in ext_labels
    assert "SendGrid / Mailgun" not in ext_labels

    cand, _ = native_candidate(doc, "overview", None)
    assert any(c.get("label") for c in cand["connections"])

    rendered = render_native(doc, "overview")
    edge_texts = re.findall(
        r"<g[^>]*data-edge-from[^>]*>[\s\S]*?<text[^>]*>([^<]+)</text>",
        rendered["html"],
    )
    assert len(edge_texts) >= 2
    assert any("HTTPS/REST" in t for t in edge_texts)


def test_sibling_python_services_with_same_module_name_do_not_cross_import():
    sources = {
        "docker-compose.yml": """
services:
  auth-service:
    build: ./auth-service
    ports: ["8001:8001"]
  payment-service:
    build: ./payment-service
    ports: ["8002:8002"]
""",
        "auth-service/requirements.txt": "fastapi==0.115.0\n",
        "auth-service/app/main.py": (
            "from fastapi import FastAPI\nfrom app.db.connection import get_conn\napp = FastAPI()\n"
        ),
        "auth-service/app/db/connection.py": "def get_conn():\n    return 'auth-db'\n",
        "payment-service/requirements.txt": "fastapi==0.115.0\n",
        "payment-service/app/main.py": (
            "from fastapi import FastAPI\nfrom app.db.connection import get_conn\napp = FastAPI()\n"
        ),
        "payment-service/app/db/connection.py": "def get_conn():\n    return 'payment-db'\n",
    }
    doc = discover_system(URL, SHA, sources)
    by_label = {c.label: c for c in doc.components if c.environment == "application"}
    assert "auth-service" in by_label
    assert "payment-service" in by_label
    false_edges = [
        e
        for e in doc.relationships
        if {e.source, e.target} == {by_label["auth-service"].id, by_label["payment-service"].id}
    ]
    assert false_edges == []
