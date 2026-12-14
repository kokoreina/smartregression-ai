"""Pure static change-impact explanation, symbol prioritization, hop steppers, and AI validation.

Never imports FastAPI, SQLAlchemy or LLM SDKs. All target repository source code and docstrings
are treated as untrusted data and checked for recognized secrets before emitting any excerpt.
"""

from __future__ import annotations

import ast
import re
from collections import defaultdict, deque
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

from smartregression.contracts.explorer import ExplorerGraph, ImpactSummary
from smartregression.contracts.repository_jobs import (
    CommitChange,
    ImpactCodeLine,
    ImpactedFileDetail,
    ImpactEdgeFact,
    ImpactHopStep,
    ImpactHub,
    ImpactUsageSite,
)
from smartregression.core.explorer.assistant_policy import safe_output
from smartregression.core.explorer.graph import python_source_roots, resolve
from smartregression.core.explorer.parsing import (
    ImportFact,
    ParsedFile,
    call_js_parser,
    is_js_ts_path,
)
from smartregression.core.explorer.python import parse_python
from smartregression.core.retrieval.exclusions import contains_recognized_secret

MAX_DIRECT_DETAILS = 130
MAX_INDIRECT_DETAILS = 90
MAX_HUB_PATHS = 20
MAX_EDGE_FACTS = 480
HUB_THRESHOLD = 5
MAX_USAGE_SITES = 5
MAX_CODE_LINE_CHARS = 220
MAX_PURPOSE_CHARS = 180
REDACTED_PLACEHOLDER = "[Nội dung đã được ẩn vì phát hiện chuỗi nhạy cảm]"

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_JSDOC_RE = re.compile(r"^\s*/\*\*([\s\S]{1,1200}?)\*/")
_VN_DIACRITIC_RE = re.compile(
    r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]",
    re.IGNORECASE,
)
_TEST_DIRS = frozenset({"test", "tests", "__tests__", "spec", "specs", "e2e"})

_ROLE_VN_INTRO: dict[str, str] = {
    "api": "Xử lý API endpoint",
    "service": "Xử lý nghiệp vụ / luồng chính",
    "storage": "Truy vấn và lưu trữ CSDL",
    "migration": "Nâng cấp cấu trúc bảng CSDL",
    "contract": "Định nghĩa kiểu dữ liệu đầu vào/ra",
    "adapter": "Kết nối dịch vụ ngoài / tích hợp",
    "core": "Chứa logic xử lý cốt lõi",
    "worker": "Chạy tác vụ nền / lệnh CLI",
    "frontend": "Hiển thị giao diện người dùng",
    "config": "Cấu hình và kết nối các thành phần hệ thống",
    "test": "Kiểm thử tự động",
    "module": "Module xử lý nội bộ",
}


@dataclass(frozen=True)
class FileRoleInfo:
    role_label: str
    role_category: str
    purpose_summary: str
    top_symbols: list[str]
    is_test: bool


@dataclass(frozen=True)
class DirectLinkAnalysis:
    imported_symbols: list[str]
    matched_changed_symbols: list[str]
    impact_strength: str
    evidence_line: int | None
    evidence_context: list[ImpactCodeLine]
    usage_lines: list[ImpactUsageSite]
    wildcard_or_module: bool


def _clean_text(value: str, limit: int) -> str:
    cleaned = _CONTROL_RE.sub(" ", value or "").replace("\r", " ").replace("\n", " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: max(1, limit - 1)].rstrip() + "…"


def _basename(path: str) -> str:
    return path.rsplit("/", 1)[-1]


def _module_stem(path: str) -> str:
    name = _basename(path)
    stem = name.rsplit(".", 1)[0] if "." in name else name
    if stem == "__init__" and "/" in path:
        return path.rsplit("/", 2)[-2]
    return stem


def is_test_path(path: str) -> bool:
    parts = [p.lower() for p in path.split("/") if p]
    if not parts:
        return False
    filename = parts[-1]
    if any(seg in _TEST_DIRS for seg in parts[:-1]):
        return True
    if filename == "conftest.py" or filename.startswith("test_"):
        return True
    return filename.endswith(
        (
            "_test.py",
            ".test.js",
            ".spec.js",
            ".test.ts",
            ".spec.ts",
            ".test.tsx",
            ".spec.tsx",
            ".spec.mjs",
            ".test.mjs",
        )
    )


def classify_file_role(path: str) -> tuple[str, str, bool]:
    """Infer human-readable Vietnamese file role & category from path conventions."""
    if is_test_path(path):
        return ("Kiểm thử tự động", "test", True)
    lower = path.lower()
    parts = [p for p in lower.split("/") if p]
    name = parts[-1] if parts else ""
    dirs = set(parts[:-1])

    if "migrations" in dirs or "alembic" in dirs:
        return ("Migration CSDL", "migration", False)
    if "routes" in dirs or "endpoints" in dirs or "controllers" in dirs or name == "routes.py":
        return ("API Endpoint", "api", False)
    if "api" in dirs and name == "main.py":
        return ("API Endpoint", "api", False)
    if "contracts" in dirs or "schemas" in dirs or "dto" in dirs or name.endswith("_contract.py"):
        return ("Hợp đồng dữ liệu", "contract", False)
    if (
        "storage" in dirs
        or "repositories" in dirs
        or "database" in dirs
        or name.endswith(("_store.py", "_schema.py", "_repo.py"))
        or name in {"schema.py", "store.py", "database.py"}
    ):
        return ("Lưu trữ CSDL", "storage", False)
    if "application" in dirs or "services" in dirs or "usecases" in dirs:
        return ("Nghiệp vụ / Service", "service", False)
    if (
        "adapters" in dirs
        or "clients" in dirs
        or "providers" in dirs
        or "integrations" in dirs
        or any(tok in name for tok in ("mail", "oauth", "webhook", "github", "http"))
    ):
        return ("Adapter / Tích hợp ngoài", "adapter", False)
    if "core" in dirs or "domain" in dirs:
        return ("Logic lõi", "core", False)
    if "workers" in dirs or "jobs" in dirs or "tasks" in dirs or "cli" in dirs:
        return ("Tác vụ nền / CLI", "worker", False)
    if (
        "frontend" in dirs
        or "components" in dirs
        or "pages" in dirs
        or name.endswith((".jsx", ".tsx", ".vue", ".svelte", ".css"))
    ):
        return ("Giao diện Frontend", "frontend", False)
    if (
        "scripts" in dirs
        or "config" in name
        or "settings" in name
        or name in {"composition.py", "conftest.py", "setup.py"}
    ):
        return ("Cấu hình / Kết nối hệ thống", "config", False)
    return ("Module mã nguồn", "module", False)


def _extract_docstring(path: str, source: str | None) -> str | None:
    if not source or contains_recognized_secret(source):
        return None
    if len(source.encode("utf-8", errors="ignore")) > 256000:
        return None
    raw: str | None = None
    if path.endswith(".py"):
        try:
            tree = ast.parse(source)
            raw = ast.get_docstring(tree, clean=True)
        except ValueError, SyntaxError, RecursionError:
            return None
    elif path.endswith((".js", ".ts", ".jsx", ".tsx", ".mjs")):
        match = _JSDOC_RE.match(source)
        if match:
            lines = [
                re.sub(r"^\s*\*\s?", "", line).strip()
                for line in match.group(1).splitlines()
                if not line.strip().startswith("* @") and not line.strip().startswith("@")
            ]
            raw = " ".join(line for line in lines if line)
    if not raw:
        return None
    first_para = raw.strip().split("\n\n", 1)[0]
    first_sentence = re.split(r"(?<=[.!?])\s+", _clean_text(first_para, MAX_PURPOSE_CHARS))[0]
    candidate = _clean_text(first_sentence, 190)
    if len(candidate) < 6 or not safe_output(candidate):
        return None
    return candidate


def _parse_source(
    path: str,
    source: str | None,
    parse_javascript: Callable[[str], ParsedFile] | None,
    cache: dict[str, ParsedFile | None],
) -> ParsedFile | None:
    if path in cache:
        return cache[path]
    parsed: ParsedFile | None = None
    if source:
        try:
            if path.endswith(".py"):
                parsed = parse_python(source)
            elif is_js_ts_path(path) and parse_javascript is not None:
                parsed = call_js_parser(parse_javascript, source, path)
        except ValueError, RecursionError, UnicodeError:
            parsed = None
    cache[path] = parsed
    return parsed


def describe_file_role(
    path: str,
    source: str | None,
    parsed: ParsedFile | None,
) -> FileRoleInfo:
    """Summarize what a file does using path role, safe docstring, and top-level symbols."""
    role_label, role_category, is_test = classify_file_role(path)

    top_classes: list[str] = []
    top_funcs: list[str] = []
    if parsed and not parsed.syntax_error:
        top_level = [s for s in parsed.symbols if "." not in s.name]
        public_first = sorted(top_level, key=lambda s: (s.name.startswith("_"), s.start, s.name))
        for sym in public_first:
            if sym.kind == "class":
                top_classes.append(sym.name)
            else:
                top_funcs.append(sym.name)
    top_symbols = [*top_classes[:3], *top_funcs[:6]][:6]

    docstring = _extract_docstring(path, source)
    role_intro = _ROLE_VN_INTRO.get(role_category, role_label)
    short_classes = [c for c in top_classes if len(c) <= 28][:2] or top_classes[:1]
    short_funcs = [f for f in top_funcs if len(f) <= 28][:2] or top_funcs[:1]
    if is_test:
        subject = _module_stem(path)
        for prefix in ("test_", "spec_"):
            if subject.startswith(prefix):
                subject = subject[len(prefix) :]
        for suffix in ("_test", "_spec"):
            if subject.endswith(suffix):
                subject = subject[: -len(suffix)]
        clean_subject = subject.replace("_", " ").replace("-", " ").strip() or _basename(path)
        test_count = len(
            [
                s
                for s in (parsed.symbols if parsed and not parsed.syntax_error else [])
                if s.kind == "function" and s.name.startswith("test_")
            ]
        )
        count_note = f" ({test_count} bài test)" if test_count else ""
        struct_vn = f"Kiểm thử tự động cho {clean_subject}{count_note}"
    elif short_classes and short_funcs:
        struct_vn = (
            f"{role_intro} (lớp {', '.join(short_classes[:1])}, hàm {', '.join(short_funcs[:2])})"
        )
    elif short_classes:
        struct_vn = f"{role_intro} (lớp {', '.join(short_classes[:2])})"
    elif short_funcs:
        struct_vn = f"{role_intro} (hàm {', '.join(short_funcs[:2])})"
    else:
        struct_vn = f"{role_intro} tại {_basename(path)}"

    if docstring:
        if _VN_DIACRITIC_RE.search(docstring):
            summary = docstring
        else:
            short_doc = _clean_text(docstring, 95)
            summary = f"{struct_vn}. ({short_doc})"
    else:
        summary = f"{struct_vn}."

    return FileRoleInfo(
        role_label=role_label,
        role_category=role_category,
        purpose_summary=_clean_text(summary, MAX_PURPOSE_CHARS),
        top_symbols=top_symbols,
        is_test=is_test,
    )


def extract_code_context(
    source: str | None,
    target_line: int | None,
    *,
    radius: int = 3,
) -> list[ImpactCodeLine]:
    """Return ±radius lines around target_line, redacted when source contains secrets."""
    if not source or target_line is None or target_line < 1:
        return []
    if contains_recognized_secret(source):
        return [
            ImpactCodeLine(
                line=target_line,
                text=REDACTED_PLACEHOLDER,
                highlighted=True,
            )
        ]
    lines = source.splitlines()
    if not lines or target_line > len(lines):
        return []
    start = max(1, target_line - radius)
    end = min(len(lines), target_line + radius)
    result: list[ImpactCodeLine] = []
    for num in range(start, end + 1):
        text = _CONTROL_RE.sub(" ", lines[num - 1].replace("\t", "  "))
        if len(text) > MAX_CODE_LINE_CHARS:
            text = text[: MAX_CODE_LINE_CHARS - 1] + "…"
        result.append(
            ImpactCodeLine(
                line=num,
                text=text,
                highlighted=(num == target_line),
            )
        )
    return result


def _imports_targeting(
    consumer_path: str,
    target_path: str,
    consumer_parsed: ParsedFile | None,
    edge_line: int | None,
    all_files: set[str],
    source_roots: tuple[str, ...],
) -> tuple[list[ImportFact], list[str], dict[str, str], set[str], bool]:
    """Match consumer ImportFact entries pointing to target_path and extract symbol bindings."""
    if not consumer_parsed or consumer_parsed.syntax_error:
        return ([], [], {}, set(), False)

    matched_imports: list[ImportFact] = []
    imported_symbols: list[str] = []
    local_to_exported: dict[str, str] = {}
    module_aliases: set[str] = set()
    wildcard_or_module = False

    target_stem = _module_stem(target_path)

    for imp in consumer_parsed.imports:
        resolved = resolve(consumer_path, imp.reference, all_files, source_roots)
        direct_hit = resolved == target_path
        submodule_hit_locals: list[str] = []
        if not direct_hit and consumer_path.endswith(".py") and imp.bindings:
            suffix = "" if imp.reference.endswith(".") else "."
            for local_name, exported_name in imp.bindings:
                sub = resolve(
                    consumer_path,
                    imp.reference + suffix + exported_name,
                    all_files,
                    source_roots,
                )
                if sub == target_path:
                    submodule_hit_locals.append(local_name)

        line_hit = edge_line is not None and imp.line == edge_line and not matched_imports
        if not direct_hit and not submodule_hit_locals:
            # Fallback when target_path was deleted (not in target_sources) or line matched directly
            if line_hit:
                direct_hit = True
            else:
                ref_tail = imp.reference.rsplit(".", 1)[-1].rsplit("/", 1)[-1]
                if ref_tail and ref_tail == target_stem and edge_line == imp.line:
                    direct_hit = True
                else:
                    continue

        matched_imports.append(imp)
        if submodule_hit_locals:
            wildcard_or_module = True
            module_aliases.update(submodule_hit_locals)
            continue

        if not imp.bindings:
            wildcard_or_module = True
            continue

        for local_name, exported_name in imp.bindings:
            if exported_name == "*":
                wildcard_or_module = True
                if local_name and local_name != "*":
                    module_aliases.add(local_name)
                if imp.module_name:
                    module_aliases.add(imp.module_name)
            else:
                if exported_name not in imported_symbols:
                    imported_symbols.append(exported_name)
                local_to_exported[local_name] = exported_name

    return (
        matched_imports,
        imported_symbols[:20],
        local_to_exported,
        module_aliases,
        wildcard_or_module,
    )


def _symbol_matches_changed(imported_symbol: str, changed_symbol: str) -> bool:
    if imported_symbol == changed_symbol:
        return True
    if changed_symbol.startswith(imported_symbol + "."):
        return True
    return imported_symbol.startswith(changed_symbol + ".")


def _enclosing_scope_for_line(parsed: ParsedFile | None, line: int) -> str | None:
    if not parsed or parsed.syntax_error:
        return None
    candidates = [s for s in parsed.symbols if s.start <= line <= s.end]
    if not candidates:
        return None
    # Innermost scope has smallest span (end - start)
    best = min(candidates, key=lambda s: (s.end - s.start, -s.start))
    return best.name


def _find_usage_sites(
    path: str,
    source: str | None,
    parsed: ParsedFile | None,
    local_to_exported: Mapping[str, str],
    module_aliases: set[str],
    skip_lines: set[int],
    priority_symbols: set[str],
) -> list[ImpactUsageSite]:
    """Locate up to MAX_USAGE_SITES actual references to imported symbols in consumer file body."""
    if not source or (not local_to_exported and not module_aliases):
        return []
    secret_file = contains_recognized_secret(source)
    lines = source.splitlines()
    hits: list[tuple[int, int, str]] = []  # (priority, lineno, exported_symbol)
    seen: set[tuple[int, str]] = set()

    def record(lineno: int, exported: str) -> None:
        if lineno in skip_lines or lineno < 1 or lineno > len(lines):
            return
        key = (lineno, exported)
        if key in seen:
            return
        seen.add(key)
        prio = 0 if exported in priority_symbols else 1
        hits.append((prio, lineno, exported))

    if path.endswith(".py") and len(source.encode("utf-8", errors="ignore")) <= 256000:
        try:
            tree = ast.parse(source)
        except ValueError, SyntaxError, RecursionError:
            tree = None
        if tree is not None:
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                    if node.value.id in module_aliases:
                        record(node.lineno, node.attr)
                    elif node.value.id in local_to_exported:
                        exported = local_to_exported[node.value.id]
                        record(node.lineno, exported)
                elif isinstance(node, ast.Name) and node.id in local_to_exported:
                    record(node.lineno, local_to_exported[node.id])
    else:
        names = list(local_to_exported.keys()) + list(module_aliases)
        if names:
            pattern = re.compile(r"\b(" + "|".join(re.escape(n) for n in names) + r")\b")
            for idx, line_text in enumerate(lines, start=1):
                if idx in skip_lines:
                    continue
                for match in pattern.finditer(line_text):
                    token = match.group(1)
                    exported = local_to_exported.get(token, token)
                    record(idx, exported)

    hits.sort(key=lambda item: (item[0], item[1], item[2]))
    sites: list[ImpactUsageSite] = []
    for _, lineno, exported in hits[:MAX_USAGE_SITES]:
        snippet = (
            REDACTED_PLACEHOLDER if secret_file else _clean_text(lines[lineno - 1].strip(), 180)
        )
        sites.append(
            ImpactUsageSite(
                line=lineno,
                symbol=exported[:120],
                enclosing_scope=_enclosing_scope_for_line(parsed, lineno),
                snippet=snippet,
            )
        )
    return sites


def analyze_direct_link(
    source_path: str,
    impacted_path: str,
    source_change_kind: str,
    source_changed_symbols: list[str],
    consumer_source: str | None,
    consumer_parsed: ParsedFile | None,
    edge_line: int | None,
    all_files: set[str],
    source_roots: tuple[str, ...],
) -> DirectLinkAnalysis:
    """Compare exact imported bindings in impacted_path against changed symbols in source_path."""
    matched_imports, imported_symbols, local_to_exported, module_aliases, wildcard_or_module = (
        _imports_targeting(
            impacted_path,
            source_path,
            consumer_parsed,
            edge_line,
            all_files,
            source_roots,
        )
    )
    effective_line = edge_line or (matched_imports[0].line if matched_imports else None)
    skip_lines = {imp.line for imp in matched_imports}
    if effective_line is not None:
        skip_lines.add(effective_line)

    matched_changed: list[str] = []
    for imp_sym in imported_symbols:
        for ch_sym in source_changed_symbols:
            if _symbol_matches_changed(imp_sym, ch_sym):
                if imp_sym not in matched_changed:
                    matched_changed.append(imp_sym)
                break

    # If module-level import (e.g. `import auth` or `from pkg import auth`), check attribute usages.
    usage_sites = _find_usage_sites(
        impacted_path,
        consumer_source,
        consumer_parsed,
        local_to_exported,
        module_aliases,
        skip_lines,
        set(matched_changed),
    )
    if wildcard_or_module and source_changed_symbols:
        for site in usage_sites:
            for ch_sym in source_changed_symbols:
                if _symbol_matches_changed(site.symbol, ch_sym):
                    if site.symbol not in matched_changed:
                        matched_changed.append(site.symbol)
                    break

    if source_change_kind == "deleted" or matched_changed:
        strength = "high"
    elif source_changed_symbols and imported_symbols and not wildcard_or_module:
        # Consumer explicitly imports named symbols, and NONE of them changed!
        strength = "low"
    else:
        strength = "medium"

    context = extract_code_context(consumer_source, effective_line, radius=3)
    return DirectLinkAnalysis(
        imported_symbols=imported_symbols,
        matched_changed_symbols=matched_changed[:20],
        impact_strength=strength,
        evidence_line=effective_line,
        evidence_context=context,
        usage_lines=usage_sites,
        wildcard_or_module=wildcard_or_module,
    )


def _format_symbol_list(symbols: list[str], limit: int = 3) -> str:
    if not symbols:
        return ""
    shown = symbols[:limit]
    extra = len(symbols) - len(shown)
    text = ", ".join(shown)
    return f"{text} (+{extra})" if extra > 0 else text


def _usage_hint(usage_lines: list[ImpactUsageSite]) -> str:
    if not usage_lines:
        return ""
    first = usage_lines[0]
    if first.enclosing_scope:
        return f" tại hàm/lớp {first.enclosing_scope} (dòng {first.line})"
    return f" tại dòng {first.line}"


def _tailored_high_check(
    impacted_path: str,
    role_category: str,
    matched_text: str,
    usage_lines: list[ImpactUsageSite],
    is_test: bool,
) -> str:
    where = _usage_hint(usage_lines)
    if is_test:
        if impacted_path.endswith(".py"):
            return f"Nên chạy lại file test này: pytest {impacted_path}"
        return f"Nên chạy lại bộ kiểm thử {_basename(impacted_path)} để xác minh {matched_text}."
    if role_category == "api":
        return (
            f"Kiểm tra API endpoint{where}: xác minh dữ liệu đầu vào, mã HTTP trả về "
            f"và xử lý lỗi khi gọi {matched_text}."
        )
    if role_category in {"storage", "migration"}:
        return (
            f"Kiểm tra truy vấn/cấu trúc CSDL{where}: xác nhận cột, ràng buộc "
            f"và dữ liệu đọc/ghi liên quan tới {matched_text}."
        )
    if role_category == "adapter":
        return (
            f"Kiểm tra phần tích hợp ngoài{where}: đảm bảo dữ liệu trao đổi với "
            f"{matched_text} vẫn khớp định dạng."
        )
    if role_category == "frontend":
        return (
            f"Kiểm tra giao diện và luồng người dùng{where} khi dữ liệu từ {matched_text} thay đổi."
        )
    if role_category in {"config", "worker"}:
        return (
            f"Kiểm tra bước khởi tạo/kết nối hệ thống{where} để tránh lỗi ngay lúc "
            f"khởi động ứng dụng."
        )
    return (
        f"Kiểm tra logic xử lý{where}: đối chiếu tham số truyền vào, giá trị trả về "
        f"và nhánh xử lý lỗi của {matched_text}."
    )


def _direct_reason_and_check(
    source_path: str,
    impacted_path: str,
    source_change_kind: str,
    source_changed_symbols: list[str],
    analysis: DirectLinkAnalysis,
    role_category: str,
    is_test: bool,
) -> tuple[str, str]:
    src_name = _basename(source_path)
    if source_change_kind == "deleted":
        reason = (
            f"File này đang import từ {src_name}, nhưng {src_name} vừa bị xóa trong commit này."
        )
        check = f"Cần sửa ngay các dòng import tới {src_name} để tránh lỗi thiếu file khi chạy."
        return (_clean_text(reason, 420), _clean_text(check, 320))

    if analysis.impact_strength == "high" and analysis.matched_changed_symbols:
        matched_text = _format_symbol_list(analysis.matched_changed_symbols)
        usage_note = (
            f" Dùng tại {len(analysis.usage_lines)} vị trí trong file."
            if analysis.usage_lines
            else ""
        )
        reason = f"Dùng trực tiếp {matched_text} từ {src_name} — trùng phần vừa sửa.{usage_note}"
        check = _tailored_high_check(
            impacted_path, role_category, matched_text, analysis.usage_lines, is_test
        )
        return (_clean_text(reason, 420), _clean_text(check, 320))

    if analysis.impact_strength == "low":
        imported_text = _format_symbol_list(analysis.imported_symbols)
        changed_text = _format_symbol_list(source_changed_symbols)
        reason = (
            f"Chỉ dùng {imported_text} từ {src_name} (không nằm trong phần vừa sửa: "
            f"{changed_text})."
        )
        if is_test:
            check = (
                "Ưu tiên thấp: có thể bỏ qua trước, chỉ chạy lại nếu nghi ngờ ảnh hưởng "
                f"chung ở {src_name}."
            )
        else:
            check = (
                "Ưu tiên thấp: chỉ cần xem lại nếu thay đổi làm ảnh hưởng hành vi chung "
                f"của {imported_text}."
            )
        return (_clean_text(reason, 420), _clean_text(check, 320))

    # medium
    if analysis.imported_symbols:
        imported_text = _format_symbol_list(analysis.imported_symbols)
        reason = (
            f"Nhập {imported_text} từ {src_name}; thay đổi ở mức toàn file nên chưa thu hẹp "
            "được tới từng hàm/lớp cụ thể."
        )
    else:
        reason = f"Import nguyên file {src_name}; cần xem nhanh các chỗ đang gọi bên trong."
    if is_test:
        check = (
            f"Nên chạy lại file test này: pytest {impacted_path}"
            if impacted_path.endswith(".py")
            else f"Nên chạy lại bộ kiểm thử {_basename(impacted_path)}."
        )
    else:
        where = _usage_hint(analysis.usage_lines)
        check = f"Rà soát nhanh phần dùng {src_name}{where} để đảm bảo vẫn tương thích."
    return (_clean_text(reason, 420), _clean_text(check, 320))


def _shortest_chains(
    graph: ExplorerGraph,
    changed_paths: set[str],
    targets: Iterable[str],
    existing_paths: Mapping[str, list[str]],
) -> dict[str, list[str]]:
    """Ensure each direct/indirect target has a shortest propagation chain from changed files."""
    chains = {p: list(seq) for p, seq in existing_paths.items() if len(seq) >= 2}
    missing = [t for t in targets if t not in chains]
    if not missing:
        return chains

    reverse: dict[str, set[str]] = defaultdict(set)
    for edge in graph.edges:
        if edge.kind == "imports" and edge.source_path != edge.target_path:
            reverse[edge.target_path].add(edge.source_path)

    distance = {p: 0 for p in changed_paths}
    predecessor: dict[str, str] = {}
    queue = deque(sorted(changed_paths))
    missing_set = set(missing)
    while queue and missing_set:
        current = queue.popleft()
        for dependent in sorted(reverse.get(current, ())):
            if dependent not in distance:
                distance[dependent] = distance[current] + 1
                predecessor[dependent] = current
                if dependent in missing_set:
                    missing_set.remove(dependent)
                if distance[dependent] < 19:
                    queue.append(dependent)

    for item in missing:
        if item in predecessor:
            seq = [item]
            while seq[-1] in predecessor and len(seq) < 20:
                seq.append(predecessor[seq[-1]])
            if len(seq) >= 2:
                chains[item] = list(reversed(seq))
    return chains


def build_impact_explanations(
    changes: list[CommitChange],
    impact_summary: ImpactSummary,
    target_graph: ExplorerGraph,
    old_graph: ExplorerGraph | None,
    target_sources: Mapping[str, str],
    old_sources: Mapping[str, str] | None = None,
    parse_javascript: Callable[[str], ParsedFile] | None = None,
) -> tuple[list[ImpactedFileDetail], list[ImpactHub]]:
    """Build prioritized Phase 1 static explanations, multi-hop steppers, and central hubs."""
    old_sources = old_sources or {}
    change_by_path = {item.path: item for item in changes}
    propagating_paths = {
        item.path
        for item in changes
        if getattr(item, "semantic_impact", "functional") != "cosmetic"
    }
    changed_paths = propagating_paths or (set(impact_summary.changed) | set(change_by_path.keys()))

    # Index import edges (consumer -> dependency) -> first observed line
    edge_line_map: dict[tuple[str, str], int | None] = {}
    for g in (target_graph, old_graph):
        if g is None:
            continue
        for edge in g.edges:
            if edge.kind == "imports":
                key = (edge.source_path, edge.target_path)
                line = edge.evidence.line_start if edge.evidence else None
                if key not in edge_line_map or (edge_line_map[key] is None and line is not None):
                    edge_line_map[key] = line

    all_files = (
        set(target_sources.keys())
        | set(old_sources.keys())
        | {n.path for n in target_graph.nodes if n.kind == "file"}
    )
    if old_graph is not None:
        all_files |= {n.path for n in old_graph.nodes if n.kind == "file"}
    source_roots = python_source_roots(all_files)

    parsed_cache: dict[str, ParsedFile | None] = {}
    role_cache: dict[str, FileRoleInfo] = {}

    def get_source(path: str) -> str | None:
        return target_sources.get(path) if path in target_sources else old_sources.get(path)

    def get_parsed(path: str) -> ParsedFile | None:
        return _parse_source(path, get_source(path), parse_javascript, parsed_cache)

    def get_role(path: str) -> FileRoleInfo:
        if path not in role_cache:
            role_cache[path] = describe_file_role(path, get_source(path), get_parsed(path))
        return role_cache[path]

    all_impacted = [*impact_summary.direct, *impact_summary.indirect]
    chains = _shortest_chains(
        target_graph,
        changed_paths,
        all_impacted,
        impact_summary.paths,
    )

    # Detect central aggregator Hubs from intermediate nodes in indirect chains
    hub_dependents: dict[str, set[str]] = defaultdict(set)
    for path in impact_summary.indirect:
        chain = chains.get(path)
        if not chain or len(chain) < 3:
            continue
        for intermediate in chain[1:-1]:
            hub_dependents[intermediate].add(path)

    hub_paths: list[ImpactHub] = []
    hub_counts: dict[str, int] = {}
    for hub_path, deps in sorted(hub_dependents.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        if len(deps) < HUB_THRESHOLD:
            continue
        role = get_role(hub_path)
        hub_counts[hub_path] = len(deps)
        hub_paths.append(
            ImpactHub(
                path=hub_path,
                role_label=role.role_label,
                dependent_count=len(deps),
                summary=_clean_text(
                    f"Cầu nối trung tâm ({role.role_label}): có {len(deps)} file gián tiếp "
                    f"đi qua {_basename(hub_path)}. Hãy kiểm tra xem thay đổi có thực sự ảnh hưởng "
                    f"tới phần mà {_basename(hub_path)} xuất ra hay không.",
                    320,
                ),
            )
        )
        if len(hub_paths) >= MAX_HUB_PATHS:
            break
    hub_set = set(hub_counts.keys())

    # Map direct consumer -> best changed source (preferring a source with matched changed symbols)
    direct_reverse: dict[str, list[str]] = defaultdict(list)
    for item in changes:
        if getattr(item, "semantic_impact", "functional") == "cosmetic":
            continue
        for dep in item.direct_dependents:
            if item.path not in direct_reverse[dep]:
                direct_reverse[dep].append(item.path)
    for edge in target_graph.edges:
        if (
            edge.kind == "imports"
            and edge.target_path in propagating_paths
            and edge.source_path not in change_by_path
        ):
            if edge.target_path not in direct_reverse[edge.source_path]:
                direct_reverse[edge.source_path].append(edge.target_path)

    strength_order = {"high": 0, "medium": 1, "low": 2}
    direct_details: list[ImpactedFileDetail] = []

    for path in impact_summary.direct:
        role = get_role(path)
        consumer_source = get_source(path)
        consumer_parsed = get_parsed(path)

        chain = chains.get(path)
        candidates: list[str] = []
        if chain and len(chain) >= 2:
            candidates.append(chain[0])
        for src in direct_reverse.get(path, ()):
            if src not in candidates:
                candidates.append(src)
        if not candidates and changes:
            candidates.append(changes[0].path)
        if not candidates:
            continue

        best_choice: tuple[int, str, DirectLinkAnalysis, list[str], str] | None = None
        for src_path in candidates[:4]:
            src_change = change_by_path.get(src_path)
            src_kind = src_change.change if src_change else "modified"
            src_syms = [s.name for s in src_change.changed_symbols][:20] if src_change else []
            edge_line = edge_line_map.get((path, src_path))
            analysis = analyze_direct_link(
                src_path,
                path,
                src_kind,
                src_syms,
                consumer_source,
                consumer_parsed,
                edge_line,
                all_files,
                source_roots,
            )
            rank = strength_order[analysis.impact_strength]
            if best_choice is None or rank < best_choice[0]:
                best_choice = (rank, src_path, analysis, src_syms, src_kind)
                if rank == 0:
                    break

        assert best_choice is not None
        _, src_path, analysis, src_syms, src_kind = best_choice
        chosen_change = change_by_path.get(src_path)
        is_observational = (
            getattr(chosen_change, "semantic_impact", "functional") == "observational"
        )
        effective_strength = "low" if is_observational else analysis.impact_strength
        reason_text, suggested_check = _direct_reason_and_check(
            src_path, path, src_kind, src_syms, analysis, role.role_category, role.is_test
        )
        if is_observational:
            reason_text = (
                f"File nguồn {_basename(src_path)} chỉ thêm/sửa câu lệnh log/debug "
                "(tác động thấp, không thay đổi logic nghiệp vụ hay hợp đồng export)."
            )
            suggested_check = (
                "Ưu tiên thấp: chỉ cần rà soát nhanh nguy cơ lỗi runtime trong đối số log "
                "hoặc rò rỉ dữ liệu nhạy cảm."
            )
        direct_details.append(
            ImpactedFileDetail(
                path=path,
                source_path=src_path,
                relation="direct",
                distance=1,
                is_test=role.is_test,
                impact_strength=effective_strength,  # type: ignore[arg-type]
                role_label=role.role_label,
                role_category=role.role_category,
                purpose_summary=role.purpose_summary,
                top_symbols=role.top_symbols,
                imported_symbols=analysis.imported_symbols,
                matched_changed_symbols=analysis.matched_changed_symbols,
                source_changed_symbols=src_syms,
                reason_text=reason_text,
                suggested_check=suggested_check,
                evidence_line=analysis.evidence_line,
                evidence_context=analysis.evidence_context,
                usage_lines=analysis.usage_lines,
                hop_steps=[],
                via_hub=None,
            )
        )

    # Sort direct: high non-test -> tests -> medium non-test -> low non-test
    def _direct_sort_key(item: ImpactedFileDetail) -> tuple[int, int, str]:
        if not item.is_test and item.impact_strength == "high":
            bucket = 0
        elif item.is_test:
            bucket = 1
        elif item.impact_strength == "medium":
            bucket = 2
        else:
            bucket = 3
        return (bucket, strength_order[item.impact_strength], item.path)

    direct_details.sort(key=_direct_sort_key)
    direct_details = direct_details[:MAX_DIRECT_DETAILS]

    indirect_details: list[ImpactedFileDetail] = []
    for path in impact_summary.indirect:
        chain = chains.get(path)
        if not chain or len(chain) < 3:
            continue
        role = get_role(path)
        src_path = chain[0]
        src_change = change_by_path.get(src_path)
        src_syms = [s.name for s in src_change.changed_symbols][:20] if src_change else []
        distance = len(chain) - 1

        # Build per-hop stepper
        hop_steps: list[ImpactHopStep] = []
        inter_hubs = [node for node in chain[1:-1] if node in hub_set]
        via_hub = max(inter_hubs, key=lambda h: hub_counts.get(h, 0)) if inter_hubs else None

        first_hop_wildcard = False
        for idx in range(len(chain) - 1):
            u_path = chain[idx]
            v_path = chain[idx + 1]
            hop_line = edge_line_map.get((v_path, u_path))
            v_parsed = get_parsed(v_path)
            _, hop_syms, _, _, hop_wild = _imports_targeting(
                v_path, u_path, v_parsed, hop_line, all_files, source_roots
            )
            if idx == 0:
                first_hop_wildcard = hop_wild
            is_hop_hub = v_path in hub_set and idx < len(chain) - 2
            sym_note = (
                f"dùng {_format_symbol_list(hop_syms)}"
                if hop_syms
                else f"import nguyên file {_basename(u_path)}"
            )
            step1_status = ""
            if idx == 0 and src_syms and hop_syms and not hop_wild:
                hits_changed = any(
                    _symbol_matches_changed(s, cs) for s in hop_syms for cs in src_syms
                )
                step1_status = (
                    " — chạm phần vừa sửa" if hits_changed else " — KHÔNG nằm trong phần vừa sửa"
                )
            hub_note = (
                f" (cầu nối trung tâm — {hub_counts[v_path]} nhánh gián tiếp đi qua)"
                if is_hop_hub
                else ""
            )
            step_text = _clean_text(
                f"{_basename(v_path)} {sym_note} từ {_basename(u_path)}{step1_status}{hub_note}.",
                320,
            )
            hop_steps.append(
                ImpactHopStep(
                    step=idx + 1,
                    from_path=u_path,
                    to_path=v_path,
                    line=hop_line,
                    imported_symbols=hop_syms,
                    explanation=step_text,
                    is_hub=is_hop_hub,
                )
            )

        # Evidence for the final hop (into `path` itself)
        last_u = chain[-2]
        last_line = edge_line_map.get((path, last_u))
        consumer_source = get_source(path)
        consumer_parsed = get_parsed(path)
        last_imports, last_syms, last_local_map, last_mod_aliases, _ = _imports_targeting(
            path, last_u, consumer_parsed, last_line, all_files, source_roots
        )
        effective_line = last_line or (last_imports[0].line if last_imports else None)
        skip_lines = {imp.line for imp in last_imports}
        if effective_line is not None:
            skip_lines.add(effective_line)
        evidence_context = extract_code_context(consumer_source, effective_line, radius=3)
        usage_lines = _find_usage_sites(
            path,
            consumer_source,
            consumer_parsed,
            last_local_map,
            last_mod_aliases,
            skip_lines,
            set(),
        )

        # Detect Step-1 break: if hop 1 only imports UNCHANGED symbols, downstream noise is low!
        first_hop = hop_steps[0] if hop_steps else None
        first_matches_changed = bool(
            first_hop
            and src_syms
            and any(
                _symbol_matches_changed(s, cs)
                for s in first_hop.imported_symbols
                for cs in src_syms
            )
        )
        first_hop_unchanged = bool(
            first_hop
            and src_syms
            and first_hop.imported_symbols
            and not first_hop_wildcard
            and not first_matches_changed
        )
        # Hub-aware Step-2 check: if chain passes through a central Hub (e.g. schema.py) and
        # the downstream hop only imports unrelated symbols from that Hub, mark low & explain!
        hub_out_hop = next((h for h in hop_steps if via_hub and h.from_path == via_hub), None)
        hub_unrelated_downstream = bool(
            via_hub
            and hub_out_hop
            and hub_out_hop.imported_symbols
            and (
                not src_syms
                or not any(
                    _symbol_matches_changed(s, cs)
                    for s in hub_out_hop.imported_symbols
                    for cs in src_syms
                )
            )
        )
        if (
            first_hop_unchanged
            or hub_unrelated_downstream
            or (via_hub and not first_matches_changed)
        ):
            ind_strength: str = "low"
        else:
            ind_strength = "medium"

        first_target = _basename(chain[1])
        hub_clause = (
            f" (đi qua cầu nối trung tâm {_basename(via_hub)}, gom {hub_counts[via_hub]} nhánh)"
            if via_hub
            else ""
        )
        if first_hop_unchanged and first_hop is not None:
            step1_syms = _format_symbol_list(first_hop.imported_symbols)
            reason_text = _clean_text(
                f"Ít khả năng bị ảnh hưởng (đứt mạch ngay Bước 1): {first_target} chỉ dùng "
                f"{step1_syms} (không bị sửa) từ {_basename(src_path)}{hub_clause}.",
                420,
            )
            suggested_check = _clean_text(
                f"Ưu tiên rất thấp — bạn có thể bỏ qua trước trừ khi thay đổi ở "
                f"{_basename(src_path)} tác động toàn module.",
                320,
            )
        elif hub_unrelated_downstream and via_hub and hub_out_hop is not None:
            out_syms = _format_symbol_list(hub_out_hop.imported_symbols)
            changed_note = f" ({_format_symbol_list(src_syms, 2)})" if src_syms else ""
            reason_text = _clean_text(
                f"Đi qua cầu nối trung tâm {_basename(via_hub)}: "
                f"{_basename(hub_out_hop.to_path)} chỉ lấy {out_syms} từ {_basename(via_hub)}, "
                f"không trực tiếp lấy phần vừa sửa{changed_note} của {_basename(src_path)}.",
                420,
            )
            suggested_check = _clean_text(
                f"Ưu tiên thấp — file này dùng thành phần khác trong file tổng hợp "
                f"{_basename(via_hub)}; chỉ cần xem nếu thay đổi ở {_basename(src_path)} "
                f"làm đổi hành vi toàn cục của {_basename(via_hub)}.",
                320,
            )
        else:
            reason_text = _clean_text(
                f"Ảnh hưởng gián tiếp qua {distance} bước từ {_basename(src_path)}{hub_clause}. "
                "Nên kiểm tra chặng đầu tiên để xác nhận thay đổi có thực sự truyền tới đây không.",
                420,
            )
            if role.is_test:
                suggested_check = _clean_text(
                    f"Cân nhắc chạy lại: pytest {path}"
                    if path.endswith(".py")
                    else (
                        f"Cân nhắc chạy lại bộ test {_basename(path)} "
                        f"nếu {first_target} đổi hành vi."
                    ),
                    320,
                )
            else:
                suggested_check = _clean_text(
                    f"Kiểm tra Bước 1 ({_basename(src_path)} → {first_target}) trước; nếu "
                    f"{first_target} không đổi cách hoạt động thì {_basename(path)} ít ảnh hưởng.",
                    320,
                )

        indirect_details.append(
            ImpactedFileDetail(
                path=path,
                source_path=src_path,
                relation="indirect",
                distance=distance,
                is_test=role.is_test,
                impact_strength=ind_strength,  # type: ignore[arg-type]
                role_label=role.role_label,
                role_category=role.role_category,
                purpose_summary=role.purpose_summary,
                top_symbols=role.top_symbols,
                imported_symbols=last_syms,
                matched_changed_symbols=[],
                source_changed_symbols=src_syms,
                reason_text=reason_text,
                suggested_check=suggested_check,
                evidence_line=effective_line,
                evidence_context=evidence_context,
                usage_lines=usage_lines,
                hop_steps=hop_steps[:16],
                via_hub=via_hub,
            )
        )

    indirect_details.sort(
        key=lambda item: (
            strength_order[item.impact_strength],
            item.distance,
            item.via_hub is not None,
            item.path,
        )
    )
    indirect_details = indirect_details[:MAX_INDIRECT_DETAILS]
    covered = {d.path for d in direct_details} | {d.path for d in indirect_details}
    extra_details: list[ImpactedFileDetail] = []
    for ch in changes:
        for dep in [*ch.direct_dependents, *ch.indirect_dependents]:
            if (
                dep in covered
                or len(direct_details) + len(indirect_details) + len(extra_details) >= 240
            ):
                continue
            covered.add(dep)
            role = get_role(dep)
            rel: str = "direct" if dep in ch.direct_dependents else "indirect"
            extra_details.append(
                ImpactedFileDetail(
                    path=dep,
                    source_path=ch.path,
                    relation=rel,  # type: ignore[arg-type]
                    distance=1
                    if rel == "direct"
                    else max(2, len(ch.indirect_chains.get(dep, [])) - 1),
                    is_test=role.is_test,
                    impact_strength="medium",
                    role_label=role.role_label,
                    role_category=role.role_category,
                    purpose_summary=role.purpose_summary,
                    top_symbols=role.top_symbols,
                    imported_symbols=[],
                    matched_changed_symbols=[],
                    source_changed_symbols=[s.name for s in ch.changed_symbols][:20],
                    reason_text=_clean_text(
                        f"Phụ thuộc {'trực tiếp' if rel == 'direct' else 'gián tiếp'} "
                        f"từ {_basename(ch.path)}.",
                        420,
                    ),
                    suggested_check=_clean_text(
                        f"Kiểm tra tương thích với thay đổi ở {_basename(ch.path)}.",
                        320,
                    ),
                )
            )
    return ([*direct_details, *indirect_details, *extra_details], hub_paths)


def build_impact_edge_facts(
    changes: list[CommitChange],
    impact_summary: ImpactSummary,
    target_graph: ExplorerGraph,
    old_graph: ExplorerGraph | None,
    target_sources: Mapping[str, str],
    old_sources: Mapping[str, str] | None = None,
    parse_javascript: Callable[[str], ParsedFile] | None = None,
) -> tuple[list[ImpactEdgeFact], set[tuple[str, str]]]:
    """Collect exact (upstream -> consumer) import facts for every relevant direct/indirect hop.

    Returns (edge_facts, relevant_consumer_upstream_pairs) so raw evidence excludes unrelated edges.
    """
    old_sources = old_sources or {}
    changed_paths = set(impact_summary.changed) | {c.path for c in changes}

    edge_line_map: dict[tuple[str, str], int | None] = {}
    for g in (target_graph, old_graph):
        if g is None:
            continue
        for edge in g.edges:
            if edge.kind == "imports" and edge.source_path != edge.target_path:
                key = (edge.source_path, edge.target_path)
                line = edge.evidence.line_start if edge.evidence else None
                if key not in edge_line_map or (edge_line_map[key] is None and line is not None):
                    edge_line_map[key] = line

    # Collect ONLY edges that directly touch a changed file or sit on an observed propagation chain
    ordered_pairs: list[tuple[str, str]] = []  # (upstream, consumer)
    seen_pairs: set[tuple[str, str]] = set()

    def add_pair(upstream: str, consumer: str) -> None:
        if upstream == consumer or (upstream, consumer) in seen_pairs:
            return
        seen_pairs.add((upstream, consumer))
        ordered_pairs.append((upstream, consumer))

    # 1. Direct edges into changed files first (highest priority)
    for consumer, upstream in sorted(edge_line_map):
        if upstream in changed_paths:
            add_pair(upstream, consumer)
    # 2. All hops along per-file indirect chains
    for ch in changes:
        for dep in ch.direct_dependents:
            add_pair(ch.path, dep)
        for seq in ch.indirect_chains.values():
            for idx in range(len(seq) - 1):
                add_pair(seq[idx], seq[idx + 1])
    # 3. All hops along global impact summary chains
    for seq in impact_summary.paths.values():
        for idx in range(len(seq) - 1):
            add_pair(seq[idx], seq[idx + 1])

    all_files = (
        set(target_sources.keys())
        | set(old_sources.keys())
        | {n.path for n in target_graph.nodes if n.kind == "file"}
    )
    if old_graph is not None:
        all_files |= {n.path for n in old_graph.nodes if n.kind == "file"}
    source_roots = python_source_roots(all_files)
    parsed_cache: dict[str, ParsedFile | None] = {}

    def get_source(p: str) -> str | None:
        return target_sources.get(p) if p in target_sources else old_sources.get(p)

    facts: list[ImpactEdgeFact] = []
    for upstream, consumer in ordered_pairs[:MAX_EDGE_FACTS]:
        line = edge_line_map.get((consumer, upstream))
        src_text = get_source(consumer)
        parsed = _parse_source(consumer, src_text, parse_javascript, parsed_cache)
        matched_imports, syms, _, _, _ = _imports_targeting(
            consumer, upstream, parsed, line, all_files, source_roots
        )
        effective_line = line or (matched_imports[0].line if matched_imports else None)
        snippet = ""
        if src_text and effective_line is not None:
            if contains_recognized_secret(src_text):
                snippet = REDACTED_PLACEHOLDER
            else:
                lines = src_text.splitlines()
                if 1 <= effective_line <= len(lines):
                    snippet = _clean_text(lines[effective_line - 1].strip(), 200)
        facts.append(
            ImpactEdgeFact(
                source_path=upstream,
                target_path=consumer,
                line=effective_line,
                imported_symbols=syms[:20],
                snippet=snippet,
            )
        )

    consumer_upstream_pairs = {(consumer, upstream) for upstream, consumer in seen_pairs}
    return (facts, consumer_upstream_pairs)


def validate_impact_ai_explanation(raw: dict, allowed_paths: set[str]) -> dict:
    """Validate structured AI deep impact explanation; reject unsafe text and hallucinated paths."""
    if not isinstance(raw, dict):
        raise ValueError("provider_invalid_output")

    def clean_str(field: str, min_len: int, max_len: int) -> str:
        val = raw.get(field)
        if not isinstance(val, str):
            raise ValueError("provider_invalid_output")
        text = val.strip()
        if not min_len <= len(text) <= max_len or not safe_output(text):
            raise ValueError("provider_invalid_output")
        return text

    role_summary = clean_str("role_summary", 4, 360)
    why_impacted = clean_str("why_impacted", 4, 600)
    risk_assessment = raw.get("risk_assessment")
    if risk_assessment not in {"high", "medium", "low"}:
        raise ValueError("provider_invalid_output")
    risk_reason = clean_str("risk_reason", 4, 420)

    def clean_list(field: str, *, min_len: int = 0, max_len: int = 6) -> list[str]:
        val = raw.get(field)
        if not isinstance(val, list):
            raise ValueError("provider_invalid_output")
        cleaned: list[str] = []
        for item in val[:max_len]:
            if not isinstance(item, str):
                raise ValueError("provider_invalid_output")
            text = item.strip()
            if not text:
                continue
            if len(text) > 360 or not safe_output(text):
                raise ValueError("provider_invalid_output")
            cleaned.append(text)
        if len(cleaned) < min_len:
            raise ValueError("provider_invalid_output")
        return cleaned

    what_to_test = clean_list("what_to_test", min_len=1, max_len=6)
    limitations = clean_list("limitations", min_len=0, max_len=6)
    raw_paths = raw.get("evidence_paths")
    if not isinstance(raw_paths, list):
        raise ValueError("provider_invalid_output")
    evidence_paths: list[str] = []
    for item in raw_paths:
        if isinstance(item, str) and item in allowed_paths and item not in evidence_paths:
            evidence_paths.append(item)
            if len(evidence_paths) >= 12:
                break

    return {
        "role_summary": role_summary,
        "why_impacted": why_impacted,
        "risk_assessment": risk_assessment,
        "risk_reason": risk_reason,
        "what_to_test": what_to_test,
        "limitations": limitations,
        "evidence_paths": evidence_paths,
    }
