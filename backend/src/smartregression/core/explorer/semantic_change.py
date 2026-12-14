"""Pure 3-tier deterministic semantic change classifier (functional / observational / cosmetic).

Never imports FastAPI, SQLAlchemy, or LLM SDKs, and never executes repository code.
Distinguishes:
- ``cosmetic``: AST/token-equivalent formatting, whitespace/blank lines, CRLF/LF/BOM,
  comments/docstrings, punctuation (;, quotes, trailing commas), Git mode-only changes,
  and non-code documentation/formatter metadata.
- ``observational``: pure runtime logging/debug statement edits (``console.log``, ``print``,
  ``logger.debug``) that do not alter control flow, exports, or return values.
- ``functional``: real logic, contract, API, database, schema, or structural changes.
"""

from __future__ import annotations

import ast
import copy
import difflib
import json
import re
from pathlib import PurePosixPath
from typing import Literal

from smartregression.core.explorer.parsing import is_js_ts_path

SemanticImpact = Literal["functional", "observational", "cosmetic"]

_DOC_EXACT_NAMES = frozenset(
    {
        "license",
        "license.md",
        "license.txt",
        "copying",
        "notice",
        ".gitignore",
        ".gitattributes",
        ".editorconfig",
        ".prettierignore",
        ".eslintignore",
        ".prettierrc",
        ".prettierrc.json",
        ".prettierrc.yml",
        ".prettierrc.yaml",
        ".prettierrc.js",
        ".prettierrc.cjs",
        ".prettierrc.mjs",
    }
)
_DOC_PREFIXES = ("readme", "changelog", "contributing", "code_of_conduct")
_DOC_SUFFIXES = frozenset({".md", ".markdown", ".mdx", ".txt", ".rst"})
_CSS_SUFFIXES = frozenset({".css", ".scss", ".less"})

_PY_LOG_ROOTS = frozenset({"logger", "log", "logging"})
_PY_LOG_METHODS = frozenset({"debug", "info", "warning", "warn", "trace"})
_PY_PRINT_FUNCS = frozenset({"print", "pprint"})

_JS_LOG_STMT_RE = re.compile(
    r"^(?:window\.)?(?:console\.(?:log|debug|info|warn|trace|table|time|timeEnd|dir)"
    r"|(?:logger|log)\.(?:debug|info|trace|warn))\s*\((.*)\)\s*;?$"
)
_JS_DISALLOWED_IN_LOG_RE = re.compile(
    r"\b(?:return|throw|export|import|await|yield|delete|class|function)\b|(?<![=!<>])=(?!=)"
)
_REGEX_PREV_KEYWORDS = frozenset(
    {"return", "case", "throw", "typeof", "void", "in", "of", "delete", "new", "yield", "await"}
)
_REGEX_PREV_PUNCT = frozenset(
    {"(", "[", "{", ",", ";", ":", "!", "&", "|", "?", "=", "+", "-", "*", "%", "^", "~"}
)


def _is_non_code_doc_or_formatter(path: str) -> bool:
    pure = PurePosixPath(path)
    name = pure.name.lower()
    if name in _DOC_EXACT_NAMES:
        return True
    if any(name == p or name.startswith(p + ".") for p in _DOC_PREFIXES):
        return True
    return pure.suffix.lower() in _DOC_SUFFIXES


def _normalize_newlines_and_bom(source: str) -> str:
    cleaned = source[1:] if source.startswith("\ufeff") else source
    return cleaned.replace("\r\n", "\n").replace("\r", "\n")


def _strip_py_docstrings(tree: ast.AST) -> ast.AST:
    cloned = copy.deepcopy(tree)
    for node in ast.walk(cloned):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", None)
            if (
                isinstance(body, list)
                and body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                body.pop(0)
                if not body:
                    body.append(ast.Pass())
    return cloned


def _is_py_log_expr(stmt: ast.stmt) -> bool:
    if not isinstance(stmt, ast.Expr) or not isinstance(stmt.value, ast.Call):
        return False
    call = stmt.value
    # Reject walrus assignments inside log arguments (mutates local scope)
    if any(isinstance(sub, ast.NamedExpr) for sub in ast.walk(call)):
        return False
    func = call.func
    if isinstance(func, ast.Name) and func.id in _PY_PRINT_FUNCS:
        return True
    if isinstance(func, ast.Attribute) and func.attr in _PY_LOG_METHODS:
        if isinstance(func.value, ast.Name) and func.value.id in _PY_LOG_ROOTS:
            return True
        if isinstance(func.value, ast.Attribute) and func.value.attr in _PY_LOG_ROOTS:
            return True
    if (
        isinstance(func, ast.Attribute)
        and func.attr == "pprint"
        and isinstance(func.value, ast.Name)
        and func.value.id == "pprint"
    ):
        return True
    return False


def _strip_py_log_statements(tree: ast.AST) -> ast.AST:
    cloned = copy.deepcopy(tree)
    for node in ast.walk(cloned):
        for attr in ("body", "orelse", "finalbody"):
            stmts = getattr(node, attr, None)
            if isinstance(stmts, list) and stmts:
                filtered = [s for s in stmts if not _is_py_log_expr(s)]
                if len(filtered) != len(stmts):
                    if not filtered:
                        filtered = [ast.Pass()]
                    setattr(node, attr, filtered)
    return cloned


def _changed_non_empty_lines(old_norm: str, new_norm: str) -> tuple[list[str], list[str]]:
    old_lines = old_norm.splitlines()
    new_lines = new_norm.splitlines()
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=False)
    removed: list[str] = []
    added: list[str] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        removed.extend(old_lines[i1:i2])
        added.extend(new_lines[j1:j2])
    return removed, added


def _classify_python(old_norm: str, new_norm: str) -> tuple[SemanticImpact, str | None]:
    try:
        old_tree = ast.parse(old_norm)
        new_tree = ast.parse(new_norm)
    except SyntaxError, ValueError, RecursionError:
        return "functional", None

    old_nodoc = _strip_py_docstrings(old_tree)
    new_nodoc = _strip_py_docstrings(new_tree)
    if ast.dump(old_nodoc, include_attributes=False) == ast.dump(
        new_nodoc, include_attributes=False
    ):
        old_compact = [ln.strip() for ln in old_norm.splitlines() if ln.strip()]
        new_compact = [ln.strip() for ln in new_norm.splitlines() if ln.strip()]
        if old_compact == new_compact:
            return "cosmetic", "Chỉ thêm/xóa dòng trống hoặc khoảng trắng"
        removed, added = _changed_non_empty_lines(old_norm, new_norm)
        changed_all = [ln.strip() for ln in (*removed, *added) if ln.strip()]
        if changed_all and all(
            ln.startswith("#") or ln.startswith('"""') or ln.startswith("'''") for ln in changed_all
        ):
            return "cosmetic", "Chỉ thay đổi comment hoặc docstring mô tả"
        if any("#" in ln or '"""' in ln or "'''" in ln for ln in changed_all):
            return "cosmetic", "Chỉ thay đổi comment, docstring hoặc khoảng trắng"
        return (
            "cosmetic",
            "Chỉ thay đổi định dạng / dấu câu mã nguồn (nháy đơn/kép, trailing comma, xuống dòng)",
        )

    old_nolog = _strip_py_log_statements(old_nodoc)
    new_nolog = _strip_py_log_statements(new_nodoc)
    if ast.dump(old_nolog, include_attributes=False) == ast.dump(
        new_nolog, include_attributes=False
    ):
        return "observational", "Chỉ thêm/sửa câu lệnh log/debug (print / logger) — tác động thấp"

    return "functional", None


def _unescape_js_string(raw_inner: str, quote: str) -> str:
    if quote == "'":
        return raw_inner.replace("\\'", "'")
    if quote == '"':
        return raw_inner.replace('\\"', '"')
    return raw_inner


def _tokenize_js_ts(source: str) -> list[tuple[str, str]]:
    """Lightweight JS/TS/JSX/TSX lexer separating comments, strings, templates, and tokens."""
    tokens: list[tuple[str, str]] = []
    n = len(source)
    i = 0
    prev_kind = ""
    prev_val = ""

    while i < n:
        ch = source[i]
        # Whitespace
        if ch in " \t\r\n\f\v":
            j = i + 1
            while j < n and source[j] in " \t\r\n\f\v":
                j += 1
            tokens.append(("ws", source[i:j]))
            i = j
            continue

        # Line comment //
        if ch == "/" and i + 1 < n and source[i + 1] == "/":
            j = source.find("\n", i + 2)
            if j == -1:
                j = n
            tokens.append(("comment", source[i:j]))
            i = j
            continue

        # Block comment /* ... */
        if ch == "/" and i + 1 < n and source[i + 1] == "*":
            j = source.find("*/", i + 2)
            j = n if j == -1 else j + 2
            tokens.append(("comment", source[i:j]))
            i = j
            continue

        # String literals '...' or "..."
        if ch in ("'", '"'):
            quote = ch
            j = i + 1
            while j < n:
                c = source[j]
                if c == "\\" and j + 1 < n:
                    j += 2
                    continue
                if c == quote:
                    j += 1
                    break
                j += 1
            inner = _unescape_js_string(source[i + 1 : j - 1] if j > i + 1 else "", quote)
            tokens.append(("str", inner))
            prev_kind, prev_val = "str", inner
            i = j
            continue

        # Template literal `...` (preserve ${...} expressions cleanly)
        if ch == "`":
            j = i + 1
            has_expr = False
            depth = 0
            while j < n:
                c = source[j]
                if c == "\\" and j + 1 < n:
                    j += 2
                    continue
                if c == "$" and j + 1 < n and source[j + 1] == "{":
                    has_expr = True
                    depth += 1
                    j += 2
                    continue
                if depth > 0:
                    if c == "{":
                        depth += 1
                    elif c == "}":
                        depth -= 1
                    j += 1
                    continue
                if c == "`":
                    j += 1
                    break
                j += 1
            raw = source[i:j]
            inner = raw[1:-1] if len(raw) >= 2 and raw.endswith("`") else raw[1:]
            if not has_expr and "\n" not in inner:
                tokens.append(("str", inner))
                prev_kind, prev_val = "str", inner
            else:
                tokens.append(("tmpl", raw))
                prev_kind, prev_val = "tmpl", raw
            i = j
            continue

        # Regex literal heuristic (never after '<' in JSX closing tags)
        if ch == "/" and (
            prev_kind == ""
            or (prev_kind == "ident" and prev_val in _REGEX_PREV_KEYWORDS)
            or (prev_kind == "punct" and prev_val in _REGEX_PREV_PUNCT)
        ):
            j = i + 1
            in_class = False
            closed = False
            while j < n:
                c = source[j]
                if c == "\n":
                    break
                if c == "\\" and j + 1 < n:
                    j += 2
                    continue
                if c == "[":
                    in_class = True
                elif c == "]":
                    in_class = False
                elif c == "/" and not in_class:
                    j += 1
                    while j < n and source[j].isalpha():
                        j += 1
                    closed = True
                    break
                j += 1
            if closed:
                val = source[i:j]
                tokens.append(("regex", val))
                prev_kind, prev_val = "regex", val
                i = j
                continue

        # Identifiers / keywords
        if ch.isalpha() or ch in ("_", "$"):
            j = i + 1
            while j < n and (source[j].isalnum() or source[j] in ("_", "$")):
                j += 1
            val = source[i:j]
            tokens.append(("ident", val))
            prev_kind, prev_val = "ident", val
            i = j
            continue

        # Numbers
        if ch.isdigit():
            j = i + 1
            while j < n and (source[j].isalnum() or source[j] in (".", "_")):
                j += 1
            val = source[i:j]
            tokens.append(("num", val))
            prev_kind, prev_val = "num", val
            i = j
            continue

        # Multi-char operators or single punctuation
        two = source[i : i + 2]
        three = source[i : i + 3]
        if three in ("===", "!==", "...", ">>>", "&&=", "||=", "??="):
            tokens.append(("punct", three))
            prev_kind, prev_val = "punct", three
            i += 3
            continue
        if two in (
            "=>",
            "==",
            "!=",
            "<=",
            ">=",
            "&&",
            "||",
            "??",
            "?.",
            "++",
            "--",
            "+=",
            "-=",
            "*=",
            "/=",
            "**",
            "<<",
            ">>",
            "</",
            "/>",
        ):
            tokens.append(("punct", two))
            prev_kind, prev_val = "punct", two
            i += 2
            continue

        tokens.append(("punct", ch))
        prev_kind, prev_val = "punct", ch
        i += 1

    return tokens


def _normalize_js_tokens(tokens: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Strip comments/whitespace and normalize formatting-only punctuation (;, trailing commas)."""
    sig = [(k, v) for k, v in tokens if k not in ("ws", "comment")]
    out: list[tuple[str, str]] = []
    for_paren_depth: int | None = None
    paren_depth = 0
    expect_for_paren = False

    for idx, (kind, val) in enumerate(sig):
        nxt = sig[idx + 1] if idx + 1 < len(sig) else None

        if kind == "ident" and val == "for":
            expect_for_paren = True
        elif kind == "punct" and val == "(":
            paren_depth += 1
            if expect_for_paren:
                for_paren_depth = paren_depth
                expect_for_paren = False
        elif kind == "punct" and val == ")":
            if for_paren_depth == paren_depth:
                for_paren_depth = None
            paren_depth = max(0, paren_depth - 1)
        elif expect_for_paren and not (kind == "ident" and val == "await"):
            expect_for_paren = False

        # Drop trailing comma before ], }, or )
        if (
            kind == "punct"
            and val == ","
            and nxt
            and nxt[0] == "punct"
            and nxt[1] in ("]", "}", ")")
        ):
            continue

        # Drop optional statement-terminating semicolons outside for(...) header
        if kind == "punct" and val == ";" and for_paren_depth is None:
            continue

        out.append((kind, val))
    return out


def _strip_js_line_comments(line: str) -> str:
    # Remove single-line /* ... */ and trailing // ... outside string quotes
    cleaned = re.sub(r"/\*[^*]*\*/", "", line)
    in_quote = ""
    i = 0
    while i < len(cleaned):
        c = cleaned[i]
        if in_quote:
            if c == "\\" and i + 1 < len(cleaned):
                i += 2
                continue
            if c == in_quote:
                in_quote = ""
        else:
            if c in ("'", '"', "`"):
                in_quote = c
            elif c == "/" and i + 1 < len(cleaned) and cleaned[i + 1] == "/":
                return cleaned[:i].strip()
        i += 1
    return cleaned.strip()


def _is_js_pure_log_line(line: str) -> bool:
    stripped = _strip_js_line_comments(line)
    if not stripped:
        return True
    match = _JS_LOG_STMT_RE.match(stripped)
    if not match:
        return False
    args_text = match.group(1)
    if _JS_DISALLOWED_IN_LOG_RE.search(args_text):
        return False
    # Check balanced parentheses so partial multiline blocks aren't misclassified
    depth = 0
    for ch in args_text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def _classify_js_ts(old_norm: str, new_norm: str) -> tuple[SemanticImpact, str | None]:
    old_tokens = _tokenize_js_ts(old_norm)
    new_tokens = _tokenize_js_ts(new_norm)

    if _normalize_js_tokens(old_tokens) == _normalize_js_tokens(new_tokens):
        old_no_ws = [(k, v) for k, v in old_tokens if k != "ws"]
        new_no_ws = [(k, v) for k, v in new_tokens if k != "ws"]
        if old_no_ws == new_no_ws:
            return "cosmetic", "Chỉ thêm/xóa dòng trống hoặc khoảng trắng"
        old_no_cmt = [(k, v) for k, v in old_no_ws if k != "comment"]
        new_no_cmt = [(k, v) for k, v in new_no_ws if k != "comment"]
        if old_no_cmt == new_no_cmt:
            return "cosmetic", "Chỉ thay đổi comment hoặc ghi chú mã nguồn"
        return (
            "cosmetic",
            "Chỉ thay đổi định dạng / dấu câu mã nguồn (;, nháy đơn/kép, trailing comma)",
        )

    removed, added = _changed_non_empty_lines(old_norm, new_norm)
    changed_code_lines = [
        _strip_js_line_comments(ln) for ln in (*removed, *added) if _strip_js_line_comments(ln)
    ]
    if changed_code_lines and all(_is_js_pure_log_line(ln) for ln in changed_code_lines):
        return (
            "observational",
            "Chỉ thêm/sửa câu lệnh log/debug (console.log / logger) — tác động thấp",
        )

    return "functional", None


def _classify_css(old_norm: str, new_norm: str) -> tuple[SemanticImpact, str | None]:
    strip_re = re.compile(r"/\*[\s\S]*?\*/")
    old_clean = re.sub(r"\s+", " ", strip_re.sub("", old_norm)).strip()
    new_clean = re.sub(r"\s+", " ", strip_re.sub("", new_norm)).strip()
    if old_clean == new_clean:
        return "cosmetic", "Chỉ thay đổi khoảng trắng hoặc comment CSS"
    return "functional", None


def _classify_json(old_norm: str, new_norm: str) -> tuple[SemanticImpact, str | None]:
    try:
        if json.loads(old_norm) == json.loads(new_norm):
            return "cosmetic", "Chỉ thay đổi định dạng JSON (khoảng trắng / xuống dòng)"
    except ValueError:
        pass
    return "functional", None


def classify_semantic_change(
    path: str,
    change: str,
    old_source: str | None,
    new_source: str | None,
    *,
    same_blob_sha: bool = False,
) -> tuple[SemanticImpact, str | None]:
    """Classify a changed file into functional, observational (log-only), or cosmetic (no-op)."""
    if change == "modified" and same_blob_sha:
        return "cosmetic", "Chỉ thay đổi quyền thực thi file (Git mode), nội dung không đổi"

    if _is_non_code_doc_or_formatter(path):
        return (
            "cosmetic",
            "Chỉ thay đổi tài liệu hoặc cấu hình định dạng, không ảnh hưởng mã thực thi",
        )

    if change != "modified" or old_source is None or new_source is None:
        return "functional", None

    old_norm = _normalize_newlines_and_bom(old_source)
    new_norm = _normalize_newlines_and_bom(new_source)
    if old_norm == new_norm:
        return "cosmetic", "Chỉ thay đổi ký tự xuống dòng (CRLF/LF) hoặc BOM"

    suffix = PurePosixPath(path).suffix.lower()
    if suffix == ".py":
        return _classify_python(old_norm, new_norm)
    if is_js_ts_path(path):
        return _classify_js_ts(old_norm, new_norm)
    if suffix in _CSS_SUFFIXES:
        return _classify_css(old_norm, new_norm)
    if suffix == ".json":
        return _classify_json(old_norm, new_norm)
    return "functional", None
