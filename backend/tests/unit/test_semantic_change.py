"""Unit regression tests for 3-tier semantic change classification."""

from smartregression.core.explorer.change_details import summarize_file_change
from smartregression.core.explorer.semantic_change import classify_semantic_change
from smartregression.core.explorer.service_impact import build_service_impact_overview


def test_01_jsx_blank_line_is_cosmetic_and_clears_changed_symbols():
    old_src = (
        "export function InstructorCourseDraft({ items }) {\n"
        "  return (\n"
        "    <ul>\n"
        "      {items.map(i => (\n"
        "        <li key={i.id}>{i.name}</li>\n"
        "      ))}\n"
        "    </ul>\n"
        "  );\n"
        "}\n"
    )
    new_src = (
        "export function InstructorCourseDraft({ items }) {\n"
        "  return (\n"
        "    <ul>\n"
        "      {items.map(i => (\n"
        "        <li key={i.id}>{i.name}</li>\n"
        "      ))}\n"
        "\n"
        "    </ul>\n"
        "  );\n"
        "}\n"
    )
    tier, reason = classify_semantic_change(
        "web-client/src/pages/InstructorCourseDraft.jsx", "modified", old_src, new_src
    )
    assert tier == "cosmetic"
    assert reason and "dòng trống" in reason

    details = summarize_file_change(
        "web-client/src/pages/InstructorCourseDraft.jsx", "modified", old_src, new_src
    )
    assert details["semantic_impact"] == "cosmetic"
    assert details["changed_symbols"] == []
    assert details["added_lines"] == 1
    assert details["diff_excerpt"]


def test_02_js_ts_comments_only_are_cosmetic():
    old_src = "export function add(a: number, b: number) {\n  return a + b;\n}\n"
    new_src = (
        "// Compute sum of two numbers\n"
        "export function add(a: number, b: number) {\n"
        "  /* safe arithmetic */\n"
        "  return a + b;\n"
        "}\n"
    )
    tier, reason = classify_semantic_change("src/utils/math.ts", "modified", old_src, new_src)
    assert tier == "cosmetic"
    assert reason and "comment" in reason


def test_03_js_ts_punctuation_quotes_semicolons_trailing_comma_are_cosmetic():
    old_src = "export const CONFIG = {\n  name: 'shop',\n  tags: ['a', 'b']\n}\n"
    new_src = 'export const CONFIG = {\n  name: "shop",\n  tags: ["a", "b",],\n};\n'
    tier, _ = classify_semantic_change("src/config.ts", "modified", old_src, new_src)
    assert tier == "cosmetic"


def test_04_crlf_lf_and_bom_are_cosmetic_for_py_and_ts():
    py_old = "def greet():\r\n    return 'hi'\r\n"
    py_new = "\ufeffdef greet():\n    return 'hi'\n"
    assert classify_semantic_change("app/greet.py", "modified", py_old, py_new)[0] == "cosmetic"

    ts_old = "export const x = 1;\r\n"
    ts_new = "export const x = 1;\n"
    assert classify_semantic_change("src/x.ts", "modified", ts_old, ts_new)[0] == "cosmetic"


def test_05_git_mode_only_same_blob_sha_is_cosmetic():
    tier, reason = classify_semantic_change(
        "scripts/run.py", "modified", "print(1)\n", "print(1)\n", same_blob_sha=True
    )
    assert tier == "cosmetic"
    assert reason and "Git mode" in reason


def test_06_docs_and_formatter_files_are_cosmetic():
    for doc_path in ("README.md", ".prettierrc.json", ".gitignore", "docs/CHANGELOG.md"):
        tier, _ = classify_semantic_change(doc_path, "modified", "old", "new")
        assert tier == "cosmetic"


def test_07_python_blank_lines_comments_and_docstring_are_cosmetic():
    old_py = "def compute(x):\n    return x * 2\n"
    new_py = (
        "# helper module\n"
        "def compute(x):\n"
        '    """Double the input value."""\n'
        "\n"
        "    # multiply by two\n"
        "    return x * 2\n"
    )
    tier, _ = classify_semantic_change("service/calc.py", "modified", old_py, new_py)
    assert tier == "cosmetic"


def test_08_python_indentation_block_change_is_functional():
    old_py = (
        "def process(flag, items):\n"
        "    if flag:\n"
        "        items.append(1)\n"
        "        items.append(2)\n"
        "    return items\n"
    )
    new_py = (
        "def process(flag, items):\n"
        "    if flag:\n"
        "        items.append(1)\n"
        "    items.append(2)\n"
        "    return items\n"
    )
    tier, _ = classify_semantic_change("service/proc.py", "modified", old_py, new_py)
    assert tier == "functional"


def test_09_js_console_log_only_is_observational():
    old_js = "export function checkout(cart) {\n  return cart.total;\n}\n"
    new_js = (
        "export function checkout(cart) {\n"
        "  console.log('checkout', cart.id);\n"
        "  return cart.total;\n"
        "}\n"
    )
    tier, reason = classify_semantic_change(
        "cart-service/src/checkout.js", "modified", old_js, new_js
    )
    assert tier == "observational"
    assert reason and "log/debug" in reason


def test_10_python_print_and_logger_debug_only_is_observational():
    old_py = "def verify_token(token):\n    return bool(token)\n"
    new_py = (
        "def verify_token(token):\n"
        "    logger.debug('verifying token')\n"
        "    print('debug check')\n"
        "    return bool(token)\n"
    )
    tier, reason = classify_semantic_change("auth-service/auth.py", "modified", old_py, new_py)
    assert tier == "observational"
    assert reason and "log/debug" in reason


def test_11_js_logic_change_with_console_log_remains_functional():
    old_js = "export function price(x) {\n  return x * 1.0;\n}\n"
    new_js = "export function price(x) {\n  console.log('price', x);\n  return x * 1.1;\n}\n"
    tier, _ = classify_semantic_change("product-service/pricing.ts", "modified", old_js, new_js)
    assert tier == "functional"


def test_12_ts_export_signature_change_is_functional():
    old_ts = "export interface Product { id: string; price: number }\n"
    new_ts = "export interface Product { id: string; price: number; currency: string }\n"
    tier, _ = classify_semantic_change("product-service/types.ts", "modified", old_ts, new_ts)
    assert tier == "functional"


def test_13_service_overview_suppresses_cross_service_blast_for_cosmetic_only_service():
    sha = "a" * 40
    base = "b" * 40
    components = [
        {
            "id": "svc:web",
            "label": "web-client",
            "category": "frontend",
            "technology": "React / Vite",
            "watch_path": "web-client",
        },
        {
            "id": "svc:gw",
            "label": "nginx-load-balancer",
            "category": "infrastructure",
            "technology": "Nginx",
            "watch_path": "nginx",
        },
        {
            "id": "svc:api",
            "label": "course-service",
            "category": "backend",
            "technology": "Express",
            "watch_path": "course-service",
        },
    ]
    connections = [
        {"from": "svc:gw", "to": "svc:web", "label": "HTTP/proxy"},
        {"from": "svc:web", "to": "svc:api", "label": "HTTP/REST"},
    ]
    commit_impact = {
        "target": sha,
        "base": base,
        "changes": [
            {
                "path": "web-client/src/pages/InstructorCourseDraft.jsx",
                "change": "modified",
                "added_lines": 1,
                "removed_lines": 0,
                "changed_symbols": [],
                "semantic_impact": "cosmetic",
                "semantic_reason": "Chỉ thêm/xóa dòng trống hoặc khoảng trắng",
            }
        ],
        "impact": {"direct": [], "indirect": [], "paths": {}},
        "impacted_files": [],
    }
    overview = build_service_impact_overview(
        commit_impact=commit_impact,
        overview_components=components,
        overview_connections=connections,
        doc_components=None,
        doc_evidence=None,
    )
    web_svc = overview["changed_services"][0]
    assert web_svc["label"] == "web-client"
    assert web_svc["cosmetic_only"] is True
    assert web_svc["boundary_scope"] == "contained"
    assert "hình thức" in web_svc["what_changed_summary"]
    assert overview["cross_service_impacts"] == []


def test_14_service_overview_marks_observational_only_service_contained():
    sha = "a" * 40
    base = "b" * 40
    components = [
        {
            "id": "svc:cart",
            "label": "cart-service",
            "category": "backend",
            "technology": "Express",
            "watch_path": "cart-service",
        },
        {
            "id": "svc:gw",
            "label": "api-gateway",
            "category": "infrastructure",
            "technology": "Express",
            "watch_path": "api-gateway",
        },
    ]
    connections = [{"from": "svc:gw", "to": "svc:cart", "label": "HTTP/REST"}]
    commit_impact = {
        "target": sha,
        "base": base,
        "changes": [
            {
                "path": "cart-service/src/routes/cart.js",
                "change": "modified",
                "added_lines": 1,
                "removed_lines": 0,
                "changed_symbols": [{"name": "getCart", "kind": "function", "change": "modified"}],
                "semantic_impact": "observational",
                "semantic_reason": (
                    "Chỉ thêm/sửa câu lệnh log/debug (console.log / logger) — tác động thấp"
                ),
            }
        ],
        "impact": {"direct": [], "indirect": [], "paths": {}},
        "impacted_files": [],
    }
    overview = build_service_impact_overview(
        commit_impact=commit_impact,
        overview_components=components,
        overview_connections=connections,
        doc_components=None,
        doc_evidence=None,
    )
    cart_svc = overview["changed_services"][0]
    assert cart_svc["observational_only"] is True
    assert cart_svc["cosmetic_only"] is False
    assert cart_svc["boundary_scope"] == "contained"
    assert overview["cross_service_impacts"] == []
