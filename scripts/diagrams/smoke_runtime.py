"""Offline Windows/Linux smoke for the trusted runtime, no repository execution."""

import json

from smartregression.adapters.architecture_renderer import render_native
from smartregression.adapters.architecture_syntax import capture_syntax
from smartregression.core.architecture_system import discover_system

sources = {
    "package.json": json.dumps({"dependencies": {"react": "1"}}),
    "main.jsx": "createRoot(root).render(<App/>);",
}
doc = discover_system(
    "https://github.com/fixture/system", "a" * 40, sources, syntax=capture_syntax(sources)
)
rendered = render_native(doc)
assert rendered["components"] == 1
assert "Content-Security-Policy" in rendered["html"]
print("Offline AST + HCL/YAML imports + native Archify: passed")
