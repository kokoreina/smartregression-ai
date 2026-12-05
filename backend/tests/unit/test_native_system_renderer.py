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
