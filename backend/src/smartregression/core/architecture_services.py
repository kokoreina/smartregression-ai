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


def find_compose_service_line(
    content: str, service_name: str, subpattern: str | None = None
) -> int | None:
    """Return 1-based line of `subpattern` strictly inside `service_name`'s Compose block."""
    if not content or not service_name:
        return None
    lines = content.splitlines()
    in_services = False
    services_indent = -1
    service_key_indent: int | None = None
    svc_start = None
    svc_indent = -1
    svc_re = re.compile(rf"^(\s*){re.escape(service_name)}\s*:")
    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if not in_services:
            if re.match(r"^\s*services\s*:", line):
                in_services = True
                services_indent = indent
            continue
        if indent <= services_indent:
            break
        if service_key_indent is None:
            service_key_indent = indent
        if svc_start is None:
            if indent == service_key_indent and svc_re.match(line):
                svc_start = idx
                svc_indent = indent
        else:
            if indent <= svc_indent:
                break
            if subpattern and re.search(subpattern, line, re.I):
                return idx
    if svc_start is not None and not subpattern:
        return svc_start
    return None


_CACHE_PATTERNS = (
    (r"(?:^|[-_./])redis(?:$|[0-9:_.-])", "Redis Cache"),
    (r"(?:^|[-_./])valkey(?:$|[0-9:_.-])", "Valkey Cache"),
    (r"(?:^|[-_./])memcached(?:$|[0-9:_.-])", "Memcached Cache"),
    (r"(?:^|[-_./])dragonfly(?:$|[0-9:_.-])", "Dragonfly Cache"),
    (r"(?:^|[-_./])keydb(?:$|[0-9:_.-])", "KeyDB Cache"),
    (r"(?:^|[-_./])elasticache(?:$|[0-9:_.-])", "ElastiCache"),
)
_DB_PATTERNS = (
    (r"(?:^|[-_./])mongo(?:db)?(?:$|[0-9:_.-])", "MongoDB"),
    (r"(?:^|[-_./])postgres(?:ql)?(?:$|[0-9:_.-])", "PostgreSQL"),
    (r"(?:^|[-_./])mysql(?:$|[0-9:_.-])", "MySQL"),
    (r"(?:^|[-_./])mariadb(?:$|[0-9:_.-])", "MariaDB"),
    (r"(?:^|[-_./])elastic(?:search)?(?:$|[0-9:_.-])", "Elasticsearch"),
    (r"(?:^|[-_./])opensearch(?:$|[0-9:_.-])", "OpenSearch"),
    (r"(?:^|[-_./])cassandra(?:$|[0-9:_.-])", "Cassandra"),
    (r"(?:^|[-_./])dynamodb(?:$|[0-9:_.-])", "DynamoDB"),
    (r"(?:^|[-_./])clickhouse(?:$|[0-9:_.-])", "ClickHouse"),
    (r"(?:^|[-_./])cockroach(?:db)?(?:$|[0-9:_.-])", "CockroachDB"),
)
_MQ_PATTERNS = (
    (r"(?:^|[-_./])rabbit(?:mq)?(?:$|[0-9:_.-])", "RabbitMQ"),
    (r"(?:^|[-_./])kafka(?:$|[0-9:_.-])", "Kafka"),
    (r"(?:^|[-_./])redpanda(?:$|[0-9:_.-])", "Redpanda"),
    (r"(?:^|[-_./])nats(?:$|[0-9:_.-])", "NATS"),
    (r"(?:^|[-_./])activemq(?:$|[0-9:_.-])", "ActiveMQ"),
    (r"(?:^|[-_./])pulsar(?:$|[0-9:_.-])", "Pulsar"),
)
_GATEWAY_PATTERNS = (
    (r"(?:^|[-_./])nginx(?:$|[0-9:_.-])", "Nginx"),
    (r"(?:^|[-_./])haproxy(?:$|[0-9:_.-])", "HAProxy"),
    (r"(?:^|[-_./])envoy(?:$|[0-9:_.-])", "Envoy"),
    (r"(?:^|[-_./])traefik(?:$|[0-9:_.-])", "Traefik"),
    (r"(?:^|[-_./])kong(?:$|[0-9:_.-])", "Kong Gateway"),
    (r"(?:^|[-_./])caddy(?:$|[0-9:_.-])", "Caddy"),
    (r"(?:^|[-_./])(?:alb|nlb|elb|load[-_]?balancer)(?:$|[0-9:_.-])", "ALB / Load Balancer"),
    (r"(?:^|[-_./])(?:api[-_]?gateway|ingress|reverse[-_]?proxy)(?:$|[0-9:_.-])", "API Gateway"),
)


def _is_cache_tech(technology: str) -> bool:
    low = technology.casefold()
    return any(k in low for k in ("cache", "redis", "memcached", "valkey", "dragonfly", "keydb"))


def _infer_infra_store_or_broker(name: str, image: str = "") -> tuple[str, str] | None:
    """Detect cache, database, message broker, or gateway/ALB from Compose name or image."""
    image_base = image.split("/")[-1].casefold() if image else ""
    name_low = name.casefold()
    for target in (image_base, name_low):
        if not target:
            continue
        for pattern, tech in _CACHE_PATTERNS:
            if re.search(pattern, target):
                return "database", tech
        for pattern, tech in _DB_PATTERNS:
            if re.search(pattern, target):
                return "database", tech
        for pattern, tech in _MQ_PATTERNS:
            if re.search(pattern, target):
                return "messaging", tech
        for pattern, tech in _GATEWAY_PATTERNS:
            if re.search(pattern, target):
                return "infrastructure", tech
    return None


def _detect_proxy_tech_from_context(ctx_prefix: str, clean: dict) -> str | None:
    """Inspect build context files to recognize Nginx, HAProxy, Envoy, Traefik, or Caddy."""
    if not ctx_prefix:
        return None
    for path, content in clean.items():
        if not path.startswith(ctx_prefix):
            continue
        low_name = PurePosixPath(path).name.casefold()
        if "nginx" in low_name or low_name.endswith(".conf.template") and "proxy_pass" in content:
            return "Nginx"
        if low_name == "dockerfile":
            if re.search(r"^\s*FROM\s+\S*nginx", content, flags=re.I | re.M):
                return "Nginx"
            if re.search(r"^\s*FROM\s+\S*haproxy", content, flags=re.I | re.M):
                return "HAProxy"
            if re.search(r"^\s*FROM\s+\S*envoy", content, flags=re.I | re.M):
                return "Envoy"
            if re.search(r"^\s*FROM\s+\S*traefik", content, flags=re.I | re.M):
                return "Traefik"
            if re.search(r"^\s*FROM\s+\S*caddy", content, flags=re.I | re.M):
                return "Caddy"
        if "haproxy" in low_name:
            return "HAProxy"
        if "envoy" in low_name:
            return "Envoy"
        if "traefik" in low_name:
            return "Traefik"
    return None


def _nginx_volume_paths(service: dict | None, compose_path: str) -> set[str]:
    if not isinstance(service, dict):
        return set()
    base = str(PurePosixPath(compose_path).parent)
    base = "" if base == "." else base
    mounted: set[str] = set()
    for item in service.get("volumes", []) or []:
        raw = (
            item
            if isinstance(item, str)
            else item.get("source", "")
            if isinstance(item, dict)
            else ""
        )
        if not isinstance(raw, str) or not raw.strip():
            continue
        host_part = raw.split(":", 1)[0].strip()
        if (
            not host_part
            or host_part.startswith("/")
            or "/" not in host_part
            and "." not in host_part
        ):
            continue
        joined = posixpath.normpath(posixpath.join(base, host_part))
        if joined and not joined.startswith("../"):
            mounted.add(joined)
    return mounted


def _extract_nginx_proxy_targets(
    ctx_prefix: str,
    clean: dict,
    candidate_names: set[str],
    own_name: str,
    *,
    service: dict | None = None,
    compose_path: str = "",
) -> list[tuple[str, str, int]]:
    """Extract (target_service, config_path, line) from nginx proxy_pass & upstream blocks."""
    mounted = _nginx_volume_paths(service, compose_path)
    is_nginx_service = "nginx" in own_name.casefold() or (
        isinstance(service, dict) and "nginx" in str(service.get("image", "")).casefold()
    )
    if not ctx_prefix and not mounted and not is_nginx_service:
        return []
    found: list[tuple[str, str, int]] = []
    seen: set[str] = set()
    cand_norm = {
        re.sub(r"[-_]+", "", cand.casefold()): cand for cand in candidate_names if cand != own_name
    }

    def match_candidate(raw_host: str) -> str | None:
        raw_low = raw_host.strip().casefold()
        host = re.sub(r"_(?:host|url|addr|service|upstream)$", "", raw_low)
        for probe in (raw_low, host):
            if probe in candidate_names and probe != own_name:
                return probe
            norm = re.sub(r"[-_]+", "", probe)
            if norm in cand_norm:
                return cand_norm[norm]
        return None

    for path, content in sorted(clean.items()):
        low_name = PurePosixPath(path).name.casefold()
        in_ctx = bool(ctx_prefix) and path.startswith(ctx_prefix)
        in_vol = any(path == m or path.startswith(m.rstrip("/") + "/") for m in mounted)
        in_nginx_cfg = is_nginx_service and (
            "nginx" in path.casefold() and low_name.endswith((".conf", ".template"))
        )
        if not (in_ctx or in_vol or in_nginx_cfg):
            continue
        if "proxy_pass" not in content and "upstream" not in content:
            continue
        # 1. Direct proxy_pass targets (including upstream names like api_gateway -> api-gateway)
        for match in re.finditer(
            r"proxy_pass\s+https?://(?:[^/\s:@]+@)?(?:\$\{?([A-Za-z0-9_]+)\}?|([a-zA-Z0-9_.-]+))",
            content,
            flags=re.I,
        ):
            cand = match_candidate(match.group(1) or match.group(2) or "")
            if cand and cand not in seen:
                seen.add(cand)
                line = content[: match.start()].count("\n") + 1
                found.append((cand, path, line))
        # 2. Upstream server directives (`server api-gateway:8000;`)
        for match in re.finditer(
            r"^\s*server\s+([a-zA-Z0-9_.-]+)(?::\d+)?\b", content, flags=re.I | re.M
        ):
            cand = match_candidate(match.group(1) or "")
            if cand and cand not in seen:
                seen.add(cand)
                line = content[: match.start()].count("\n") + 1
                found.append((cand, path, line))
    return found


_EXT_TO_LANGUAGE = {
    ".go": "Go",
    ".rs": "Rust",
    ".py": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".jsx": "JavaScript",
    ".java": "Java",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".php": "PHP",
    ".cs": "C#",
    ".rb": "Ruby",
    ".cpp": "C++",
    ".cc": "C++",
    ".c": "C",
    ".swift": "Swift",
    ".dart": "Dart",
    ".ex": "Elixir",
    ".exs": "Elixir",
}
_DOCKERFILE_LANG_RE = (
    (r"^\s*FROM\s+\S*(?:golang|\bgo):", "Go"),
    (r"^\s*FROM\s+\S*python", "Python"),
    (r"^\s*FROM\s+\S*(?:node|bun|deno)", "JavaScript"),
    (r"^\s*FROM\s+\S*(?:openjdk|eclipse-temurin|amazoncorretto|maven|gradle|java)", "Java"),
    (r"^\s*FROM\s+\S*php", "PHP"),
    (r"^\s*FROM\s+\S*rust", "Rust"),
    (r"^\s*FROM\s+\S*dotnet", "C#"),
    (r"^\s*FROM\s+\S*ruby", "Ruby"),
)


def _detect_language_from_context(ctx_prefix: str, clean: dict) -> str | None:
    """Detect dominant programming language from source files or Dockerfile in a build context."""
    if not ctx_prefix:
        return None
    counts: dict[str, int] = {}
    dockerfile_lang: str | None = None
    for path, content in clean.items():
        if not path.startswith(ctx_prefix):
            continue
        rel = path[len(ctx_prefix) :]
        parts = PurePosixPath(rel).parts
        if any(
            p.casefold() in {"node_modules", "vendor", "dist", "build", "target"} for p in parts
        ):
            continue
        low_name = PurePosixPath(path).name.casefold()
        if low_name == "dockerfile" and dockerfile_lang is None:
            for pattern, lang in _DOCKERFILE_LANG_RE:
                if re.search(pattern, content, flags=re.I | re.M):
                    dockerfile_lang = lang
                    break
        if low_name == "go.mod":
            counts["Go"] = counts.get("Go", 0) + 5
        elif low_name == "cargo.toml":
            counts["Rust"] = counts.get("Rust", 0) + 5
        elif low_name in {"pom.xml", "build.gradle", "build.gradle.kts"}:
            counts["Java"] = counts.get("Java", 0) + 5
        elif low_name == "composer.json":
            counts["PHP"] = counts.get("PHP", 0) + 5
        elif low_name in {"requirements.txt", "pyproject.toml"}:
            counts["Python"] = counts.get("Python", 0) + 3
        elif low_name == "gemfile":
            counts["Ruby"] = counts.get("Ruby", 0) + 5
        elif low_name.endswith(".csproj"):
            counts["C#"] = counts.get("C#", 0) + 5
        else:
            ext = PurePosixPath(path).suffix.casefold()
            lang = _EXT_TO_LANGUAGE.get(ext)
            if lang:
                # Ignore static frontend JS bundles when backend files exist in same service.
                weight = (
                    1
                    if lang == "JavaScript"
                    and any(p.casefold() in {"static", "public", "assets"} for p in parts)
                    else 2
                )
                counts[lang] = counts.get(lang, 0) + weight
    if counts:
        # Prefer TypeScript over plain JavaScript when TS files exist.
        if counts.get("TypeScript", 0) >= 2 and counts.get("TypeScript", 0) >= counts.get(
            "JavaScript", 0
        ):
            return "TypeScript"
        return max(counts.items(), key=lambda kv: (kv[1], kv[0]))[0]
    return dockerfile_lang


def _compose_category(name, ctx_prefix, clean, image=""):
    lower = name.casefold()
    if re.search(
        r"(?:^|[-_.])(external|mock|stub|simulator|sandbox|thirdparty|third-party)(?:$|[-_.])",
        lower,
    ):
        lang_tech = _detect_language_from_context(ctx_prefix, clean)
        proxy_tech = _detect_proxy_tech_from_context(ctx_prefix, clean)
        return "external", lang_tech or proxy_tech or "External Service"
    inferred = _infer_infra_store_or_broker(name, image)
    if inferred is not None:
        return inferred
    proxy_tech = _detect_proxy_tech_from_context(ctx_prefix, clean)
    lang_tech = _detect_language_from_context(ctx_prefix, clean)
    if re.search(r"(?:front|web|ui|client|portal)", lower):
        if proxy_tech and lang_tech == "JavaScript":
            return "frontend", f"{proxy_tech} · JS"
        if proxy_tech and lang_tech == "TypeScript":
            return "frontend", f"{proxy_tech} · TS"
        return "frontend", proxy_tech or lang_tech or "Docker service"
    if proxy_tech is not None:
        return "infrastructure", proxy_tech
    if re.search(r"(?:worker|job|sync|consumer|cron|scheduler|dispatch|processor)", lower):
        return "worker", lang_tech or "Docker service"
    if re.search(r"(?:gateway|proxy|ingress|nginx|caddy|traefik|alb|balancer)", lower):
        return "infrastructure", "API Gateway"
    pkg = ctx_prefix + "package.json"
    if pkg in clean and any(k in clean[pkg] for k in ('"react"', '"next"', '"vue"')):
        return "frontend", lang_tech or "JavaScript"
    return "backend", lang_tech or "Docker service"


def _extract_compose_env_refs(service: dict, candidate_names: set[str], own_name: str) -> list[str]:
    """Find other Compose service names referenced in a service's environment variables."""
    env = service.get("environment")
    values: list[str] = []
    if isinstance(env, dict):
        for k, v in env.items():
            values.append(f"{k}={v}" if v is not None else str(k))
    elif isinstance(env, list):
        for item in env:
            if isinstance(item, str):
                values.append(item)
    if not values:
        return []
    blob = "\n".join(values)
    found: list[str] = []
    for target in sorted(candidate_names):
        if target == own_name or len(target) < 2:
            continue
        # Match host/URL/token references like http://catalogue:8080, REDIS_HOST=redis, mongodb://mongodb
        pattern = (
            rf"(?:://|=|@|\bhost\b\s*[:=]\s*|\burl\b\s*[:=]\s*){re.escape(target)}(?:[:/,\s\"']|$)"
        )
        if re.search(pattern, blob, flags=re.I):
            found.append(target)
    return found


def _infer_context_from_name_or_image(name: str, image: str, clean: dict) -> str | None:
    """Match an image-only Compose service to its matching top-level source directory in repo."""
    top_dirs = {p.split("/", 1)[0] for p in clean if "/" in p}
    if not top_dirs:
        return None
    candidates = [name.strip().casefold()]
    if image:
        img_tail = image.split("/")[-1].split(":", 1)[0].strip().casefold()
        if img_tail:
            candidates.append(img_tail)
    for cand in candidates:
        for d in sorted(top_dirs):
            if d.casefold() == cand:
                return d + "/"
    for cand in candidates:
        if len(cand) < 4:
            continue
        suffix = "-" + cand
        matches = [d for d in sorted(top_dirs) if d.casefold().endswith(suffix)]
        if len(matches) == 1:
            return matches[0] + "/"
    return None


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
    """Promote compose deployables and their referenced DBs/brokers into overview services."""
    compose_apps = {}
    compose_ctx: dict[str, str] = {}
    image_infra: dict[str, tuple[str, str]] = {}
    for raw_name, service in services.items():
        if not isinstance(service, dict):
            continue
        name = str(raw_name)
        image = str(service.get("image", "") or "")
        ctx_prefix = normalize_build_context(path, service)
        if ctx_prefix is None:
            ctx_prefix = _infer_context_from_name_or_image(name, image, clean)
            if ctx_prefix is None:
                inferred = _infer_infra_store_or_broker(name, image)
                if inferred is not None:
                    image_infra[name] = inferred
                continue
        compose_ctx[name] = ctx_prefix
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
        category, tech = _compose_category(name, ctx_prefix, clean, image=image)
        existing_app = next(
            (
                key
                for key, comp in components.items()
                if comp.environment == "application" and comp.label.casefold() == name.casefold()
            ),
            None,
        )
        if existing_app is not None:
            proof = evidence(path, re.escape(name))
            if (
                proof not in components[existing_app].evidence_ids
                and len(components[existing_app].evidence_ids) < 12
            ):
                components[existing_app].evidence_ids.append(proof)
            if components[existing_app].technology == "Docker service" and tech != "Docker service":
                components[existing_app].technology = tech
                components[existing_app].category = category
            compose_apps[name] = existing_app
            continue
        app_key = node(
            "compose-app:" + name.casefold(),
            category,
            name[:100],
            tech,
            path,
            re.escape(name),
            basis="configuration",
            role=(
                f"Cơ sở dữ liệu {tech} khai báo trong {path}; chưa xác minh đang chạy."
                if category == "database"
                else f"Hàng đợi thông điệp {tech} khai báo trong {path}; chưa xác minh đang chạy."
                if category == "messaging"
                else f"Service triển khai khai báo qua build trong {path}; chưa xác minh đang chạy."
            ),
        )
        components[app_key].unit_kind = "application"
        compose_apps[name] = app_key

    # Promote image-only Cache / DB / Message Broker / Gateway services connected to app services.
    all_names = set(compose_apps) | set(image_infra)
    referenced_infra: set[str] = set()
    for raw_name, service in services.items():
        name = str(raw_name)
        if not isinstance(service, dict):
            continue
        deps = service.get("depends_on", [])
        dep_list = [str(d) for d in deps] if isinstance(deps, (list, dict)) else []
        if name in compose_apps:
            for dep in dep_list:
                if dep in image_infra:
                    referenced_infra.add(dep)
            for env_dep in _extract_compose_env_refs(service, set(image_infra), name):
                referenced_infra.add(env_dep)
        elif name in image_infra:
            cat, _tech = image_infra[name]
            if cat == "infrastructure" and (
                any(d in compose_apps for d in dep_list)
                or bool(_extract_compose_env_refs(service, set(compose_apps), name))
            ):
                referenced_infra.add(name)

    for infra_name in sorted(referenced_infra):
        category, tech = image_infra[infra_name]
        # Reuse existing application-level store of same technology if uniquely present.
        existing = next(
            (
                key
                for key, comp in components.items()
                if comp.environment == "application"
                and comp.category == category
                and comp.technology.casefold() == tech.casefold()
                and comp.label.casefold() in {infra_name.casefold(), tech.casefold()}
            ),
            None,
        )
        if existing is not None:
            compose_apps[infra_name] = existing
            continue
        infra_role = (
            f"Bộ nhớ đệm (Cache) {tech} dùng bởi các service trong {path}."
            if category == "database" and _is_cache_tech(tech)
            else f"Cơ sở dữ liệu {tech} dùng bởi các service trong {path}."
            if category == "database"
            else f"Message Broker {tech} trung gian sự kiện trong {path}."
            if category == "messaging"
            else f"Cổng điều phối / Reverse Proxy {tech} trong {path}."
        )
        infra_key = node(
            "compose-infra:" + infra_name.casefold(),
            category,
            infra_name[:100],
            tech,
            path,
            re.escape(infra_name),
            basis="configuration",
            role=infra_role,
        )
        components[infra_key].unit_kind = "application"
        compose_apps[infra_name] = infra_key

    def _edge_meta(src_name: str, dep_name: str, source_reason: str) -> tuple[str, str]:
        src_comp = components.get(compose_apps[src_name])
        dep_comp = components.get(compose_apps[dep_name])
        if dep_comp and dep_comp.category == "database":
            if _is_cache_tech(dep_comp.technology):
                return f"Cache · {dep_name}"[:100], "storage"
            return f"DB · {dep_name}"[:100], "storage"
        if dep_comp and dep_comp.category == "messaging":
            return f"Event Bus · {dep_name}"[:100], "message"
        if source_reason == "proxy" or (
            src_comp
            and (
                src_comp.category == "infrastructure"
                or src_comp.technology in {"Nginx", "HAProxy", "Envoy", "Traefik", "Caddy"}
            )
        ):
            return f"HTTP Proxy → {dep_name}"[:100], "request"
        if src_comp and src_comp.category == "frontend":
            return f"HTTP/REST → {dep_name}"[:100], "request"
        if source_reason == "env":
            return f"HTTP/REST → {dep_name}"[:100], "request"
        if dep_comp and dep_comp.category in {"backend", "worker"}:
            return f"HTTP/REST → {dep_name}"[:100], "request"
        return f"Phụ thuộc {dep_name}"[:100], "configuration"

    compose_raw = clean.get(path, "")
    for raw_name, service in services.items():
        name = str(raw_name)
        if name not in compose_apps or not isinstance(service, dict):
            continue
        seen_deps: set[str] = set()
        ctx_prefix = compose_ctx.get(name, "")
        # Run Nginx proxy_pass / upstream evidence FIRST so nginx.conf is the primary proof
        # for `HTTP Proxy -> ...` edges instead of being shadowed by Compose `depends_on`.
        for dep, cfg_path, cfg_line in _extract_nginx_proxy_targets(
            ctx_prefix, clean, all_names, name, service=service, compose_path=path
        ):
            if dep in compose_apps and dep != name and dep not in seen_deps:
                seen_deps.add(dep)
                label, kind = _edge_meta(name, dep, "proxy")
                connect(
                    compose_apps[name],
                    compose_apps[dep],
                    label,
                    kind,
                    cfg_path,
                    re.escape(dep),
                    condition=(
                        "Theo cấu hình proxy_pass trong Nginx; chưa xác minh luồng mạng runtime."
                    ),
                    line=cfg_line,
                )
        dependencies = service.get("depends_on", [])
        if isinstance(dependencies, (list, dict)):
            for raw_dep in dependencies:
                dep = str(raw_dep)
                if dep in compose_apps and dep != name and dep not in seen_deps:
                    seen_deps.add(dep)
                    label, kind = _edge_meta(name, dep, "depends_on")
                    dep_line = find_compose_service_line(
                        compose_raw, name, rf"\b{re.escape(dep)}\b"
                    )
                    connect(
                        compose_apps[name],
                        compose_apps[dep],
                        label,
                        kind,
                        path,
                        re.escape(dep),
                        condition=(
                            "Theo depends_on trong Compose; chưa xác minh luồng mạng runtime."
                        ),
                        line=dep_line,
                    )
        for dep in _extract_compose_env_refs(service, all_names, name):
            if dep in compose_apps and dep != name and dep not in seen_deps:
                seen_deps.add(dep)
                label, kind = _edge_meta(name, dep, "env")
                dep_line = find_compose_service_line(compose_raw, name, rf"\b{re.escape(dep)}\b")
                connect(
                    compose_apps[name],
                    compose_apps[dep],
                    label,
                    kind,
                    path,
                    re.escape(dep),
                    condition=(
                        "Theo biến môi trường trong Compose; chưa xác minh luồng mạng runtime."
                    ),
                    line=dep_line,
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


def _resolve_py_import(
    src_file: str, mod_name: str, py_modules: dict[str, list[str]]
) -> str | None:
    """Resolve a Python module import preferring files inside the same service/package."""
    candidates = [c for c in py_modules.get(mod_name, ()) if c != src_file]
    if not candidates:
        return None
    src_parts = PurePosixPath(src_file).parts
    src_top = src_parts[0] if len(src_parts) > 1 else ""
    same_top = [
        c
        for c in candidates
        if src_top and len(PurePosixPath(c).parts) > 1 and PurePosixPath(c).parts[0] == src_top
    ]
    if same_top:

        def _shared_depth(cand: str) -> tuple[int, int, str]:
            c_parts = PurePosixPath(cand).parts
            shared = 0
            for a, b in zip(src_parts[:-1], c_parts[:-1], strict=False):
                if a == b:
                    shared += 1
                else:
                    break
            return (-shared, len(c_parts), cand)

        return min(same_top, key=_shared_depth)
    if len(src_parts) > 1:
        # Cross-service Python import is only legitimate when the import explicitly names
        # the target's top-level directory (e.g. `from shared.db import ...`), never for
        # generic sibling names like `app.db.connection` or `connection`.
        first_mod = mod_name.split(".", 1)[0]
        explicit = [
            c
            for c in candidates
            if len(PurePosixPath(c).parts) > 1 and PurePosixPath(c).parts[0] == first_mod
        ]
        if explicit:
            return min(explicit)
        return None
    return min(candidates)


def _build_static_imports(text, clean, syntax):
    """Map each source file to the set of repository files it statically imports."""
    py_modules: dict[str, list[str]] = {}
    for p in clean:
        if not p.endswith(".py"):
            continue
        parts = list(PurePosixPath(p).parts)
        mod_parts = (
            parts[:-1] if parts[-1] == "__init__.py" else [*parts[:-1], PurePosixPath(p).stem]
        )
        for start in range(len(mod_parts)):
            name = ".".join(mod_parts[start:])
            if name:
                py_modules.setdefault(name, []).append(p)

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
                            resolved = _resolve_py_import(p, alias.name, py_modules)
                            if resolved:
                                targets.add(resolved)
                    elif isinstance(stmt, ast.ImportFrom) and stmt.module:
                        resolved = _resolve_py_import(p, stmt.module, py_modules)
                        if resolved:
                            targets.add(resolved)
                        for alias in stmt.names:
                            full = stmt.module + "." + alias.name
                            resolved_full = _resolve_py_import(p, full, py_modules)
                            if resolved_full:
                                targets.add(resolved_full)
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


def _store_tech_family(technology: str) -> str | None:
    low = technology.casefold()
    for family, keywords in (
        ("redis", ("redis", "valkey", "elasticache", "dragonfly", "keydb")),
        ("memcached", ("memcached",)),
        ("mongodb", ("mongo",)),
        ("postgresql", ("postgres",)),
        ("mysql", ("mysql", "mariadb")),
        ("elasticsearch", ("elastic", "opensearch")),
        ("rabbitmq", ("rabbit",)),
        ("kafka", ("kafka", "redpanda")),
        ("nats", ("nats",)),
    ):
        if any(k in low for k in keywords):
            return family
    return None


def reconcile_overview_components(components: dict, edges: dict, proofs: dict) -> dict[str, str]:
    """Deduplicate Compose/language/shared-store duplicates and disambiguate identical labels.

    Returns a mapping of dropped_id -> kept_id for any merged components.
    """
    merged_into: dict[str, str] = {}

    def _resolve(cid: str) -> str:
        seen: set[str] = set()
        while cid in merged_into and cid not in seen:
            seen.add(cid)
            cid = merged_into[cid]
        return cid

    def _merge(keep_id: str, drop_id: str, *, upgrade_tech: bool = False) -> None:
        keep_id = _resolve(keep_id)
        drop_id = _resolve(drop_id)
        if keep_id == drop_id or keep_id not in components or drop_id not in components:
            return
        keep = components[keep_id]
        drop = components[drop_id]
        generic_techs = {
            "Docker service",
            "Java",
            "Python",
            "JavaScript",
            "TypeScript",
            "Go",
            "PHP",
            "Ruby",
            "Rust",
            "C#",
        }
        if (
            upgrade_tech
            and keep.technology in generic_techs
            and drop.technology not in {"Docker service", keep.technology}
            and (keep.technology == "Docker service" or drop.technology not in generic_techs)
        ):
            keep.technology = drop.technology
            if keep.category == "library" and drop.category != "library":
                keep.category = drop.category
        for eid in drop.evidence_ids:
            if eid not in keep.evidence_ids and len(keep.evidence_ids) < 12:
                keep.evidence_ids.append(eid)
        merged_into[drop_id] = keep_id
        del components[drop_id]

    _WRAPPER_ROOT_DIRS = frozenset({"src", "services", "microservices", "apps", "packages"})
    _NOISE_PACKAGE_NAMES = frozenset(
        {
            "e2e",
            "end-to-end",
            "end-to-end-tests",
            "load-generator",
            "loadgenerator",
            "load-gen",
            "loadgen",
            "loadtest",
            "load-test",
            "tests",
            "test",
            "benchmarks",
            "benchmark",
            "mocks",
            "fixtures",
            "scripts",
            "demo-stage",
        }
    )

    def _service_slug(raw: str) -> str:
        text = re.sub(r"^(?:dịch vụ|package|phần dự án|service)\s+", "", raw.strip(), flags=re.I)
        text = re.sub(r"[-_]?services?$", "", text.strip(), flags=re.I)
        return re.sub(r"[^a-z0-9]+", "-", text.casefold()).strip("-")

    def _singular_slug(slug: str) -> str:
        if len(slug) > 3 and slug.endswith("s") and not slug.endswith(("ss", "us", "is")):
            return slug[:-1]
        return slug

    def _evidence_top_dirs(comp) -> set[str]:
        dirs: set[str] = set()
        for eid in comp.evidence_ids:
            ev = proofs.get(eid)
            if not ev or not ev.path or "/" not in ev.path:
                continue
            parts = [p.casefold() for p in ev.path.split("/")[:-1] if p]
            if not parts:
                continue
            if parts[0] in _WRAPPER_ROOT_DIRS and len(parts) >= 2:
                dirs.add(parts[1])
            else:
                dirs.add(parts[0])
        return dirs

    # Pass A: Merge Compose service nodes with language-detected services
    # whose evidence files live inside the same `<service_name>/` or `src/<service_name>/` folder,
    # or whose normalized service slug matches (e.g. `Dịch vụ cart` / `cart-service` <-> `cart`).
    compose_placeholders = [
        cid
        for cid, comp in list(components.items())
        if comp.environment == "application"
        and comp.basis == "configuration"
        and comp.category in {"backend", "frontend", "worker", "infrastructure"}
    ]
    for cid in compose_placeholders:
        if cid not in components:
            continue
        comp = components[cid]
        svc_name = comp.label.strip().casefold()
        svc_slug = _service_slug(comp.label)
        for other_id, other in list(components.items()):
            if other_id == cid or other_id not in components:
                continue
            if other.environment != "application":
                continue
            if other.category not in {"backend", "frontend", "worker", "infrastructure", "library"}:
                continue
            if other.technology in {"Docker service", "Logical module", "Logical service"}:
                continue
            other_slug = _service_slug(other.label)
            top_dirs = _evidence_top_dirs(other)
            dir_match = False
            if len(top_dirs) == 1:
                only_dir = next(iter(top_dirs))
                only_dir_slug = _service_slug(only_dir)
                dir_match = (
                    only_dir == svc_name
                    or (
                        svc_slug
                        and (
                            only_dir_slug == svc_slug
                            or _singular_slug(only_dir_slug) == _singular_slug(svc_slug)
                        )
                    )
                    or (len(svc_name) >= 4 and only_dir.endswith("-" + svc_name))
                )
            slug_match = bool(
                svc_slug
                and other_slug
                and (
                    other_slug == svc_slug or _singular_slug(other_slug) == _singular_slug(svc_slug)
                )
            )
            if dir_match or slug_match:
                _merge(cid, other_id, upgrade_tech=True)

    # Drop root aggregator `Package Dự án chính` and non-runtime test/e2e/loadgen packages
    # when multiple real runtime microservices exist on Overview.
    app_service_count = sum(
        1
        for comp in components.values()
        if comp.environment == "application"
        and comp.category in {"backend", "frontend", "worker", "infrastructure"}
    )
    if app_service_count >= 2:
        for cid, comp in list(components.items()):
            if comp.environment != "application":
                continue
            stripped = _strip_service_prefix(comp.label)
            norm_slug = _service_slug(comp.label)
            top_dirs = _evidence_top_dirs(comp)
            is_root_agg = comp.category == "library" and comp.label.strip().casefold() in {
                "package dự án chính",
                "dự án chính",
            }
            is_noise_pkg = (
                stripped in _NOISE_PACKAGE_NAMES
                or norm_slug in _NOISE_PACKAGE_NAMES
                or (
                    comp.category in {"library", "tooling", "cli"}
                    and bool(top_dirs & _NOISE_PACKAGE_NAMES)
                )
            )
            if is_root_agg or is_noise_pkg:
                del components[cid]
                for eid, edge in list(edges.items()):
                    if edge.source == cid or edge.target == cid:
                        del edges[eid]

    # Pass B: Merge code-detected stores (e.g. 2x `Redis` from server.js) into a single shared
    # Compose infrastructure container of the same tech family (e.g. `redis` / `Redis Cache`).
    compose_infra_by_family: dict[str, list[str]] = {}
    for cid, comp in list(components.items()):
        if comp.environment != "application" or comp.basis != "configuration":
            continue
        if comp.category not in {"database", "messaging"}:
            continue
        fam = _store_tech_family(comp.technology)
        if fam:
            compose_infra_by_family.setdefault(fam, []).append(cid)

    for fam, targets in compose_infra_by_family.items():
        if len(targets) != 1:
            continue
        keep_id = targets[0]
        if keep_id not in components:
            continue
        for cid, comp in list(components.items()):
            if cid == keep_id or cid not in components:
                continue
            if comp.environment != "application" or comp.basis != "source":
                continue
            if comp.category not in {"database", "messaging"}:
                continue
            if _store_tech_family(comp.technology) == fam:
                _merge(keep_id, cid)

    # Rewrite and deduplicate edges after merges.
    if merged_into:
        new_edges: dict = {}
        seen_triples: dict[tuple[str, str, str], str] = {}
        for eid, edge in list(edges.items()):
            src = _resolve(edge.source)
            tgt = _resolve(edge.target)
            if src == tgt or src not in components or tgt not in components:
                continue
            if src != edge.source or tgt != edge.target:
                edge = edge.model_copy(update={"source": src, "target": tgt})
            triple = (src, tgt, edge.kind)
            if triple in seen_triples:
                existing_edge = new_edges[seen_triples[triple]]
                for ev_id in edge.evidence_ids:
                    if (
                        ev_id not in existing_edge.evidence_ids
                        and len(existing_edge.evidence_ids) < 12
                    ):
                        existing_edge.evidence_ids.append(ev_id)
                continue
            seen_triples[triple] = eid
            new_edges[eid] = edge
        edges.clear()
        edges.update(new_edges)

    # Pass C: Disambiguate any remaining application components sharing an identical label
    # so every node on Overview has a distinctive, explainable name.
    by_label: dict[str, list[str]] = {}
    for cid, comp in components.items():
        if comp.environment == "application":
            by_label.setdefault(comp.label.strip().casefold(), []).append(cid)

    for _norm, cids in by_label.items():
        if len(cids) < 2:
            continue
        used_labels: set[str] = set()
        for idx, cid in enumerate(cids, start=1):
            comp = components[cid]
            callers = sorted(
                {
                    components[e.source].label
                    for e in edges.values()
                    if e.target == cid
                    and e.source in components
                    and components[e.source].environment == "application"
                }
            )
            qualifier = ""
            if callers:
                qualifier = ", ".join(callers[:2])
            else:
                top_dirs = sorted(_evidence_top_dirs(comp))
                if top_dirs:
                    qualifier = top_dirs[0]
                elif comp.technology and comp.technology != comp.label:
                    qualifier = comp.technology
            candidate_label = (
                f"{comp.label} · {qualifier}"[:100] if qualifier else f"{comp.label} #{idx}"[:100]
            )
            if candidate_label.casefold() in used_labels:
                candidate_label = f"{candidate_label} #{idx}"[:100]
            used_labels.add(candidate_label.casefold())
            comp.label = candidate_label

    return merged_into


_SERVICE_SOURCE_EXTS = frozenset(
    {
        ".py",
        ".js",
        ".mjs",
        ".cjs",
        ".ts",
        ".tsx",
        ".jsx",
        ".java",
        ".kt",
        ".go",
        ".php",
        ".cs",
        ".rb",
        ".rs",
        ".properties",
        ".yml",
        ".yaml",
        ".ini",
        ".conf",
    }
)
_HTTP_CLIENT_RE = re.compile(
    r"(?:\brequests\.(?:get|post|put|patch|delete|request)\b"
    r"|\bhttpx\b|\burllib\.request\b|\baiohttp\b"
    r"|\baxios\b|\bfetch\s*\(|\brequest\s*\(|\bgot\s*\(|\bsuperagent\b"
    r"|\bRestTemplate\b|\bWebClient\b|\bFeignClient\b|\bHttpClients?\b|\bCloseableHttpClient\b"
    r"|\bhttp\.(?:Get|Post|NewRequest|Client)\b"
    r"|\bcurl_init\b|\bGuzzleHttp\b|\bHttpClientInterface\b"
    r"|lb://|configserver:https?://|https?://)",
    re.I,
)
_GRPC_CLIENT_RE = re.compile(
    r"(?:\bgrpc\.(?:Dial|insecure_channel|secure_channel|credentials)\b"
    r"|\bManagedChannelBuilder\b|@GrpcClient\b|\bgrpc\.NewClient\b)",
    re.I,
)
_MQ_PRODUCER_RE = re.compile(
    r"(?:\bbasic_publish\b|\bPublisher\b|\bKafkaProducer\b|\bKafkaTemplate\b|\bRabbitTemplate\b"
    r"|\bconvertAndSend\b|\b\w*channel\.sendToQueue\b|\b\w*channel\.publish\b"
    r"|\b\.Publish\s*\(|\bproducer\.send\b)",
    re.I,
)
_MQ_CONSUMER_RE = re.compile(
    r"(?:\bbasic_consume\b|\bKafkaConsumer\b|@KafkaListener\b|@RabbitListener\b"
    r"|\b\w*channel\.consume\b|\b\.Consume\s*\(|\bConsumeWithContext\b|\bSubscriber\b)",
    re.I,
)
_SPRING_DB_PATTERNS = (
    (r"(?:mysql-connector|jdbc:mysql:)", "MySQL", "mysql"),
    (r"(?:org\.postgresql|jdbc:postgresql:)", "PostgreSQL", "postgresql"),
    (
        r"(?:spring-boot-starter-data-mongodb|spring\.data\.mongodb\.uri|mongodb://)",
        "MongoDB",
        "mongodb",
    ),
    (
        r"(?:spring-boot-starter-data-redis|spring\.data\.redis|spring\.redis\.)",
        "Redis Cache",
        "redis",
    ),
)


def _strip_service_prefix(label: str) -> str:
    return re.sub(r"^(?:dịch vụ|package)\s+", "", label.strip(), flags=re.I).strip().casefold()


def _broker_protocol_name(technology: str) -> str:
    low = technology.casefold()
    if "rabbit" in low or "activemq" in low:
        return "AMQP"
    if "kafka" in low or "redpanda" in low:
        return "Kafka"
    if "nats" in low:
        return "NATS"
    if "pulsar" in low:
        return "Pulsar"
    return "MQ"


def discover_inter_service_calls(
    clean: dict[str, str],
    components: dict,
    edges: dict,
    proofs: dict,
    node,
    connect,
    *,
    evidence=None,
) -> None:
    """Detect synchronous (HTTP/REST, gRPC), async (Event Bus Pub/Sub), and manifest DB links."""
    app_comps = {
        cid: comp
        for cid, comp in components.items()
        if comp.environment == "application"
        and comp.technology not in {"Logical service", "Logical module"}
    }
    if len(app_comps) < 2:
        return

    # Map each app service to its candidate root folder prefixes and service name aliases.
    service_dirs: dict[str, set[str]] = {}
    name_to_cid: dict[str, str] = {}
    for cid, comp in app_comps.items():
        if comp.category in {"backend", "frontend", "worker", "infrastructure", "external"}:
            norm = _strip_service_prefix(comp.label)
            aliases = {norm}
            # Register short suffix alias (e.g. spring-petclinic-vets-service -> vets-service).
            parts = norm.split("-")
            if len(parts) >= 3 and parts[-1] in {"service", "server", "gateway", "api"}:
                aliases.add("-".join(parts[-2:]))
            if len(parts) >= 2 and parts[-1] in {"mock", "stub"}:
                aliases.add("-".join(parts[:-1]))
            for alias in aliases:
                if len(alias) >= 2 and alias not in name_to_cid:
                    name_to_cid[alias] = cid
            if comp.category == "external":
                continue
            dirs: set[str] = set()
            wrapper_dirs = {
                "src",
                "services",
                "microservices",
                "apps",
                "packages",
                "modules",
                "external",
                "external-systems",
            }
            for eid in comp.evidence_ids:
                ev = proofs.get(eid)
                if not ev or not ev.path or "/" not in ev.path:
                    continue
                path_parts = ev.path.split("/")
                first = path_parts[0]
                first_low = first.casefold()
                if first_low in wrapper_dirs:
                    if len(path_parts) >= 3:
                        dirs.add(f"{first}/{path_parts[1]}/")
                elif first_low in aliases or (
                    not ev.path.casefold().endswith(("compose.yml", "compose.yaml"))
                    and first_low not in {"k8s", "helm", "deploy", "infra", "docker", "docs"}
                ):
                    dirs.add(first + "/")
            # Also match top-level folder directly named after the service or ending with -<name>.
            top_dirs = {p.split("/", 1)[0] for p in clean if "/" in p}
            for d in sorted(top_dirs):
                d_low = d.casefold()
                if d_low in aliases or (len(norm) >= 4 and d_low.endswith("-" + norm)):
                    dirs.add(d + "/")
            if dirs:
                service_dirs[cid] = dirs

    # Collect non-test source & config files belonging to each service.
    service_files: dict[str, list[tuple[str, str]]] = {}
    service_manifests: dict[str, list[tuple[str, str]]] = {}
    for cid, dirs in service_dirs.items():
        matched_files: list[tuple[str, str]] = []
        matched_manifests: list[tuple[str, str]] = []
        for path, content in sorted(clean.items()):
            if not any(path.startswith(d) for d in dirs):
                continue
            low_path = path.casefold()
            if "/test/" in low_path or "/tests/" in low_path or "/.mvn/" in low_path:
                continue
            name_only = PurePosixPath(path).name.casefold()
            if name_only in {"pom.xml", "build.gradle", "build.gradle.kts"}:
                matched_manifests.append((path, content))
                continue
            if low_path.endswith(("compose.yml", "compose.yaml")):
                continue
            if PurePosixPath(path).suffix.casefold() in _SERVICE_SOURCE_EXTS:
                matched_files.append((path, content))
        if matched_files:
            service_files[cid] = matched_files
        if matched_manifests:
            service_manifests[cid] = matched_manifests

    target_services = {
        name: cid
        for name, cid in name_to_cid.items()
        if app_comps[cid].category in {"backend", "worker", "infrastructure", "external"}
    }

    # 1. Detect synchronous HTTP/REST, lb:// Gateway routes, configserver, and gRPC calls.
    for src_cid, files in service_files.items():
        src_comp = app_comps[src_cid]
        src_name = _strip_service_prefix(src_comp.label)
        if src_comp.category in {"database", "messaging"}:
            continue
        combined = "\n".join(content for _, content in files)
        has_http = bool(_HTTP_CLIENT_RE.search(combined))
        has_grpc = bool(_GRPC_CLIENT_RE.search(combined))
        if not has_http and not has_grpc:
            continue

        seen_targets: set[str] = set()
        for tgt_name, tgt_cid in sorted(
            target_services.items(), key=lambda kv: (-len(kv[0]), kv[0])
        ):
            if tgt_cid == src_cid or tgt_cid in seen_targets or tgt_name == src_name:
                continue
            env_token = re.sub(r"[^a-zA-Z0-9]+", "_", tgt_name).upper()
            url_pat = re.compile(
                rf"(?:https?|lb)://(?:[^/\s:@]+@)?{re.escape(tgt_name)}(?:[:/'\"`\s]|$)",
                re.I,
            )
            env_pat = re.compile(
                rf"\b{re.escape(env_token)}_(?:HOST|URL|ENDPOINT|ADDR|SERVICE|URI)\b",
            )
            grpc_pat = re.compile(
                rf"(?:{re.escape(tgt_name)}:[0-9]{{4,5}}|\b{re.escape(env_token)}_(?:GRPC|ADDR|HOST)\b)",
                re.I,
            )

            hit_path = None
            hit_pattern = None
            hit_line = None
            protocol = None
            for path, content in files:
                grpc_match = (
                    grpc_pat.search(content)
                    if has_grpc and _GRPC_CLIENT_RE.search(content)
                    else None
                )
                if grpc_match:
                    hit_path = path
                    hit_pattern = re.escape(tgt_name)
                    hit_line = content[: grpc_match.start()].count("\n") + 1
                    protocol = "gRPC"
                    break
                url_match = url_pat.search(content)
                if url_match:
                    hit_path = path
                    hit_pattern = re.escape(tgt_name)
                    hit_line = content[: url_match.start()].count("\n") + 1
                    protocol = "HTTP/REST"
                    break
                env_match = env_pat.search(content)
                if env_match:
                    hit_path = path
                    hit_pattern = re.escape(env_token)
                    hit_line = content[: env_match.start()].count("\n") + 1
                    protocol = "HTTP/REST"
                    break

            if not hit_path or not protocol:
                continue
            seen_targets.add(tgt_cid)

            existing_edge = next(
                (
                    e
                    for e in edges.values()
                    if e.source == src_cid
                    and e.target == tgt_cid
                    and e.kind in {"request", "configuration"}
                ),
                None,
            )
            is_proxy = any(
                k in src_comp.technology.casefold()
                for k in ("nginx", "haproxy", "envoy", "traefik", "caddy", "gateway", "alb")
            ) or (
                src_comp.category == "infrastructure"
                and any(k in src_name for k in ("gateway", "nginx", "proxy", "ingress", "alb"))
            )
            tgt_label = app_comps[tgt_cid].label
            edge_label = (
                f"HTTP Proxy → {tgt_label}"[:100] if is_proxy else f"{protocol} → {tgt_label}"[:100]
            )
            if existing_edge is not None:
                existing_edge.label = edge_label
                existing_edge.kind = "request"
                existing_edge.protocol = "HTTP Proxy" if is_proxy else protocol
                existing_edge.condition = (
                    f"Gọi đồng bộ qua {protocol} phát hiện từ mã nguồn ({hit_path}); "
                    "chưa xác minh runtime trace."
                )
                if evidence is not None:
                    proof_id = evidence(hit_path, hit_pattern, line=hit_line)
                    if proof_id in existing_edge.evidence_ids:
                        existing_edge.evidence_ids.remove(proof_id)
                    existing_edge.evidence_ids = [proof_id, *existing_edge.evidence_ids][:12]
                continue
            connect(
                src_cid,
                tgt_cid,
                edge_label,
                "request",
                hit_path,
                hit_pattern,
                protocol="HTTP Proxy" if is_proxy else protocol,
                condition=(
                    f"Gọi đồng bộ qua {protocol} phát hiện từ mã nguồn ({hit_path}); "
                    "chưa xác minh runtime trace."
                ),
                line=hit_line,
            )

    # 2. Detect & refine Asynchronous Event Bus / Message Broker Pub/Sub edges.
    broker_ids = {cid for cid, comp in app_comps.items() if comp.category == "messaging"}
    for broker_id in broker_ids:
        broker = app_comps[broker_id]
        proto = _broker_protocol_name(broker.technology)
        connected_services = {
            e.source if e.target == broker_id else e.target
            for e in edges.values()
            if broker_id in {e.source, e.target}
        }
        # Connect services using KafkaTemplate/@KafkaListener or RabbitTemplate/@RabbitListener
        # even if Compose `depends_on` omitted the broker on the producer/consumer side.
        for src_id, files in service_files.items():
            if src_id in connected_services or src_id == broker_id:
                continue
            combined = "\n".join(content for _, content in files)
            matches_proto = ("kafka" in combined.casefold() and proto == "Kafka") or (
                ("rabbit" in combined.casefold() or "amqp" in combined.casefold())
                and proto == "AMQP"
            )
            if not matches_proto:
                continue
            is_prod = bool(_MQ_PRODUCER_RE.search(combined))
            is_cons = bool(_MQ_CONSUMER_RE.search(combined))
            if not is_prod and not is_cons:
                continue
            hit_path = next(
                (p for p, c in files if _MQ_PRODUCER_RE.search(c) or _MQ_CONSUMER_RE.search(c)),
                files[0][0],
            )
            if is_cons and not is_prod:
                connect(
                    broker_id,
                    src_id,
                    f"Async Sub ({proto})"[:100],
                    "message",
                    hit_path,
                    protocol=f"Async {proto} (Consumer)",
                    condition=(
                        f"Nhận sự kiện bất đồng bộ qua {broker.technology} ({proto}); "
                        "phát hiện từ mã nguồn."
                    ),
                )
            else:
                connect(
                    src_id,
                    broker_id,
                    f"Async Pub ({proto})"[:100],
                    "message",
                    hit_path,
                    protocol=f"Async {proto} (Producer)",
                    condition=(
                        f"Gửi sự kiện bất đồng bộ qua {broker.technology} ({proto}); "
                        "phát hiện từ mã nguồn."
                    ),
                )

        for _eid, edge in list(edges.items()):
            if edge.target != broker_id or edge.source not in app_comps:
                continue
            src_id = edge.source
            src_comp = app_comps[src_id]
            combined = "\n".join(content for _, content in service_files.get(src_id, ()))
            is_prod = bool(_MQ_PRODUCER_RE.search(combined))
            is_cons = bool(_MQ_CONSUMER_RE.search(combined)) or src_comp.category == "worker"
            if is_cons and not is_prod:
                edge.source = broker_id
                edge.target = src_id
                edge.kind = "message"
                edge.protocol = f"Async {proto} (Consumer)"
                edge.label = f"Async Sub ({proto})"[:100]
                edge.condition = (
                    f"Nhận sự kiện bất đồng bộ qua {broker.technology} ({proto}); "
                    "phát hiện từ mã/cấu hình."
                )
            else:
                edge.kind = "message"
                edge.protocol = f"Async {proto} (Producer)"
                edge.label = f"Async Pub ({proto})"[:100]
                edge.condition = (
                    f"Gửi sự kiện bất đồng bộ qua {broker.technology} ({proto}); "
                    "phát hiện từ mã/cấu hình."
                )

    # 3. Detect Database / Cache drivers in Java/Spring manifests when service has no DB edge yet.
    services_with_storage = {e.source for e in edges.values() if e.kind == "storage"}
    for src_id in sorted(set(service_manifests) | set(service_files)):
        if src_id in services_with_storage or src_id not in app_comps:
            continue
        src_comp = app_comps[src_id]
        if src_comp.category not in {"backend", "worker"}:
            continue
        docs_to_scan = [
            *service_manifests.get(src_id, ()),
            *[
                (p, c)
                for p, c in service_files.get(src_id, ())
                if PurePosixPath(p).suffix.casefold() in {".properties", ".yml", ".yaml"}
            ],
        ]
        if not docs_to_scan:
            continue
        for pat, db_tech, db_label in _SPRING_DB_PATTERNS:
            hit = next(((p, c) for p, c in docs_to_scan if re.search(pat, c, re.I)), None)
            if not hit:
                continue
            hit_path, _ = hit
            # Reuse existing overview DB/Cache container of same tech family if present.
            fam = _store_tech_family(db_tech)
            db_id = next(
                (
                    cid
                    for cid, comp in components.items()
                    if comp.environment == "application"
                    and comp.category == "database"
                    and _store_tech_family(comp.technology) == fam
                ),
                None,
            )
            if db_id is None:
                db_id = node(
                    "manifest-store:" + db_label,
                    "database",
                    db_label,
                    db_tech,
                    hit_path,
                    basis="configuration",
                    role=(
                        f"Cơ sở dữ liệu {db_tech} khai báo qua driver/cấu hình; "
                        "chưa xác minh đang chạy."
                    ),
                )
                components[db_id].unit_kind = "application"
                app_comps[db_id] = components[db_id]
            edge_prefix = "Cache" if _is_cache_tech(db_tech) else "DB"
            connect(
                src_id,
                db_id,
                f"{edge_prefix} · {components[db_id].label}"[:100],
                "storage",
                hit_path,
                protocol=db_tech,
                condition=(
                    f"Phát hiện driver/cấu hình {db_tech} trong {hit_path}; chưa xác minh runtime."
                ),
            )
            break

    # Drop redundant configuration-only edges when a stronger edge connects the same pair
    # OR when a Gateway/Proxy already has an outgoing HTTP Proxy request edge in reverse.
    stronger_pairs: dict[tuple[str, str], object] = {}
    proxy_pairs: set[tuple[str, str]] = set()
    for edge in edges.values():
        if edge.kind in {"storage", "request", "message"}:
            stronger_pairs.setdefault((edge.source, edge.target), edge)
        if edge.kind == "request" and edge.protocol == "HTTP Proxy":
            proxy_pairs.add((edge.source, edge.target))
    for eid, edge in list(edges.items()):
        if edge.kind != "configuration":
            continue
        if (edge.source, edge.target) in stronger_pairs:
            target_edge = stronger_pairs[(edge.source, edge.target)]
            for ev_id in edge.evidence_ids:
                if ev_id not in target_edge.evidence_ids and len(target_edge.evidence_ids) < 12:
                    target_edge.evidence_ids.append(ev_id)
            del edges[eid]
        elif (edge.target, edge.source) in proxy_pairs:
            del edges[eid]

    # 3. Ensure existing HTTP Proxy / DB / Cache edges also carry explicit protocol metadata.
    for edge in edges.values():
        if edge.protocol:
            continue
        src_comp = app_comps.get(edge.source)
        tgt_comp = app_comps.get(edge.target)
        if not src_comp or not tgt_comp:
            continue
        if edge.kind == "request" and (
            src_comp.category == "infrastructure"
            or src_comp.technology in {"Nginx", "HAProxy", "Envoy", "Traefik", "Caddy"}
        ):
            edge.protocol = "HTTP Proxy"
        elif edge.kind == "request":
            edge.protocol = "HTTP/REST"
        elif edge.kind == "storage" and tgt_comp.category == "database":
            edge.protocol = tgt_comp.technology
        elif edge.kind == "message" and tgt_comp.category == "messaging":
            edge.protocol = f"Async {_broker_protocol_name(tgt_comp.technology)}"
