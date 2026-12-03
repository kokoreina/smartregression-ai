"""Repository-specific service boundaries: compose deployables, domain routers, workers.

Pure static analysis over frozen snapshot sources; never executes repository code.
"""

import ast
import posixpath
import re
from pathlib import PurePosixPath

from smartregression.core.architecture_discovery import in_scope

ROUTE_MODULE_DIRS = {"routes", "routers", "controllers", "endpoints"}
SKIP_ROUTE_STEMS = {"__init__", "index", "health", "main", "app", "router", "routes"}


def normalize_build_context(compose_path, service):
    """Resolve a Compose service build context relative to the compose file."""
    build = service.get("build")
    raw = (
        build
        if isinstance(build, str)
        else build.get("context", "")
        if isinstance(build, dict)
        else ""
    )
    if not isinstance(raw, str) or not raw.strip():
        return None
    base = str(PurePosixPath(compose_path).parent)
    base = "" if base == "." else base
    joined = posixpath.normpath(posixpath.join(base, raw.strip()))
    if joined == ".." or joined.startswith("../"):
        return None
    return "" if joined in {"", "."} else joined.rstrip("/") + "/"


def _compose_category(name, ctx_prefix, clean):
    lower = name.casefold()
    if re.search(r"(?:front|web|ui|client|portal)", lower):
        return "frontend"
    if re.search(r"(?:worker|job|sync|consumer|cron|scheduler)", lower):
        return "worker"
    if re.search(r"(?:gateway|proxy|ingress|nginx|caddy|traefik)", lower):
        return "infrastructure"
    pkg = ctx_prefix + "package.json"
    if pkg in clean and any(k in clean[pkg] for k in ('"react"', '"next"', '"vue"')):
        return "frontend"
    return "backend"


def promote_compose_services(
    path,
    services,
    clean,
    scopes,
    components,
    node,
    connect,
    evidence,
):
    """Promote compose services with `build:` into named application services in overview."""
    compose_apps = {}
    for raw_name, service in services.items():
        if not isinstance(service, dict):
            continue
        name = str(raw_name)
        ctx_prefix = normalize_build_context(path, service)
        if ctx_prefix is None:
            continue
        matched = None
        for cat in ("backend", "frontend", "worker"):
            if (ctx_prefix, cat) in scopes:
                matched = scopes[(ctx_prefix, cat)]
                break
        if matched is None and ctx_prefix:
            nested = [
                key
                for (root, _cat), key in scopes.items()
                if root.startswith(ctx_prefix) and key in components
            ]
            if len(set(nested)) == 1:
                matched = nested[0]
        if matched is not None and matched in components:
            components[matched].label = name[:100]
            components[matched].unit_kind = "application"
            proof = evidence(path, re.escape(name))
            if (
                proof not in components[matched].evidence_ids
                and len(components[matched].evidence_ids) < 12
            ):
                components[matched].evidence_ids.append(proof)
            compose_apps[name] = matched
            continue
        has_context_files = bool(
            clean if not ctx_prefix else any(p.startswith(ctx_prefix) for p in clean)
        )
        if not has_context_files:
            continue
        category = _compose_category(name, ctx_prefix, clean)
        app_key = node(
            "compose-app:" + path + ":" + name,
            category,
            name[:100],
            "Docker service",
            path,
            re.escape(name),
            basis="configuration",
            role=(f"Service triển khai khai báo qua build trong {path}; chưa xác minh đang chạy."),
        )
        components[app_key].unit_kind = "application"
        compose_apps[name] = app_key

    for raw_name, service in services.items():
        name = str(raw_name)
        if name not in compose_apps or not isinstance(service, dict):
            continue
        dependencies = service.get("depends_on", [])
        if isinstance(dependencies, (list, dict)):
            for raw_dep in dependencies:
                dep = str(raw_dep)
                if dep in compose_apps:
                    connect(
                        compose_apps[name],
                        compose_apps[dep],
                        f"Phụ thuộc dịch vụ {dep}"[:100],
                        "configuration",
                        path,
                        re.escape(dep),
                        condition=(
                            "Theo depends_on trong Compose; chưa xác minh luồng mạng runtime."
                        ),
                    )
    return compose_apps


def _domain_name(path):
    stem = PurePosixPath(path).stem
    cleaned = re.sub(
        r"(?:[._-]?(?:routes?|routers?|controllers?|endpoints?))$", "", stem, flags=re.I
    )
    cleaned = re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", cleaned or stem)
    cleaned = re.sub(r"[_\s]+", "-", cleaned).strip("-").lower()
    return cleaned or stem.lower()


def _extract_route_prefixes(path, content):
    prefixes = []
    if path.endswith(".py"):
        for m in re.finditer(r"APIRouter\s*\([^)]*prefix\s*=\s*[\"'](/[^\"']+)[\"']", content):
            prefixes.append(m[1])
        for m in re.finditer(
            r"@\w+\.(?:get|post|put|patch|delete)\s*\(\s*[\"'](/[^\"']+)[\"']", content
        ):
            prefixes.append(m[1])
    else:
        for m in re.finditer(
            r"\b(?:router|app)\.(?:use|get|post|put|patch|delete)\s*\(\s*[\"'](/[^\"']+)[\"']",
            content,
        ):
            prefixes.append(m[1])
    seen = []
    for p in prefixes:
        if p not in seen:
            seen.append(p)
    return seen


JS_SOURCE_EXT = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")
SKIP_SUBMOD_DIRS = {
    "assets",
    "public",
    "fonts",
    "locales",
    "styles",
    "css",
    "types",
    "typings",
    "dist",
    "build",
    "docs",
    "doc",
    "vendor",
    "third_party",
}
_JS_IMPORT_RE = re.compile(
    r"""(?:import\s+(?:[\w*{}\s,]+\s+from\s+)?|export\s+[\w*{}\s,]+\s+from\s+|"""
    r"""import\s*\(\s*|require\s*\(\s*)["'](\.[^"']+)["']"""
)


def _resolve_js_target(parent, src, pool):
    if not isinstance(src, str) or not src.startswith(".") or "\0" in src:
        return None
    resolved = posixpath.normpath(posixpath.join(parent, src))
    candidates = [
        resolved,
        *(resolved + ext for ext in (".mjs", ".cjs", ".js", ".ts", ".tsx", ".jsx", ".mts")),
        *(resolved + "/index" + ext for ext in (".mjs", ".cjs", ".js", ".ts", ".tsx", ".jsx")),
    ]
    if resolved.endswith((".js", ".mjs")):
        stem = resolved.rsplit(".", 1)[0]
        candidates.extend([stem + ".ts", stem + ".tsx", stem + ".mts"])
    for candidate in candidates:
        if candidate in pool:
            return candidate
    return None


def _build_static_imports(text, clean, syntax):
    """Map each source file to the set of repository files it statically imports."""
    py_modules = {}
    for p in clean:
        if not p.endswith(".py"):
            continue
        parts = list(PurePosixPath(p).parts)
        mod_parts = (
            parts[:-1] if parts[-1] == "__init__.py" else [*parts[:-1], PurePosixPath(p).stem]
        )
        for start in range(len(mod_parts)):
            name = ".".join(mod_parts[start:])
            if name and name not in py_modules:
                py_modules[name] = p

    imports = {}
    for p, content in clean.items():
        targets = set()
        if p.endswith(".py"):
            try:
                tree = ast.parse(content)
            except SyntaxError, ValueError, RecursionError:
                tree = None
            if tree is not None:
                for stmt in ast.walk(tree):
                    if isinstance(stmt, ast.Import):
                        for alias in stmt.names:
                            if alias.name in py_modules:
                                targets.add(py_modules[alias.name])
                    elif isinstance(stmt, ast.ImportFrom) and stmt.module:
                        if stmt.module in py_modules:
                            targets.add(py_modules[stmt.module])
                        for alias in stmt.names:
                            full = stmt.module + "." + alias.name
                            if full in py_modules:
                                targets.add(py_modules[full])
        elif p.endswith(JS_SOURCE_EXT):
            parent = str(PurePosixPath(p).parent)
            specs = [
                b.get("source")
                for b in syntax.get(p, {}).get("bindings", [])
                if isinstance(b.get("source"), str)
            ]
            specs.extend(syntax.get(p, {}).get("imports", []))
            specs.extend(m[1] for m in _JS_IMPORT_RE.finditer(text.get(p, "")))
            for src in specs:
                target = _resolve_js_target(parent, src, clean)
                if target and target != p:
                    targets.add(target)
        if targets:
            imports[p] = targets
    return imports


def _reachable_files(start_files, imports, *, max_depth=3):
    visited = set(start_files)
    frontier = set(start_files)
    for _ in range(max_depth):
        nxt = set()
        for f in frontier:
            for target in imports.get(f, ()):
                if target not in visited:
                    visited.add(target)
                    nxt.add(target)
        if not nxt:
            break
        frontier = nxt
    return visited


def discover_domain_services(
    clean,
    text,
    syntax,
    scopes,
    declared_roots,
    components,
    edges,
    proofs,
    logical_modules,
    file_to_stores,
    file_to_modules,
    registrations,
    node,
    connect,
):
    """Split modular monolith backends into logical domain services and wire real imports.

    Only splits a backend when it owns at least two distinct route modules, so small
    single-file backends stay compact.
    """
    imports = _build_static_imports(text, clean, syntax)

    # 1. Detect background workers in workers/ directories.
    workers = {}
    for path, content in text.items():
        parts = [p.casefold() for p in PurePosixPath(path).parts]
        stem = PurePosixPath(path).stem.casefold()
        if "workers" not in parts or stem in {"__init__", "index"}:
            continue
        if not path.endswith((".py", ".js", ".ts")):
            continue
        if re.search(
            r"(?:if\s+__name__\s*==|def\s+(?:main|run|poll|sync)\s*\(|while\s+True:|setInterval\s*\()",
            content,
        ):
            wkey = node(
                "worker:" + path,
                "worker",
                ("Worker " + PurePosixPath(path).stem)[:100],
                "Background worker",
                path,
                role=f"Tác vụ nền phát hiện tại {path}; chưa xác minh đang chạy.",
            )
            components[wkey].unit_kind = "application"
            workers[wkey] = path

    # 2. Collect route modules per backend scope.
    def backend_for(path):
        candidates = [
            (len(root), key)
            for (root, cat), key in scopes.items()
            if cat == "backend" and path.startswith(root)
        ]
        if candidates:
            return max(candidates)[1]
        pkg_root = max((r for r in declared_roots if in_scope(path, r)), key=len, default="")
        pkg_backends = [
            key
            for (root, cat), key in scopes.items()
            if cat == "backend" and in_scope(root.rstrip("/"), pkg_root)
        ]
        return pkg_backends[0] if len(set(pkg_backends)) == 1 else None

    by_backend = {}
    for path, content in text.items():
        if not path.endswith((".py", ".js", ".ts")):
            continue
        parts = [p.casefold() for p in PurePosixPath(path).parts[:-1]]
        stem = PurePosixPath(path).stem.casefold()
        if stem in SKIP_ROUTE_STEMS:
            continue
        is_route_dir = bool(set(parts) & ROUTE_MODULE_DIRS)
        is_py_router = path.endswith(".py") and bool(re.search(r"\bAPIRouter\s*\(", content))
        is_js_router = path.endswith((".js", ".ts")) and bool(
            re.search(r"\b(?:express\.)?Router\s*\(", content)
        )
        if not (is_route_dir and (is_py_router or is_js_router)):
            continue
        actor = backend_for(path)
        if not actor or actor not in components:
            continue
        domain = _domain_name(path)
        prefixes = _extract_route_prefixes(path, content)
        by_backend.setdefault(actor, {}).setdefault(domain, {"files": [], "prefixes": []})
        by_backend[actor][domain]["files"].append(path)
        for pref in prefixes:
            if pref not in by_backend[actor][domain]["prefixes"]:
                by_backend[actor][domain]["prefixes"].append(pref)

    # 3. Promote route domains into logical services when a backend has >= 2 domains.
    domain_files = {}
    split_roots = set()
    for actor, domains in by_backend.items():
        if len(domains) < 2:
            continue
        for (root, cat), key in scopes.items():
            if cat == "backend" and key == actor:
                pkg_root = max(
                    (r for r in declared_roots if in_scope(root.rstrip("/"), r)),
                    key=len,
                    default="",
                )
                split_roots.add(pkg_root)
        ordered = sorted(
            domains.items(),
            key=lambda kv: (-len(kv[1]["prefixes"]), kv[0]),
        )[:10]
        for domain, info in ordered:
            primary_file = sorted(info["files"])[0]
            route_hint = info["prefixes"][0] if info["prefixes"] else f"/{domain}"
            svc_key = node(
                "domain:" + actor + ":" + domain,
                "backend",
                ("Service " + domain)[:100],
                "Logical service",
                primary_file,
                r"(?:APIRouter|Router)\s*\(",
                role=(
                    f"Nhóm nghiệp vụ {domain} suy luận từ router {primary_file} "
                    f"({route_hint}); chưa phải service triển khai riêng."
                ),
            )
            logical_modules.add(svc_key)
            domain_files[svc_key] = info["files"]
            edge_label = route_hint[:60] if info["prefixes"] else f"Định tuyến {domain}"[:60]
            connect(
                actor,
                svc_key,
                edge_label,
                "request",
                primary_file,
                r"(?:APIRouter|Router)\s*\(",
                protocol="HTTP",
                condition="Định tuyến nội bộ từ API entrypoint tới module router.",
            )
            for pref in info["prefixes"]:
                registrations.append((actor, pref, primary_file))

    # 4. Wire domain services, workers, and backend entrypoints via static imports.
    def wire_from(source_key, start_files):
        reached = _reachable_files(start_files, imports, max_depth=4)
        for f in sorted(reached):
            for store_key, label, kind, pattern in file_to_stores.get(f, ()):
                if store_key in components and store_key != source_key:
                    connect(
                        source_key,
                        store_key,
                        label,
                        kind,
                        f,
                        pattern,
                        condition="Liên kết theo import tĩnh tới tầng kết nối dữ liệu/dịch vụ.",
                    )
            for mod_key in file_to_modules.get(f, ()):
                if mod_key in components and mod_key != source_key:
                    connect(
                        source_key,
                        mod_key,
                        f"Dùng {components[mod_key].label}"[:100],
                        "integration",
                        f,
                        condition="Phụ thuộc import tĩnh nội bộ.",
                    )

    for svc_key, files in domain_files.items():
        wire_from(svc_key, files)

    for wkey, wpath in workers.items():
        wire_from(wkey, [wpath])

    for (_root, cat), actor in scopes.items():
        if cat != "backend" or actor not in components:
            continue
        entry_files = [
            proofs[eid].path
            for eid in components[actor].evidence_ids
            if eid in proofs and proofs[eid].path in clean
        ]
        if entry_files:
            reached = _reachable_files(entry_files, imports, max_depth=3)
            for f in sorted(reached):
                for mod_key in file_to_modules.get(f, ()):
                    if mod_key in components and mod_key != actor:
                        connect(
                            actor,
                            mod_key,
                            f"Tích hợp {components[mod_key].label}"[:100],
                            "integration",
                            f,
                            condition="Phụ thuộc import tĩnh từ API entrypoint.",
                        )
    return split_roots


def _submodule_category(sub):
    low = sub.casefold()
    if low in {"bin", "cli", "cmd", "commands"}:
        return "cli"
    if low in {"ui", "views", "pages", "components", "overlay", "frontend", "web"}:
        return "frontend"
    if low in {"storage", "db", "store", "database", "models", "repositories"}:
        return "database"
    if low in {"extract", "renderers", "parser", "analysis", "pipeline", "explainer", "engine"}:
        return "pipeline"
    return "backend"


def discover_package_modules(
    text,
    clean,
    syntax,
    declared_roots,
    split_roots,
    components,
    proofs,
    logical_modules,
    file_to_stores,
    node,
    connect,
):
    """Build cross-package import links and internal module graphs for non-router packages.

    Covers CLI toolkits, libraries, and monorepo packages (like Archify or sqlparse)
    when real static imports exist between distinct structural modules.
    """
    imports = _build_static_imports(text, clean, syntax)
    if not imports:
        return

    def owner_root(path):
        return max((r for r in declared_roots if in_scope(path, r)), key=len, default="")

    priority = {
        "frontend": 0,
        "backend": 1,
        "cli": 2,
        "mobile": 3,
        "worker": 4,
        "pipeline": 5,
        "library": 6,
    }

    def primary_component(root):
        candidates = []
        for c in components.values():
            if c.environment != "application" or c.id in logical_modules:
                continue
            if not c.evidence_ids or c.evidence_ids[0] not in proofs:
                continue
            p = proofs[c.evidence_ids[0]].path
            if owner_root(p) == root and c.category in priority:
                candidates.append((priority[c.category], c.id))
        return min(candidates)[1] if candidates else None

    # A. Cross-package static import links across monorepo packages.
    cross_links = {}
    for src_file, targets in imports.items():
        r1 = owner_root(src_file)
        for tgt_file in targets:
            r2 = owner_root(tgt_file)
            if r1 == r2:
                continue
            c1, c2 = primary_component(r1), primary_component(r2)
            if c1 and c2 and c1 != c2:
                cross_links.setdefault((c1, c2), []).append((src_file, tgt_file))
    for (c1, c2), pairs in sorted(cross_links.items()):
        src_file, tgt_file = sorted(pairs)[0]
        stem = PurePosixPath(tgt_file).stem
        connect(
            c1,
            c2,
            f"Import {stem}"[:60],
            "integration",
            src_file,
            re.escape(stem),
            condition="Phụ thuộc import tĩnh giữa hai package trong repository.",
        )

    # B. Within-package structural submodule graph for packages not split by web routers.
    roots_to_scan = sorted((set(declared_roots) | {""}) - set(split_roots))
    multi_pkg = len(declared_roots) > 1
    for root in roots_to_scan:
        owned = sorted(
            p for p in text if owner_root(p) == root and p.endswith((".py", *JS_SOURCE_EXT))
        )
        if len(owned) < 2:
            continue

        rel_paths = {p: (p[len(root) + 1 :] if root else p) for p in owned}
        first_dirs = [
            PurePosixPath(rel).parts[0]
            for rel in rel_paths.values()
            if len(PurePosixPath(rel).parts) >= 2
        ]
        peel = ""
        if first_dirs:
            top_dir = max(set(first_dirs), key=first_dirs.count)
            nested_count = sum(1 for rel in rel_paths.values() if rel.startswith(top_dir + "/"))
            if nested_count >= max(2, int(len(owned) * 0.7)):
                peel = top_dir + "/"

        file_sub = {}
        sub_files = {}
        for p, rel in rel_paths.items():
            trimmed = rel[len(peel) :] if peel and rel.startswith(peel) else rel
            parts = PurePosixPath(trimmed).parts
            if len(parts) >= 2:
                sub = parts[0]
                is_dir_sub = True
            else:
                stem = PurePosixPath(trimmed).stem
                if stem in {"__init__", "index", "main"}:
                    continue
                sub = stem
                is_dir_sub = False
            if sub.casefold() in SKIP_SUBMOD_DIRS:
                continue
            file_sub[p] = (sub, is_dir_sub)
            sub_files.setdefault(sub, []).append(p)

        edge_pairs = {}
        for src_file, targets in imports.items():
            if src_file not in file_sub:
                continue
            s1, d1 = file_sub[src_file]
            for tgt_file in targets:
                if tgt_file not in file_sub:
                    continue
                s2, d2 = file_sub[tgt_file]
                if s1 != s2 and (d1 or d2):
                    edge_pairs.setdefault((s1, s2), []).append((src_file, tgt_file))

        connected_subs = {s for pair in edge_pairs for s in pair}
        if len(connected_subs) < 2 or not edge_pairs:
            continue

        degree = {sub: sum(1 for a, b in edge_pairs if sub in (a, b)) for sub in connected_subs}
        kept_subs = sorted(connected_subs, key=lambda s: (-degree[s], s))[:8]
        kept_set = set(kept_subs)

        pkg_name = root.rsplit("/", 1)[-1] if root else ""
        sub_nodes = {}
        for sub in kept_subs:
            rep_file = sorted(sub_files[sub])[0]
            label = (f"{pkg_name} · {sub}" if (pkg_name and multi_pkg) else f"Module {sub}")[:100]
            skey = node(
                "submod:" + root + ":" + sub,
                _submodule_category(sub),
                label,
                "Logical module",
                rep_file,
                role=(
                    f"Module cấu trúc `{sub}` suy luận từ import tĩnh trong "
                    f"{root or 'dự án chính'}; chưa phải service triển khai riêng."
                ),
            )
            logical_modules.add(skey)
            sub_nodes[sub] = skey

        in_deg = {s: sum(1 for _, b in edge_pairs if b == s and _ in kept_set) for s in kept_set}
        entries = [s for s in kept_subs if in_deg[s] == 0] or [kept_subs[0]]
        owner_comp = primary_component(root)
        if owner_comp and owner_comp in components:
            for entry in entries[:2]:
                rep_file = sorted(sub_files[entry])[0]
                connect(
                    owner_comp,
                    sub_nodes[entry],
                    f"Điểm vào {entry}"[:60],
                    "integration",
                    rep_file,
                    condition="Tổ chức module bên trong package theo cấu trúc mã nguồn.",
                )

        for (s1, s2), pairs in sorted(edge_pairs.items()):
            if s1 not in kept_set or s2 not in kept_set:
                continue
            src_file, tgt_file = sorted(pairs)[0]
            stems = sorted({PurePosixPath(t).stem for _, t in pairs})
            hint = ", ".join(stems[:2])
            connect(
                sub_nodes[s1],
                sub_nodes[s2],
                f"Import {hint}"[:60],
                "integration",
                src_file,
                re.escape(PurePosixPath(tgt_file).stem),
                condition="Phụ thuộc import tĩnh nội bộ giữa hai module.",
            )

        for sub in kept_subs:
            for f in sub_files[sub]:
                for store_key, label, kind, pattern in file_to_stores.get(f, ()):
                    if store_key in components and store_key != sub_nodes[sub]:
                        connect(
                            sub_nodes[sub],
                            store_key,
                            label,
                            kind,
                            f,
                            pattern,
                            condition="Liên kết từ module tới kết nối dữ liệu/dịch vụ.",
                        )
