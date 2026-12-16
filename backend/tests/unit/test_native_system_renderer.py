"""Run the pinned renderer: trusted scripts, escaped labels and baked group colors."""

import re

from smartregression.adapters.architecture_renderer import render_native
from smartregression.core.architecture_system import discover_system


def test_native_viewer_escapes_hostile_labels_without_granting_new_scripts():
    doc = discover_system(
        "https://github.com/fixture/system",
        "a" * 40,
        {
            "package.json": '{"dependencies":{"express":"1"}}',
            "app.js": "express();",
        },
    )
    doc.components[0].label = "</script><script>alert(1)</script>"
    doc.components[0].role = '<img src="https://evil.invalid" onerror="alert(1)">'
    rendered = render_native(doc)
    html = rendered["html"]
    assert rendered["components"] == 1
    assert "<script>alert(1)</script>" not in html
    assert '<img src="https://evil.invalid"' not in html
    assert html.count('http-equiv="Content-Security-Policy"') == 1
    assert "connect-src 'none'" in html
    assert len(re.findall(r"<script\s*>", html)) == 3
    assert '<html lang="vi"' in html
    assert "Xuất sơ đồ" in html
    svg = html[html.index("<svg") : html.index("</svg>")]
    assert "#10b981" in svg and "data-composition-frame" in svg
    assert "architecture-fullscreen" in html
    assert "#btn-present" in html
    assert "#btn-theme" in html
    assert "document.body.dataset.theme=" not in html


def test_native_group_view_preserves_edge_labels_on_dense_backend_graph():
    from smartregression.contracts.architecture_system import (
        SystemComponent,
        SystemCoverage,
        SystemDocument,
        SystemGroup,
        SystemRelationship,
        SystemView,
    )
    from smartregression.contracts.explorer import GraphEvidence

    sha = "a" * 40
    ev = GraphEvidence(
        id="ev-1",
        commit=sha,
        path="docker-compose.yml",
        line_start=1,
        line_end=10,
    )
    backend_names = [
        "config",
        "registry",
        "auth-service",
        "account-service",
        "statistics-service",
        "notification-service",
        "gateway",
        "monitoring",
    ]
    components = [
        SystemComponent(
            id=f"svc-{name}",
            label=name,
            category="backend",
            group_id="grp-backend",
            technology="Java · Spring Boot",
            role=f"Service {name}",
            basis="source",
            assessment="observed",
            evidence_ids=["ev-1"],
        )
        for name in backend_names
    ] + [
        SystemComponent(
            id="db-mongo",
            label="mongodb",
            category="database",
            group_id="grp-db",
            technology="MongoDB",
            role="Primary database",
            basis="configuration",
            assessment="observed",
            evidence_ids=["ev-1"],
        )
    ]
    raw_edges = [
        ("svc-auth-service", "svc-config", "HTTP/REST → config", "request"),
        ("svc-config", "svc-auth-service", "HTTP/REST → auth-service", "request"),
        ("svc-config", "svc-registry", "HTTP/REST → registry", "request"),
        ("svc-registry", "svc-config", "HTTP/REST → config", "request"),
        ("svc-account-service", "svc-config", "HTTP/REST → config", "request"),
        ("svc-statistics-service", "svc-config", "HTTP/REST → config", "request"),
        ("svc-notification-service", "svc-config", "HTTP/REST → config", "request"),
        ("svc-gateway", "svc-registry", "HTTP/REST → registry", "request"),
        ("svc-account-service", "db-mongo", "DB · mongodb", "storage"),
        ("svc-auth-service", "db-mongo", "DB · mongodb", "storage"),
        ("svc-statistics-service", "db-mongo", "DB · mongodb", "storage"),
        ("svc-monitoring", "svc-config", "Config · spring", "configuration"),
    ]
    relationships = [
        SystemRelationship(
            id=f"rel-{i}",
            source=src,
            target=dst,
            label=lbl,
            kind=kind,
            assessment="observed",
            evidence_ids=["ev-1"],
        )
        for i, (src, dst, lbl, kind) in enumerate(raw_edges)
    ]
    doc = SystemDocument(
        repository_url="https://github.com/fixture/piggymetrics",
        commit=sha,
        title="Kiến trúc tổng thể dự án",
        introduction="Microservices fixture",
        components=components,
        relationships=relationships,
        groups=[
            SystemGroup(
                id="grp-backend",
                label="Xử lý yêu cầu · Backend",
                category="backend",
                component_ids=[f"svc-{name}" for name in backend_names],
            ),
            SystemGroup(
                id="grp-db",
                label="Dữ liệu · Database",
                category="database",
                component_ids=["db-mongo"],
            ),
        ],
        views=[
            SystemView(
                id="overview",
                label="Tổng quan dự án",
                description="Overview",
                component_ids=[c.id for c in components],
                relationship_ids=[r.id for r in relationships],
            )
        ],
        flows=[],
        evidence=[ev],
        coverage=SystemCoverage(indexed_files=1, inventory_entries=1, eligible_files=1),
    )
    rendered = render_native(doc, view="overview", group="grp-backend")
    html = rendered["html"]
    svg = html[html.index("<svg") : html.index("</svg>")]
    assert "HTTP/REST" in svg
    assert "DB · mongodb" in svg
    assert 'data-edge-legend=""' in svg
    assert svg.index('data-edge-legend=""') > svg.rindex("data-legend-semantic-kind")
    assert "Kết nối trực tiếp" in svg
    assert "Bất đồng bộ / Có điều kiện" in svg
    assert "Nét liền:" not in svg
    assert "Nét đứt:" not in svg
    assert 'data-edge-legend-kind="security"' not in svg
    assert 'data-edge-legend-kind="emphasis"' not in svg


def test_short_edge_label_formats_raw_routes_and_long_names_cleanly():
    from types import SimpleNamespace

    from smartregression.adapters.architecture_renderer import _short_edge_label

    assert (
        _short_edge_label(
            SimpleNamespace(label="/api/v1/projects/{project_id}/runs", assessment="observed")
        )
        == "HTTP · /projects"
    )
    assert (
        _short_edge_label(
            SimpleNamespace(label="HTTP/REST → notification-service", assessment="observed")
        )
        == "HTTP/REST"
    )
    assert (
        _short_edge_label(SimpleNamespace(label="HTTP/REST → config", assessment="observed"))
        == "HTTP/REST → config"
    )
    assert (
        _short_edge_label(SimpleNamespace(label="DB · db", assessment="inferred")) == "AI · DB · db"
    )


def test_native_renderer_builds_concise_explain_map_with_github_links_and_hides_passport_clutter():
    from smartregression.contracts.architecture_system import (
        ServiceInteraction,
        SystemComponent,
        SystemCoverage,
        SystemDocument,
        SystemGroup,
        SystemRelationship,
        SystemView,
    )
    from smartregression.contracts.explorer import GraphEvidence

    sha = "b" * 40
    ev_compose = GraphEvidence(
        id="ev-compose",
        commit=sha,
        path="docker-compose.yml",
        line_start=5,
        line_end=10,
    )
    ev_gw = GraphEvidence(
        id="ev-gw",
        commit=sha,
        path="api-gateway/src/server.js",
        line_start=16,
        line_end=24,
    )
    ev_call = GraphEvidence(
        id="ev-call",
        commit=sha,
        path="api-gateway/src/routes/users.js",
        line_start=42,
        line_end=45,
    )
    ev_user = GraphEvidence(
        id="ev-user",
        commit=sha,
        path="user-service/src/server.js",
        line_start=10,
        line_end=18,
    )
    doc = SystemDocument(
        repository_url="https://github.com/fixture/lms",
        commit=sha,
        title="Kiến trúc tổng thể dự án",
        introduction="Fixture",
        components=[
            SystemComponent(
                id="svc-gw",
                label="api-gateway",
                category="backend",
                group_id="grp-backend",
                technology="JS · Express",
                role="API api-gateway",
                basis="source",
                assessment="observed",
                evidence_ids=["ev-compose", "ev-gw"],
            ),
            SystemComponent(
                id="svc-user",
                label="user-service",
                category="backend",
                group_id="grp-backend",
                technology="JS · Express",
                role="API user-service",
                basis="source",
                assessment="observed",
                evidence_ids=["ev-user"],
            ),
        ],
        relationships=[
            SystemRelationship(
                id="rel-gw-user",
                source="svc-gw",
                target="svc-user",
                label="HTTP/REST",
                kind="request",
                condition="Theo depends_on trong Compose; chưa xác minh luồng mạng runtime.",
                assessment="observed",
                evidence_ids=["ev-compose", "ev-call"],
                interactions=[
                    ServiceInteraction(
                        operation="PROXY",
                        target="/api/users",
                        summary="Chuyển tiếp API /api/users tới user-service",
                        source_path="api-gateway/src/routes/users.js",
                        line=42,
                    )
                ],
            )
        ],
        groups=[
            SystemGroup(
                id="grp-backend",
                label="Backend",
                category="backend",
                component_ids=["svc-gw", "svc-user"],
            )
        ],
        views=[
            SystemView(
                id="overview",
                label="Tổng quan dự án",
                description="Overview",
                component_ids=["svc-gw", "svc-user"],
                relationship_ids=["rel-gw-user"],
            )
        ],
        flows=[],
        evidence=[ev_compose, ev_gw, ev_call, ev_user],
        coverage=SystemCoverage(indexed_files=4, inventory_entries=4, eligible_files=4),
    )
    rendered = render_native(doc)
    html = rendered["html"]

    # Clutter hidden in Semantic Passport
    assert "#btn-focus-copy" in html
    assert ".semantic-passport-reach" in html
    assert '[data-passport="context"]' in html
    assert '[data-passport="tag"]' in html
    assert '[data-passport="id"]' in html

    # Structured concise explanation payload + GitHub postMessage action + source-over-compose
    assert "architecture-open-github" in html
    assert "api-gateway/src/routes/users.js" in html
    assert "Chuyển tiếp API /api/users tới user-service" in html
    assert "Nhận yêu cầu /api/users do api-gateway chuyển tiếp vào." in html
    assert "height:auto!important" in html
    assert '"line": 42' in html
    assert "GitHub ↗" in html


def test_render_native_uses_crisp_svg_text_without_glyph_squishing():
    doc = discover_system(
        "https://github.com/fixture/system",
        "b" * 40,
        {
            "package.json": '{"dependencies":{"express":"1"}}',
            "app.js": "express();",
        },
    )
    rendered = render_native(doc, nonce="shared-nonce-001")
    html = rendered["html"]
    assert rendered["nonce"] == "shared-nonce-001"
    assert '"shared-nonce-001"' in html
    assert "spacingAndGlyphs" not in html
    assert "text-rendering:geometricPrecision" in html
    assert "fitNodeTexts" in html
    assert 'html[data-sr-stage="true"] svg [data-legend]{display:none!important}' not in html
    assert "svg.querySelector('[data-legend]')" in html
    assert ".preset-wrap,#btn-preset,#preset-menu{display:none!important}" in html
    assert f"· {'b' * 40}" not in html


def test_shared_render_nonce_matches_across_separate_ec2_app_instances():
    from types import SimpleNamespace as NS
    from uuid import uuid4

    from fastapi.testclient import TestClient

    from smartregression.api.main import create_app
    from smartregression.api.routes import architecture_system as arch_route

    project_id = str(uuid4())
    commit = "c" * 40
    shared_secret = b"shared-cluster-csrf-secret-32bytes"

    def make_node_client(secret: bytes):
        recorded = []

        def fake_render(owner, project, sha, view, group, scope="", revision=None, *, nonce=None):
            recorded.append(nonce)
            return {
                "html": (
                    "<!doctype html><html><head>"
                    '<meta http-equiv="Content-Security-Policy" '
                    "content=\"default-src 'none'; script-src 'sha256-abc123='\">"
                    f"</head><body><script>const n={nonce!r};</script></body></html>"
                ),
                "nonce": nonce or "",
                "truncated": False,
                "components": 1,
            }

        app = create_app(
            auth_service=NS(session_user=lambda _t: NS(id="user-1")),
            auth_settings=NS(session_cookie_name="sr_session", csrf_secret=secret),
            project_service=NS(get=lambda u, p: NS(id=p, owner_id=u, visibility="private")),
            system_architecture_service=NS(render=fake_render),
            mode="product",
        )
        app.dependency_overrides[arch_route.project_access] = lambda: NS(
            owner_id="user-1", project_id=project_id, role="owner"
        )
        return TestClient(app), recorded

    client_ec2_a, nonces_a = make_node_client(shared_secret)
    client_ec2_b, nonces_b = make_node_client(shared_secret)
    client_other_secret, nonces_other = make_node_client(b"different-secret-0123456789abcdef")

    res_render = client_ec2_a.get(
        f"/api/v1/projects/{project_id}/architecture/system/render?commit={commit}&view=overview"
    )
    assert res_render.status_code == 200
    res_frame = client_ec2_b.get(
        f"/api/v1/projects/{project_id}/architecture/system/render/frame?commit={commit}&view=overview",
        headers={
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Dest": "iframe",
        },
    )
    assert res_frame.status_code == 200
    assert len(nonces_a[0]) == 32
    assert nonces_a[0] == nonces_b[0]
    assert res_render.json()["nonce"] == nonces_b[0]
    assert f"const n='{nonces_b[0]}'" in res_frame.text

    client_other_secret.get(
        f"/api/v1/projects/{project_id}/architecture/system/render?commit={commit}&view=overview"
    )
    assert nonces_other[0] != nonces_a[0]
