"""Versioned selected-source web policy and JSON parser facts; repository text is data."""

from dataclasses import asdict
from pathlib import PurePosixPath

from smartregression.core.explorer.parsing import (
    CallFact,
    ImportFact,
    ParsedFile,
    SymbolFact,
    call_js_parser,
    is_js_ts_path,
    is_supported_code_path,
)
from smartregression.core.explorer.python import parse_python
from smartregression.core.git.snapshots import validate_snapshot_paths
from smartregression.core.retrieval.exclusions import contains_recognized_secret, exclusion_reason

PROFILE = "web-selected-sources/2"
DOC_NAMES = {
    "readme.md",
    "pyproject.toml",
    "package.json",
    "tsconfig.json",
    "setup.cfg",
    "dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "compose.yaml",
    "compose.yml",
    "skills-index.yaml",
    "skill.md",
    "requirements.txt",
}


def candidate_path(path):
    validate_snapshot_paths([path])
    # Apply forbidden/evaluation path checks even to config/doc extensions.
    probe = str(PurePosixPath(path).with_suffix(".py"))
    reason = exclusion_reason(probe, b"")
    if reason in {"forbidden_path", "evaluation_data"}:
        return False
    return (
        is_supported_code_path(path)
        or PurePosixPath(path).name.casefold() in DOC_NAMES
        or (
            path.startswith(("docs/", "workflows/"))
            and path.endswith((".md", ".json", ".yaml", ".yml"))
        )
    )


def selected_manifest(entries):
    code, docs, skipped = [], [], []
    code_bytes = doc_bytes = 0

    def priority(entry):
        path = entry.path
        name = PurePosixPath(path).name.casefold()
        return (
            0
            if path.casefold() == "readme.md"
            else 1
            if name == "skills-index.yaml"
            else 2
            if name in {"package.json", "pyproject.toml"}
            else 3
            if path.startswith("workflows/")
            else 4,
            path,
        )

    for entry in sorted(entries, key=priority):
        is_code = is_supported_code_path(entry.path)
        if is_code and len(code) < 2000 and code_bytes + entry.size <= 16_000_000:
            code.append(entry)
            code_bytes += entry.size
        elif not is_code and len(docs) < 40 and doc_bytes + entry.size <= 512_000:
            docs.append(entry)
            doc_bytes += entry.size
        else:
            skipped.append(entry.path)
    return docs + code, skipped


def parse_record(path, raw, parse_javascript):
    if b"\0" in raw:
        return {"source": None, "facts": None, "reason": "binary"}
    try:
        content = raw.decode("utf-8", errors="strict")
    except UnicodeError:
        return {"source": None, "facts": None, "reason": "encoding"}
    if contains_recognized_secret(content):
        return {"source": None, "facts": None, "reason": "recognized_secret"}
    if is_supported_code_path(path):
        probe = str(PurePosixPath(path).with_suffix(".py")) if is_js_ts_path(path) else path
        reason = exclusion_reason(probe, raw)
        if reason:
            return {"source": None, "facts": None, "reason": reason}
        try:
            parsed = (
                parse_python(content)
                if path.endswith(".py")
                else call_js_parser(parse_javascript, content, path)
            )
        except ValueError, RecursionError:
            parsed = ParsedFile(syntax_error=True)
        facts = asdict(parsed)
        facts["shadowed"] = {key: sorted(value) for key, value in parsed.shadowed.items()}
    else:
        facts = None
    return {"source": content, "facts": facts, "reason": None}


def unpack_facts(value):
    return ParsedFile(
        **(
            value
            | {
                "symbols": [SymbolFact(**x) for x in value["symbols"]],
                "imports": [
                    ImportFact(**(x | {"bindings": tuple(tuple(b) for b in x["bindings"])}))
                    for x in value["imports"]
                ],
                "calls": [CallFact(**x) for x in value["calls"]],
                "shadowed": {key: set(items) for key, items in value["shadowed"].items()},
                "issues": [tuple(x) for x in value["issues"]],
            }
        )
    )
