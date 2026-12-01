"""Bounded trusted compiler bridge. All source is immutable data, never imported."""

import ast
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from smartregression.adapters.bounded_process import bounded_command
from smartregression.core.architecture_literals import safe_literals


def capture_java(sources):
    import tree_sitter_java
    from tree_sitter import Language, Parser

    parser = Parser(Language(tree_sitter_java.language()))

    def mappings(declaration, raw):
        modifiers = next((c for c in declaration.children if c.type == "modifiers"), None)
        found = []
        for annotation in modifiers.children if modifiers else []:
            name = annotation.child_by_field_name("name")
            if not name:
                continue
            label = raw[name.start_byte : name.end_byte].decode().rsplit(".", 1)[-1]
            if not label.endswith("Mapping"):
                continue
            values = []
            pending = list(annotation.children)
            while pending:
                item = pending.pop()
                if item.type == "element_value_pair":
                    key = item.child_by_field_name("key")
                    if key and raw[key.start_byte : key.end_byte] not in {b"value", b"path"}:
                        continue
                if item.type == "string_literal":
                    try:
                        value = json.loads(raw[item.start_byte : item.end_byte])
                        if isinstance(value, str) and value.startswith("/"):
                            values.append(value)
                    except ValueError:
                        pass
                pending.extend(item.children)
            found.append((label, values or [""]))
        return found

    result = {}
    for path, source in sources.items():
        if not path.endswith(".java"):
            continue
        raw = source.encode()
        tree = parser.parse(raw)
        annotations, routes, calls = [], [], []
        pending = [tree.root_node]
        partial = False
        count = 0
        while pending:
            item = pending.pop()
            count += 1
            if count > 100000:
                partial = True
                break
            if item.type in {"annotation", "marker_annotation"}:
                name = item.child_by_field_name("name")
                if name:
                    label = raw[name.start_byte : name.end_byte].decode().rsplit(".", 1)[-1]
                    annotations.append(label)
                    if label.endswith("Mapping"):
                        routes.append({"kind": label, "line": item.start_point.row + 1})
            if item.type == "method_invocation" and len(calls) < 2000:
                name = item.child_by_field_name("name")
                if name:
                    calls.append(
                        {
                            "callee": raw[name.start_byte : name.end_byte].decode(),
                            "kind": "call",
                            "line": item.start_point.row + 1,
                            "end": item.end_point.row + 1,
                        }
                    )
            if item.type == "class_declaration":
                base = [p for _, paths in mappings(item, raw) for p in paths] or [""]
                body = item.child_by_field_name("body")
                for method in body.children if body else []:
                    if method.type != "method_declaration":
                        continue
                    for kind, paths in mappings(method, raw):
                        for prefix in base:
                            for suffix in paths:
                                routes.append(
                                    {
                                        "kind": kind,
                                        "path": prefix.rstrip("/") + "/" + suffix.lstrip("/"),
                                        "line": method.start_point.row + 1,
                                    }
                                )
            pending.extend(reversed(item.children))
        result[path] = {
            "annotations": annotations[:2000],
            "routes": routes[:2000],
            "calls": calls,
            "syntax_errors": int(tree.root_node.has_error),
            "partial": partial,
            "extractor": "java-ast/1",
        }
    return result


def capture_syntax(sources):
    python = capture_java(sources) if any(p.endswith(".java") for p in sources) else {}
    for path, value in sources.items():
        if not path.endswith(".py"):
            continue
        try:
            calls, partial = [], False
            for item in ast.walk(ast.parse(value)):
                if not isinstance(item, ast.Call):
                    continue
                if len(calls) == 2000:
                    partial = True
                    break
                calls.append(
                    {
                        "callee": ast.unparse(item.func),
                        "kind": "call",
                        "line": item.lineno,
                        "end": item.end_lineno,
                    }
                )
            python[path] = {"calls": calls, "partial": partial, "syntax_errors": 0}
        except SyntaxError, ValueError, RecursionError:
            python[path] = {"calls": [], "syntax_errors": 1}
    javascript = {
        p: s
        for p, s in sources.items()
        if p.endswith((".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"))
    }
    if not javascript:
        return safe_literals(python)
    node = shutil.which("node")
    if not node:
        raise ValueError("diagram_runtime_unavailable")
    root = Path(__file__).resolve().parents[4] / "var/architecture-syntax"
    if any(p.is_symlink() or p.is_junction() for p in (root, *root.parents)):
        raise ValueError("unsafe_workspace")
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root) as directory:
        source = Path(directory) / "sources.json"
        source.write_text(json.dumps(javascript, ensure_ascii=False), "utf-8")
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP"}
        }
        raw = bounded_command(
            [
                node,
                "--max-old-space-size=512",
                str(Path(__file__).with_suffix(".mjs")),
                str(source),
            ],
            60,
            8_000_000,
            env=env,
        )
        return safe_literals(python | json.loads(raw))
