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
