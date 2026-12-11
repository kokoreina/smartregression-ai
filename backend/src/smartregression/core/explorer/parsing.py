"""Parser-neutral facts; adapters may parse syntax but never execute repository code."""

import inspect
from collections.abc import Callable
from dataclasses import dataclass, field

JS_TS_EXTENSIONS = (".js", ".jsx", ".ts", ".tsx")
SUPPORTED_CODE_EXTENSIONS = (".py", *JS_TS_EXTENSIONS)


def is_js_ts_path(path: str) -> bool:
    return path.casefold().endswith(JS_TS_EXTENSIONS)


def is_supported_code_path(path: str) -> bool:
    return path.casefold().endswith(SUPPORTED_CODE_EXTENSIONS)


def call_js_parser(
    parse_javascript: Callable[..., ParsedFile], source: str, path: str = ""
) -> ParsedFile:
    """Invoke a JS/TS parser adapter, passing path when supported for TS/TSX grammar selection."""
    try:
        params = list(inspect.signature(parse_javascript).parameters.values())
        accepts_path = len(params) >= 2 or any(
            p.kind == inspect.Parameter.VAR_POSITIONAL for p in params
        )
    except (ValueError, TypeError):
        accepts_path = False
    if accepts_path:
        return parse_javascript(source, path)
    return parse_javascript(source)


@dataclass(frozen=True)
class SymbolFact:
    name: str
    kind: str
    start: int
    end: int


@dataclass(frozen=True)
class ImportFact:
    reference: str
    line: int
    bindings: tuple[tuple[str, str], ...] = ()
    scope: str | None = None
    module_name: str | None = None


@dataclass(frozen=True)
class CallFact:
    caller: str | None
    expression: str
    line: int


@dataclass
class ParsedFile:
    symbols: list[SymbolFact] = field(default_factory=list)
    imports: list[ImportFact] = field(default_factory=list)
    calls: list[CallFact] = field(default_factory=list)
    exports: dict[str, str] = field(default_factory=dict)
    issues: list[tuple[str, int]] = field(default_factory=list)
    syntax_error: bool = False
    shadowed: dict[str, set[str]] = field(default_factory=dict)
    scope_parents: dict[str, str] = field(default_factory=dict)
    scope_kinds: dict[str, str] = field(default_factory=dict)
