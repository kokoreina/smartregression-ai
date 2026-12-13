"""Regression tests for architecture performance, deduping, external services, and CSP framing."""

from __future__ import annotations

import hashlib
import io
import zipfile
from pathlib import Path
from types import SimpleNamespace

from smartregression.adapters.architecture_renderer import (
    _format_protocol_label,
    _short_edge_label,
    render_native,
)
from smartregression.adapters.github_repository import GithubRepository
from smartregression.contracts.repository import RepositoryTree
from smartregression.core.architecture_system import discover_system

URL = "https://github.com/example/retail-microservices"
SHA = "a" * 40


def _blob_oid(content: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()


def test_prepare_web_batch_prefetches_more_than_250_files_from_single_zip(tmp_path: Path):
    """Repos with >250 files (e.g. 300 files) must be prefetched in 1 ZIP archive, not 300 GETs."""
    file_map = {f"src/svc/file_{i}.py": f"value = {i}\n".encode() for i in range(300)}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path, raw in file_map.items():
            zf.writestr(f"retail-microservices-{SHA}/{path}", raw)
    archive_bytes = buf.getvalue()

    entries = [
        dict(path="src", kind="directory", size=None, blob_sha="c" * 40, git_mode="040000"),
        dict(path="src/svc", kind="directory", size=None, blob_sha="d" * 40, git_mode="040000"),
        *[
            dict(
                path=path,
                kind="file",
                size=len(raw),
                blob_sha=_blob_oid(raw),
                git_mode="100644",
            )
            for path, raw in file_map.items()
        ],
    ]
    tree = RepositoryTree(repository_url=URL, commit=SHA, tree_sha="b" * 40, entries=entries)

    repo = GithubRepository(URL, tmp_path, client=None)  # type: ignore[arg-type]
    repo._verified_public = True
    archive_calls: list[str] = []

    def fake_get(path: str, *, archive: bool = False, etag=None, allow_304=False):
        assert archive is True
        archive_calls.append(path)
        return archive_bytes

    repo._get = fake_get  # type: ignore[method-assign]
    repo.prepare_web_batch(SHA, tree)

    assert len(archive_calls) == 1
    assert SHA in repo._prefetched_shas
    assert len(repo._blobs) == 300


def test_dedupes_nested_src_services_keeps_english_names_and_hides_e2e_noise():
    """Nested src/<svc>/ Spring services merge with Compose services without Vietnamese prefix."""
    sources = {
        "docker-compose.yml": """
services:
  ui:
    build: ./src/ui
    environment:
      - ENDPOINTS_CATALOG=http://catalog:8080
      - ENDPOINTS_CARTS=http://cart:8080
      - ENDPOINTS_ORDERS=http://orders:8080
  cart:
    build: ./src/cart
    depends_on:
      - carts-db
  orders:
    build: ./src/orders
    depends_on:
      - orders-db
  catalog:
    build: ./src/catalog
  carts-db:
    image: amazon/dynamodb-local:latest
  orders-db:
    image: postgres:16
""",
        "src/cart/pom.xml": "<project><artifactId>cart</artifactId></project>",
        "src/cart/src/main/java/CartApp.java": (
            "@SpringBootApplication\npublic class CartApp {}\n"
        ),
        "src/orders/pom.xml": "<project><artifactId>orders</artifactId></project>",
        "src/orders/src/main/java/OrdersApp.java": (
            "@SpringBootApplication\n"
            "public class OrdersApp {\n"
            '  String gateway = "https://api.stripe.com/v1/charges";\n'
            "}\n"
        ),
        "src/ui/pom.xml": "<project><artifactId>ui</artifactId></project>",
        "src/ui/src/main/java/UiApp.java": "@SpringBootApplication\npublic class UiApp {}\n",
        "src/catalog/go.mod": "module catalog\ngo 1.22\n",
        "src/e2e/package.json": '{"name": "e2e", "main": "index.js"}',
        "src/e2e/index.js": "export const run = () => true;\n",
    }

    doc = discover_system(URL, SHA, sources)
    labels = [c.label for c in doc.components if c.environment == "application"]
    lower_labels = [lbl.casefold() for lbl in labels]

    assert not any(lbl.startswith("dịch vụ ") for lbl in lower_labels), labels
    assert lower_labels.count("cart") == 1, labels
    assert lower_labels.count("orders") == 1, labels
    assert lower_labels.count("ui") == 1, labels
    assert not any("e2e" in lbl for lbl in lower_labels), labels
    assert any("stripe" in lbl for lbl in lower_labels), labels


def test_protocol_label_formatting_and_interactive_bridge_hooks():
    assert _format_protocol_label("HTTP Proxy") == "HTTP/proxy"
    assert _format_protocol_label("HTTP/REST") == "HTTP/REST"
    assert _format_protocol_label("Async AMQP (Producer)") == "AMQP · Pub"
    assert _format_protocol_label("PostgreSQL") == "SQL"
    assert _format_protocol_label("Redis Cache") == "Redis"

    edge = SimpleNamespace(
        label="Gọi dịch vụ",
        protocol="HTTP Proxy",
        kind="request",
        assessment="observed",
    )
    assert _short_edge_label(edge) == "HTTP/proxy"

    doc = discover_system(
        URL,
        SHA,
        {
            "docker-compose.yml": """
services:
  gateway:
    image: nginx:alpine
    depends_on:
      - orders
  orders:
    build: ./orders
    depends_on:
      - orders-db
  orders-db:
    image: postgres:16
""",
            "orders/app.py": "from fastapi import FastAPI\napp = FastAPI()\n",
        },
    )
    rendered = render_native(doc, "overview")
    assert "mouseover" in rendered["html"]
    assert "neighborhoodOf" in rendered["html"]
    assert "architecture-node" in rendered["html"]
    assert 'http-equiv="Content-Security-Policy"' in rendered["html"]


def test_render_frame_endpoint_allows_same_origin_iframe_and_preserves_sha256_csp():
    """Same-origin iframe gets SHA-256 CSP + SAMEORIGIN; direct tab & cross-site stay 403."""
    from types import SimpleNamespace as NS
    from uuid import uuid4

    from fastapi.testclient import TestClient

    from smartregression.api.main import create_app

    project_id = str(uuid4())
    sample_html = (
        "<!doctype html><html><head>"
        '<meta http-equiv="Content-Security-Policy" '
        "content=\"default-src 'none'; script-src 'sha256-abc123='\">"
        "</head><body><svg></svg></body></html>"
    )
    fake_arch = NS(render=lambda *args, **kwargs: {"html": sample_html, "nonce": "n1"})
    fake_user = NS(id="user-1")
    fake_auth = NS(
        session_user=lambda token: fake_user,
    )
    fake_settings = NS(session_cookie_name="sr_session")
    fake_projects = NS(
        get=lambda user_id, pid: NS(id=pid, owner_id=user_id, visibility="private"),
    )
    app = create_app(
        auth_service=fake_auth,
        auth_settings=fake_settings,
        project_service=fake_projects,
        system_architecture_service=fake_arch,
        mode="product",
    )

    from smartregression.api.routes import architecture_system as arch_route

    app.dependency_overrides[arch_route.project_access] = lambda: NS(
        owner_id="user-1", project_id=project_id, role="owner"
    )
    client = TestClient(app)
    base = f"/api/v1/projects/{project_id}/architecture/system/render/frame"
    url = f"{base}?commit={SHA}&view=overview"

    # 1. Same-origin iframe succeeds with Archify SHA-256 CSP + X-Frame-Options: SAMEORIGIN
    res = client.get(
        url,
        headers={
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Dest": "iframe",
        },
    )
    assert res.status_code == 200, res.text
    assert res.headers["x-frame-options"] == "SAMEORIGIN"
    assert "'sha256-abc123='" in res.headers["content-security-policy"]
    assert "frame-ancestors 'self'" in res.headers["content-security-policy"]

    # 2. Direct top-level browser tab navigation is still blocked
    blocked_doc = client.get(
        url,
        headers={
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Dest": "document",
        },
    )
    assert blocked_doc.status_code == 403
    assert blocked_doc.json()["code"] == "direct_api_navigation_blocked"

    # 3. Cross-site iframe is still blocked
    blocked_cross = client.get(
        url,
        headers={
            "Sec-Fetch-Site": "cross-site",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Dest": "iframe",
        },
    )
    assert blocked_cross.status_code == 403
    assert blocked_cross.json()["code"] == "invalid_origin"

    # 4. Excluded from OpenAPI schema so producer-consumer contract has zero drift
    frame_path = "/api/v1/projects/{project_id}/architecture/system/render/frame"
    assert frame_path not in app.openapi()["paths"]


def test_detect_client_platform_web_mobile_and_both():
    from smartregression.core.architecture_system import detect_client_platform

    kind_w, tech_w, _ = detect_client_platform(
        {"web/package.json": '{"dependencies": {"react": "^19.0.0"}}'}, {}
    )
    assert kind_w == "web"
    assert "React" in tech_w

    kind_m, tech_m, _ = detect_client_platform(
        {"mobile/pubspec.yaml": "name: shop\nflutter:\n  uses-material-design: true\n"}, {}
    )
    assert kind_m == "mobile"
    assert "Flutter" in tech_m

    kind_b, tech_b, _ = detect_client_platform(
        {
            "web/package.json": '{"dependencies": {"next": "^15.0.0"}}',
            "mobile/package.json": '{"dependencies": {"react-native": "0.76.0"}}',
        },
        {},
    )
    assert kind_b == "web_mobile"
    assert tech_b == "Web & Mobile App"


def test_microservice_gate_rejects_monolith_and_accepts_microservices():
    from smartregression.core.architecture_system import is_microservice_project

    monolith_doc = discover_system(
        URL,
        SHA,
        {
            "frontend/package.json": '{"dependencies": {"react": "^19.0.0"}}',
            "frontend/src/App.tsx": 'export const App = () => fetch("/api/items");\n',
            "backend/pyproject.toml": '[project]\nname = "mono"\ndependencies = ["fastapi"]\n',
            "backend/app.py": "from fastapi import FastAPI\napp = FastAPI()\n",
        },
    )
    assert is_microservice_project(monolith_doc) is False

    # Modular monolith with migrate & repository-sync sidecars (SmartRegression AI style)
    monolith_with_sidecars = discover_system(
        URL,
        SHA,
        {
            "deploy/local/compose.yaml": """
services:
  postgres:
    image: postgres:16
  migrate:
    build: ../../backend
    command: alembic upgrade head
  backend:
    build: ../../backend
    depends_on: [postgres, migrate]
  repository-sync:
    build: ../../backend
    depends_on: [postgres]
""",
            "frontend/package.json": '{"dependencies": {"react": "^19.0.0"}}',
            "backend/pyproject.toml": '[project]\nname = "backend"\ndependencies = ["fastapi"]\n',
        },
    )
    assert is_microservice_project(monolith_with_sidecars) is False

    # Modular monolith + 1 AI runtime + Celery worker (MathVisionKid style)
    monolith_with_ai_worker = discover_system(
        URL,
        SHA,
        {
            "infra/docker/docker-compose.yml": """
services:
  postgres:
    image: postgres:16
  redis:
    image: redis:7
  backend:
    build: ../../backend/business-api
    depends_on: [postgres, redis]
  ai-service:
    build: ../../ai/runtime
    depends_on: [redis]
  celery-worker:
    build: ../../ai/runtime
    command: celery -A app.jobs worker
    depends_on: [redis]
""",
            "ai/runtime/pyproject.toml": (
                '[project]\nname = "ai-service"\ndependencies = ["fastapi", "celery"]\n'
            ),
            "apps/portal-web/package.json": '{"dependencies": {"react": "^19.0.0"}}',
        },
    )
    assert is_microservice_project(monolith_with_ai_worker) is False

    ms_doc = discover_system(
        URL,
        SHA,
        {
            "docker-compose.yml": """
services:
  ui:
    build: ./src/ui
    depends_on: [cart, orders, catalog]
  cart:
    build: ./src/cart
    depends_on: [carts-db]
  orders:
    build: ./src/orders
    depends_on: [orders-db, rabbitmq]
  catalog:
    build: ./src/catalog
    depends_on: [catalog-db]
  carts-db:
    image: amazon/dynamodb-local:latest
  orders-db:
    image: postgres:16
  catalog-db:
    image: mariadb:11
  rabbitmq:
    image: rabbitmq:3
""",
            "src/ui/pom.xml": "<project><artifactId>ui</artifactId></project>",
            "src/ui/src/main/resources/templates/index.html": "<html></html>",
            "src/cart/pom.xml": "<project><artifactId>cart</artifactId></project>",
            "src/orders/pom.xml": "<project><artifactId>orders</artifactId></project>",
            "src/catalog/go.mod": "module catalog\ngo 1.22\n",
            "infra/main.tf": 'resource "aws_lb" "main" {}',
        },
    )
    assert is_microservice_project(ms_doc) is True


def test_layered_horizontal_layout_and_relabelled_svg_legend():
    from smartregression.adapters.architecture_renderer import native_candidate

    ms_doc = discover_system(
        URL,
        SHA,
        {
            "docker-compose.yml": """
services:
  ui:
    build: ./src/ui
    depends_on: [cart, orders, catalog]
  cart:
    build: ./src/cart
    depends_on: [carts-db]
  orders:
    build: ./src/orders
    depends_on: [orders-db, rabbitmq]
  catalog:
    build: ./src/catalog
    depends_on: [catalog-db]
  carts-db:
    image: amazon/dynamodb-local:latest
  orders-db:
    image: postgres:16
  catalog-db:
    image: mariadb:11
  rabbitmq:
    image: rabbitmq:3
""",
            "src/ui/pom.xml": "<project><artifactId>ui</artifactId></project>",
            "src/ui/src/main/resources/templates/index.html": "<html></html>",
            "src/cart/pom.xml": "<project><artifactId>cart</artifactId></project>",
            "src/orders/pom.xml": "<project><artifactId>orders</artifactId></project>",
            "src/catalog/go.mod": "module catalog\ngo 1.22\n",
        },
    )
    cand, _ = native_candidate(ms_doc, "overview")
    by_label = {c["label"]: c["pos"] for c in cand["components"]}

    assert "Client App" in by_label, by_label
    # Client App is strictly on top (smallest y)
    assert by_label["Client App"][1] < by_label["ui"][1]
    assert by_label["ui"][1] < by_label["cart"][1]
    # Core microservices sit horizontally on the SAME row!
    assert by_label["cart"][1] == by_label["orders"][1] == by_label["catalog"][1]
    # Databases & Queue sit strictly BELOW services!
    assert by_label["orders"][1] < by_label["orders-db"][1]
    assert by_label["orders-db"][1] == by_label["carts-db"][1] == by_label["rabbitmq"][1]

    rendered = render_native(ms_doc, "overview")
    html = rendered["html"]
    assert ">Client App</text>" in html
    assert ">Service</text>" in html
    assert ">Frontend</text>" not in html
    assert ">Backend</text>" not in html
    assert "architecture-ready" in html


def test_shared_broker_external_mocks_no_jwt_clutter_and_accurate_c4_parenting():
    from smartregression.adapters.architecture_renderer import native_candidate

    files = {
        "docker-compose.yml": """
services:
  web-client:
    build: ./web-client
  nginx-load-balancer:
    image: nginx:alpine
    depends_on: [api-gateway, web-client]
  api-gateway:
    build: ./services/api-gateway
    depends_on: [user-service, course-service, payment-service]
    environment:
      USER_SERVICE_URL: http://user-service:3001
      COURSE_SERVICE_URL: http://course-service:3002
      PAYMENT_SERVICE_URL: http://payment-service:3003
  user-service:
    build: ./services/user-service
    depends_on: [user-db-mysql, rabbitmq]
  course-service:
    build: ./services/course-service
    depends_on: [course-db-mysql, rabbitmq, external-ai-chatbot-mock]
  payment-service:
    build: ./services/payment-service
    depends_on: [payment-db-mysql, rabbitmq]
  external-ai-chatbot-mock:
    build: ./external/external-ai-chatbot-mock
  external-payment-gateway-mock:
    image: nginx:alpine
  user-db-mysql:
    image: mysql:8
  course-db-mysql:
    image: mysql:8
  payment-db-mysql:
    image: mysql:8
  rabbitmq:
    image: rabbitmq:3-management
""",
        "web-client/package.json": '{"name": "web-client", "dependencies": {"react": "^18.0.0"}}',
        "web-client/src/App.jsx": (
            'import React from "react";\n'
            'import { createRoot } from "react-dom/client";\n'
            'import { api } from "./config/api";\n'
            'export default function App() { return React.createElement("main", null, api); }\n'
            'createRoot(document.getElementById("root")).render(React.createElement(App));\n'
        ),
        "web-client/src/config/api.js": 'export const api = "/api/v1";\n',
        "services/api-gateway/package.json": (
            '{"name": "api-gateway", "dependencies": {"express": "^4.18.0", "jsonwebtoken": "^9"}}'
        ),
        "services/api-gateway/src/index.js": (
            'const express = require("express");\n'
            'const jwt = require("jsonwebtoken");\n'
            "const app = express();\n"
            'app.get("/health", (_, res) => res.json({ ok: Boolean(jwt) }));\n'
        ),
        "services/user-service/package.json": (
            '{"name": "user-service", "dependencies": '
            '{"express": "^4.18.0", "amqplib": "^0.10.0", "jsonwebtoken": "^9"}}'
        ),
        "services/user-service/src/server.js": (
            'const express = require("express");\n'
            'const amqp = require("amqplib");\n'
            'const jwt = require("jsonwebtoken");\n'
            "const app = express();\n"
            'async function pub() { const c = await amqp.connect("amqp://rabbitmq"); return c; }\n'
            "module.exports = { app, pub, jwt };\n"
        ),
        "services/course-service/package.json": (
            '{"name": "course-service", "dependencies": {"express": "^4.18.0", "amqplib": "^0.10"}}'
        ),
        "services/course-service/src/server.js": (
            'const express = require("express");\n'
            'const amqp = require("amqplib");\n'
            'const { handler } = require("./routes");\n'
            "const app = express();\n"
            'async function pub() { return amqp.connect("amqp://rabbitmq"); }\n'
            'app.get("/ai", handler);\n'
            "module.exports = { app, pub };\n"
        ),
        "services/course-service/src/routes.js": (
            'async function handler() { return fetch("http://external-ai-chatbot-mock:4000"); }\n'
            "module.exports = { handler };\n"
        ),
        "services/payment-service/package.json": (
            '{"name": "payment-service", "dependencies": '
            '{"express": "^4.18.0", "amqplib": "^0.10.0"}}'
        ),
        "services/payment-service/src/server.js": (
            'const express = require("express");\n'
            'const amqp = require("amqplib");\n'
            "const app = express();\n"
            'async function pub() { return amqp.connect("amqp://rabbitmq"); }\n'
            "module.exports = { app, pub };\n"
        ),
        "external/external-ai-chatbot-mock/package.json": (
            '{"name": "external-ai-chatbot-mock", "dependencies": {"express": "^4.18.0"}}'
        ),
        "external/external-ai-chatbot-mock/index.js": (
            'const express = require("express");\nconst app = express();\nmodule.exports = app;\n'
        ),
    }

    doc = discover_system(URL, SHA, files)
    cand, _ = native_candidate(doc, "overview")
    by_label = {c["label"]: c for c in cand["components"]}
    id_to_label = {c["id"]: c["label"] for c in cand["components"]}
    edges = {
        (id_to_label[e["from"]], id_to_label[e["to"]]): e["label"] for e in cand["connections"]
    }

    # 1. Single shared RabbitMQ node (not 3 duplicate RabbitMQ boxes)
    rabbit_nodes = [c for c in cand["components"] if "rabbit" in c["label"].lower()]
    assert len(rabbit_nodes) == 1, rabbit_nodes

    # 2. No JWT middleware clutter on multi-service overview
    assert not any("jwt" in c["label"].lower() for c in cand["components"])

    # 3. External mocks are classified as external, NOT inbound edge
    assert by_label["external-ai-chatbot-mock"]["type"] == "external"
    assert ("web-client", "external-payment-gateway-mock") not in edges

    # 4. Clean layered flow: web-client -> nginx-load-balancer -> api-gateway -> domain services
    assert ("web-client", "nginx-load-balancer") in edges
    assert ("nginx-load-balancer", "api-gateway") in edges
    assert ("api-gateway", "user-service") in edges
    assert ("api-gateway", "course-service") in edges
    assert ("api-gateway", "payment-service") in edges
    # No spurious bypass edge from nginx directly to domain services
    assert ("nginx-load-balancer", "user-service") not in edges
    assert ("nginx-load-balancer", "course-service") not in edges
    # No spurious folded-module Import edges between web-client / course-service and api-gateway
    assert ("web-client", "api-gateway") not in edges
    assert ("course-service", "api-gateway") not in edges

    # 5. Native SVG renders ALL edges with protocol labels intact
    rendered = render_native(doc, "overview")
    html = rendered["html"]
    assert "HTTP/REST" in html
    assert "SQL" in html
    assert "AMQP" in html
