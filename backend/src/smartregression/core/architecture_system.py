"""Read-only source/configuration discovery. No imports or evaluation of target code."""

import ast
import hashlib
import json
import posixpath
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import PurePosixPath

from smartregression.contracts.architecture_system import (
    SystemComponent,
    SystemCoverage,
    SystemDocument,
    SystemFlow,
    SystemGroup,
    SystemRelationship,
    SystemView,
)
from smartregression.contracts.explorer import GraphEvidence
from smartregression.core.architecture_discovery import (
    discover_parts,
    in_scope,
    package_roots,
    supporting_source,
)
from smartregression.core.architecture_interactions import enrich_static_service_interactions
from smartregression.core.architecture_services import (
    discover_domain_services,
    discover_inter_service_calls,
    discover_package_modules,
    find_compose_service_line,
    normalize_build_context,
    promote_compose_services,
    reconcile_overview_components,
)
from smartregression.core.git.snapshots import validate_snapshot_paths
from smartregression.core.retrieval.exclusions import contains_recognized_secret, exclusion_reason

PROFILE = "system-architecture/2"
ANALYZER_VERSION = "reader7-detectors16-python2-ts5.9.3-java0.23.5-context14"
CATEGORIES = {
    "frontend": "Client App",
    "backend": "Service",
    "database": "Database",
    "security": "Bảo mật & xác thực",
    "external": "External Service",
    "infrastructure": "Gateway / Edge",
    "worker": "Tác vụ nền",
    "messaging": "Hàng đợi và sự kiện",
    "library": "Thư viện",
    "tooling": "Công cụ & quy trình",
    "mobile": "Client App · Mobile",
    "cli": "Công cụ dòng lệnh",
    "pipeline": "Xử lý dữ liệu & AI",
    "documentation": "Tài liệu & hướng dẫn",
    "other": "Phần chưa phân loại",
}
SOURCE_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}
CONFIG_EXT = {".tf", ".yaml", ".yml", ".toml", ".json", ".md", ".cfg"}
IGNORED = {
    ".terraform",
    ".aidd",
    ".kiro",
    ".husky",
    ".agent",
    ".agents",
    "scratch",
    "archived",
    "archive",
}


_NON_MICROSERVICE_TECHS = frozenset(
    {
        "Logical module",
        "Logical service",
        "Documentation",
        "Terraform",
        "Celery",
        "Sidekiq",
        "BullMQ",
        "RQ",
        "Dramatiq",
        "Temporal",
        "Cron",
    }
)
_AUXILIARY_SERVICE_TOKENS = frozenset(
    {
        "migrate",
        "migration",
        "migrations",
        "migrator",
        "seed",
        "seeder",
        "init",
        "setup",
        "backup",
        "cron",
        "scheduler",
        "beat",
        "flower",
        "celery",
        "worker",
        "workers",
        "sync",
        "poller",
        "healthcheck",
        "gateway",
        "bff",
        "proxy",
        "nginx",
        "caddy",
        "traefik",
        "envoy",
        "ingress",
        "alb",
        "cdn",
        "balancer",
        "mock",
        "stub",
        "simulator",
        "sandbox",
        "external",
        "e2e",
        "test",
        "tests",
        "playwright",
        "cypress",
        "docs",
        "storybook",
        "storage",
        "minio",
        "adminer",
        "pgadmin",
        "mailhog",
        "mailpit",
        "prometheus",
        "grafana",
        "jaeger",
        "otel",
        "collector",
    }
)


_MONOLITH_GENERIC_NAMES = frozenset(
    {
        "backend",
        "server",
        "app",
        "api",
        "monolith",
        "core",
        "main",
        "web-api",
        "business-api",
        "backend-api",
        "app-server",
        "api-server",
    }
)


def is_microservice_project(doc: SystemDocument) -> bool:
    """Return True only when the repository has >= 2 distinct bounded-context microservices.

    Excludes auxiliary containers (migrate, repository-sync, worker, celery, gateway,
    proxy, mock, storage) and generic single-monolith labels (backend, server, business-api)
    so modular monoliths with 1 backend + 1 helper/AI runtime or sidecars are accurately rejected.
    """
    bounded_context_names: set[str] = set()
    for c in doc.components:
        if c.environment != "application" or c.unit_kind == "logical":
            continue
        if c.category != "backend":
            continue
        if c.technology in _NON_MICROSERVICE_TECHS:
            continue
        tokens = [t for t in re.split(r"[^a-z0-9]+", c.label.strip().casefold()) if t]
        if not tokens or any(t in _AUXILIARY_SERVICE_TOKENS for t in tokens):
            continue
        full_slug = "-".join(tokens)
        if full_slug in _MONOLITH_GENERIC_NAMES:
            continue
        canonical = "-".join(t for t in tokens if t not in {"api", "local"}) or full_slug
        if canonical in _MONOLITH_GENERIC_NAMES:
            continue
        bounded_context_names.add(canonical)
    return len(bounded_context_names) >= 2


def detect_client_platform(
    clean: dict[str, str], components: dict[str, SystemComponent]
) -> tuple[str, str, str]:
    """Detect whether the repo targets Web, Mobile App, Web & Mobile App, or generic client."""
    web_tech = ""
    web_path = ""
    mobile_tech = ""
    mobile_path = ""
    pure_web_techs = ("react", "next", "vue", "nuxt", "angular", "svelte", "vite", "web")
    pure_mobile_techs = ("flutter", "react native", "expo", "android", "ios", "swift", "kotlin")

    for comp in components.values():
        if comp.environment != "application":
            continue
        low_tech = comp.technology.casefold()
        if comp.category == "mobile" or any(t in low_tech for t in pure_mobile_techs):
            mobile_tech = mobile_tech or comp.technology
        elif comp.category == "frontend" or any(t in low_tech for t in pure_web_techs):
            web_tech = web_tech or comp.technology

    for path, content in clean.items():
        low_path = path.casefold()
        name = PurePosixPath(path).name.casefold()
        if not mobile_path:
            if name == "pubspec.yaml" and re.search(r"^\s*flutter\s*:", content, re.M):
                mobile_tech, mobile_path = "Flutter", path
            elif name == "package.json" and re.search(r'"(?:react-native|expo)"\s*:', content):
                mobile_tech = "Expo" if '"expo"' in content else "React Native"
                mobile_path = path
            elif name == "androidmanifest.xml" or (
                name in {"build.gradle", "build.gradle.kts"}
                and "com.android.application" in content
            ):
                mobile_tech, mobile_path = "Android", path
            elif name == "podfile" or (
                low_path.endswith(".swift")
                and re.search(r"\bimport\s+(?:SwiftUI|UIKit)\b", content)
            ):
                mobile_tech, mobile_path = "iOS", path
            elif name in {"capacitor.config.ts", "capacitor.config.json", "ionic.config.json"}:
                mobile_tech, mobile_path = "Ionic / Capacitor", path
        if not web_path:
            if name == "package.json" and re.search(
                r'"(?:react|next|vue|nuxt|@angular/core|svelte|vite)"\s*:', content
            ):
                if '"next"' in content:
                    web_tech = "Next.js"
                elif '"react"' in content:
                    web_tech = "React"
                elif '"vue"' in content or '"nuxt"' in content:
                    web_tech = "Vue"
                elif '"@angular/core"' in content:
                    web_tech = "Angular"
                elif '"svelte"' in content:
                    web_tech = "Svelte"
                else:
                    web_tech = "Web"
                web_path = path
            elif name == "index.html" or ("/templates/" in low_path and low_path.endswith(".html")):
                web_tech = web_tech or "Web UI"
                web_path = path

    has_web = bool(web_tech or web_path)
    has_mobile = bool(mobile_tech or mobile_path)
    if has_web and has_mobile:
        return "web_mobile", "Web & Mobile App", web_path or mobile_path
    if has_mobile:
        label = f"Mobile App · {mobile_tech}" if mobile_tech else "Mobile App"
        return "mobile", label, mobile_path
    if has_web:
        label = (
            f"Web · {web_tech}"
            if web_tech and web_tech.casefold() not in {"web", "web ui", "spring boot", "java"}
            else "Web Client"
        )
        return "web", label, web_path
    return "generic", "Web / Mobile Client", ""


_TLS_EVIDENCE_RE = re.compile(
    r"(?:https://|\bssl_certificate\b|\bcert-manager\b|\bacm_certificate\b|"
    r"\balb\.ingress\.kubernetes\.io/certificate-arn\b|\bserver\.ssl\.enabled\s*[:=]\s*true\b|"
    r"\blisten\s+443\b|\b443\s*:\s*443\b|['\"]443:|^\s*tls\s*:)",
    re.I | re.M,
)
_HTTP_ENTRY_SOURCE_RE = re.compile(
    r"(?:\bFlask\s*\(|\bFastAPI\s*\(|\bexpress\s*\(|\b(?:app|server)\.listen\s*\(|"
    r"\bhttp\.ListenAndServe\b|\bHttpServer\b|@RestController\b|@GetMapping\b|"
    r"@RequestMapping\b|@SpringBootApplication\b|\bcreateServer\s*\(|"
    r"\bserver\.port\b|^\s*port\s*:\s*\d+|^\s*EXPOSE\s+\d+)",
    re.I | re.M,
)
_NON_WEB_ENTRY_NAMES_RE = re.compile(
    r"(?:^|[-_.])(worker|seed|seeder|migrate|migration|migrator|cron|job|batch|"
    r"consumer|scheduler|poller|sync|init|setup|generator)(?:$|[-_.])",
    re.I,
)


def _line_of_match(content: str, pattern: re.Pattern[str]) -> int | None:
    match = pattern.search(content)
    if not match:
        return None
    return content[: match.start()].count("\n") + 1


def _detect_entry_protocol(
    path: str, content: str, *, line: int | None = None, is_cdn: bool = False
) -> str:
    """Return 'HTTPS' only when TLS/SSL/443/CDN evidence exists; otherwise honest 'HTTP'."""
    if is_cdn:
        return "HTTPS"
    name = PurePosixPath(path).name.casefold()
    if name == "caddyfile":
        return "HTTPS"
    if line is not None:
        lines = content.splitlines()
        window = "\n".join(lines[max(0, line - 3) : min(len(lines), line + 12)])
        if _TLS_EVIDENCE_RE.search(window):
            return "HTTPS"
    if name.endswith((".tf", ".conf")) or name in {"nginx.conf", "ingress.yaml", "ingress.yml"}:
        if _TLS_EVIDENCE_RE.search(content):
            return "HTTPS"
    return "HTTP"


def _compose_files(clean: dict[str, str]) -> list[tuple[str, str]]:
    primary_names = {"docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"}
    found = []
    for path, content in sorted(clean.items()):
        name = PurePosixPath(path).name.casefold()
        if (name.startswith("docker-compose") or name.startswith("compose")) and name.endswith(
            (".yml", ".yaml")
        ):
            found.append((0 if name in primary_names else 1, path, content))
    found.sort(key=lambda item: (item[0], item[1]))
    return [(path, content) for _, path, content in found]


def _find_target_entry_evidence(
    comp: SystemComponent,
    clean: dict[str, str],
    proofs: dict[str, GraphEvidence],
    *,
    is_cdn: bool = False,
) -> tuple[str, int, str] | None:
    """Locate concrete, line-accurate HTTP/HTTPS entry evidence `(path, line, protocol)`."""
    # 1. Exact `ports:` declaration inside the service's own docker-compose block.
    compose_names = [comp.label.strip()]
    stripped = re.sub(r"^(?:Dịch vụ|Service|Local ·)\s+", "", comp.label.strip(), flags=re.I)
    if stripped and stripped not in compose_names:
        compose_names.append(stripped)
    for cpath, ccontent in _compose_files(clean):
        for cname in compose_names:
            ports_line = find_compose_service_line(ccontent, cname, r"^\s*ports\s*:")
            if ports_line is not None:
                proto = _detect_entry_protocol(cpath, ccontent, line=ports_line, is_cdn=is_cdn)
                return cpath, ports_line, proto

    # 2. Evidence files directly attached to this component (gateway/ingress/web-server lines).
    edge_cfg_re = re.compile(
        r"(?:aws_cloudfront_distribution|aws_alb|aws_lb|kind\s*:\s*Ingress\b|"
        r"spring-cloud-(?:starter-)?gateway|spring\.cloud\.gateway|"
        r"\bproxy_pass\b|\blisten\s+\d+|\bserver\.port\b|^\s*port\s*:\s*\d+)",
        re.I | re.M,
    )
    ev_paths = [
        proofs[eid].path for eid in comp.evidence_ids if eid in proofs and proofs[eid].path in clean
    ]
    for path in ev_paths:
        content = clean[path]
        line = _line_of_match(content, edge_cfg_re)
        if line is not None:
            proto = _detect_entry_protocol(path, content, line=line, is_cdn=is_cdn)
            return path, line, proto
    for path in ev_paths:
        content = clean[path]
        line = _line_of_match(content, _HTTP_ENTRY_SOURCE_RE)
        if line is not None:
            proto = _detect_entry_protocol(path, content, line=line, is_cdn=is_cdn)
            return path, line, proto

    # 3. Search config/ingress files in the same directory/prefix as this component.
    prefixes = {
        str(PurePosixPath(p).parent) + "/"
        for p in ev_paths
        if str(PurePosixPath(p).parent) not in {"", "."}
    }
    for prefix in sorted(prefixes):
        for path, content in sorted(clean.items()):
            if not path.startswith(prefix):
                continue
            line = _line_of_match(content, edge_cfg_re) or _line_of_match(
                content, _HTTP_ENTRY_SOURCE_RE
            )
            if line is not None:
                proto = _detect_entry_protocol(path, content, line=line, is_cdn=is_cdn)
                return path, line, proto

    # 4. Fallback to the component's own primary evidence line only if it is not CI/tooling noise.
    for eid in comp.evidence_ids:
        ev = proofs.get(eid)
        if not ev or ev.path not in clean:
            continue
        low = ev.path.casefold()
        if low.startswith((".circleci/", ".github/", ".gitlab")):
            continue
        proto = _detect_entry_protocol(ev.path, clean[ev.path], line=ev.line_start, is_cdn=is_cdn)
        return ev.path, ev.line_start or 1, proto
    return None


def _attach_client_and_edge_entry(
    clean: dict[str, str],
    components: dict[str, SystemComponent],
    edges: dict[str, SystemRelationship],
    proofs: dict[str, GraphEvidence],
    node,
    connect,
) -> None:
    """Attach top-level Client App (Web/Mobile) and evidenced Edge/Gateway for microservices."""
    excluded_tech = {"Logical module", "Logical service", "Documentation", "Terraform"}
    backend_services = [
        c
        for c in components.values()
        if c.environment == "application"
        and c.unit_kind != "logical"
        and c.technology not in excluded_tech
        and c.category in {"backend", "worker"}
    ]
    if len(backend_services) < 2:
        return

    platform_kind, platform_tech, platform_path = detect_client_platform(clean, components)

    # 1. Detect evidenced Edge / Gateway / CDN / Load Balancer layers from config/manifests.
    cdn_ev: tuple[str, str, str, int | None] | None = None
    lb_ev: tuple[str, str, str, int | None] | None = None
    gw_ev: tuple[str, str, str, int | None] | None = None
    existing_edge_ids = sorted(
        (
            c.id
            for c in components.values()
            if c.environment == "application"
            and c.category == "infrastructure"
            and c.technology != "Terraform"
            and not re.search(
                r"(?:^|[-_.])(external|mock|stub|simulator|sandbox)(?:$|[-_.])",
                c.label.casefold(),
            )
        ),
        key=lambda cid: (
            0
            if any(
                k in components[cid].label.casefold()
                for k in ("cdn", "cloudfront", "cloudflare", "load", "balancer", "alb", "nginx")
            )
            else 1,
            components[cid].label.casefold(),
        ),
    )
    has_existing_lb = any(
        any(
            k in components[eid].label.casefold() or k in components[eid].technology.casefold()
            for k in (
                "load",
                "balancer",
                "alb",
                "nginx",
                "ingress",
                "haproxy",
                "caddy",
                "traefik",
            )
        )
        for eid in existing_edge_ids
    )
    for path, content in clean.items():
        low_path = path.casefold()
        if not cdn_ev:
            if "aws_cloudfront_distribution" in content:
                cdn_ev = (
                    "CDN · CloudFront",
                    "CloudFront",
                    path,
                    _line_of_match(content, re.compile(r"aws_cloudfront_distribution")),
                )
            elif re.search(r"\bcloudflare\b", content, re.I) and low_path.endswith(
                (".tf", ".yml", ".yaml", ".json", ".toml")
            ):
                cdn_ev = (
                    "CDN · Cloudflare",
                    "Cloudflare",
                    path,
                    _line_of_match(content, re.compile(r"\bcloudflare\b", re.I)),
                )
        if not lb_ev and not has_existing_lb:
            if (
                "aws_lb" in content
                or "aws_alb" in content
                or "alb.ingress.kubernetes.io" in content
            ):
                lb_ev = (
                    "Load Balancer",
                    "AWS ALB",
                    path,
                    _line_of_match(
                        content, re.compile(r"aws_alb|aws_lb|alb\.ingress\.kubernetes\.io")
                    ),
                )
            elif PurePosixPath(path).name.casefold() == "nginx.conf" or (
                low_path.endswith((".yml", ".yaml")) and re.search(r"kind\s*:\s*Ingress\b", content)
            ):
                is_nginx = "nginx" in low_path or "nginx" in content.casefold()
                tech = "Nginx" if is_nginx else "Ingress"
                lb_ev = (
                    "Load Balancer",
                    tech,
                    path,
                    _line_of_match(content, re.compile(r"kind\s*:\s*Ingress\b|\blisten\b", re.I)),
                )
        if not gw_ev:
            if "spring-cloud-starter-gateway" in content or "spring-cloud-gateway" in content:
                gw_ev = (
                    "API Gateway",
                    "Spring Cloud Gateway",
                    path,
                    _line_of_match(content, re.compile(r"spring-cloud-(?:starter-)?gateway")),
                )
            elif "spring-cloud-starter-netflix-eureka" in content:
                gw_ev = (
                    "Service Discovery",
                    "Netflix Eureka",
                    path,
                    _line_of_match(content, re.compile(r"spring-cloud-starter-netflix-eureka")),
                )
            elif PurePosixPath(path).name.casefold() in {"kong.yml", "kong.yaml"}:
                gw_ev = ("API Gateway", "Kong", path, 1)

    # 2. Identify existing pure browser/mobile frontend vs server-side Web BFF (e.g. Spring ui).
    pure_client_techs = (
        "react",
        "next",
        "vue",
        "nuxt",
        "angular",
        "svelte",
        "flutter",
        "react native",
        "expo",
        "android",
        "ios",
    )
    app_frontends = [
        c
        for c in components.values()
        if c.environment == "application"
        and c.unit_kind != "logical"
        and c.category in {"frontend", "mobile"}
    ]
    pure_clients = [
        c for c in app_frontends if any(t in c.technology.casefold() for t in pure_client_techs)
    ]
    bff_entries = [c for c in app_frontends if c not in pure_clients]

    # Reclassify server-side BFF (e.g., Spring Boot `ui`) as Gateway/BFF when Client App sits above.
    for bff in bff_entries:
        bff.category = "infrastructure"
        bff.group_id = "group-infrastructure"

    edge_chain: list[str] = list(existing_edge_ids)
    cdn_id: str | None = None
    if cdn_ev:
        cdn_id = node(
            "edge-cdn",
            "infrastructure",
            cdn_ev[0],
            cdn_ev[1],
            cdn_ev[2],
            basis="configuration",
            role=f"Mạng phân phối nội dung {cdn_ev[1]} phát hiện trong {cdn_ev[2]}.",
            line=cdn_ev[3],
        )
        components[cdn_id].unit_kind = "application"
    if lb_ev:
        lb_id = node(
            "edge-lb",
            "infrastructure",
            lb_ev[0],
            lb_ev[1],
            lb_ev[2],
            basis="configuration",
            role=f"Cân bằng tải / Reverse Proxy {lb_ev[1]} phát hiện trong {lb_ev[2]}.",
            line=lb_ev[3],
        )
        components[lb_id].unit_kind = "application"
        edge_chain.insert(0, lb_id)
    if gw_ev and not any(
        gw_ev[1].casefold() in components[eid].technology.casefold() for eid in edge_chain
    ):
        gw_id = node(
            "edge-gateway",
            "infrastructure",
            gw_ev[0],
            gw_ev[1],
            gw_ev[2],
            basis="configuration",
            role=f"Cổng điều phối {gw_ev[1]} phát hiện trong {gw_ev[2]}.",
            line=gw_ev[3],
        )
        components[gw_id].unit_kind = "application"
        edge_chain.append(gw_id)

    # Determine next hop below Client App -> Edge/LB/Gateway -> BFF/API Gateway -> Microservices.
    gateway_backends = [
        c.id
        for c in backend_services
        if any(k in c.label.casefold() for k in ("gateway", "bff", "router", "edge"))
    ]
    if bff_entries:
        downstream_targets = [c.id for c in bff_entries]
    elif gateway_backends:
        downstream_targets = gateway_backends
    else:
        # Prefer backend services with explicit HTTP/port evidence; skip seed/worker scripts.
        evidenced_http_backends = []
        for c in backend_services:
            if c.category != "backend":
                continue
            has_compose_port = any(
                find_compose_service_line(cc, c.label.strip(), r"^\s*ports\s*:") is not None
                for _, cc in _compose_files(clean)
            )
            if has_compose_port:
                evidenced_http_backends.append(c.id)
                continue
            if _NON_WEB_ENTRY_NAMES_RE.search(c.label):
                continue
            if _find_target_entry_evidence(c, clean, proofs) is not None:
                evidenced_http_backends.append(c.id)
        downstream_targets = (
            evidenced_http_backends[:4]
            or [
                c.id
                for c in backend_services
                if c.category == "backend" and not _NON_WEB_ENTRY_NAMES_RE.search(c.label)
            ][:4]
        )

    # Resolve real anchor evidence for Client App (never fall back to CI files like .circleci).
    first_hop_id = cdn_id or (
        edge_chain[0] if edge_chain else (downstream_targets[0] if downstream_targets else None)
    )
    first_hop_ev = (
        _find_target_entry_evidence(
            components[first_hop_id], clean, proofs, is_cdn=(first_hop_id == cdn_id)
        )
        if first_hop_id and first_hop_id in components
        else None
    )
    client_ev_path = platform_path or (first_hop_ev[0] if first_hop_ev else "")
    client_ev_line = None if platform_path else (first_hop_ev[1] if first_hop_ev else None)
    if not client_ev_path:
        return

    if pure_clients:
        client_ids = [c.id for c in pure_clients]
    else:
        role_desc = {
            "web_mobile": "Điểm truy cập người dùng (Web Browser & Mobile App) vào hệ thống.",
            "mobile": "Điểm truy cập người dùng qua ứng dụng di động (Mobile App).",
            "web": "Điểm truy cập người dùng qua trình duyệt (Web Client).",
            "generic": (
                f"Điểm truy cập người dùng vào cổng dịch vụ phát hiện tại {client_ev_path}."
            ),
        }[platform_kind]
        client_id = node(
            "client-app-entrypoint",
            "frontend",
            "Client App",
            platform_tech,
            client_ev_path,
            basis="source" if platform_kind != "generic" else "configuration",
            role=role_desc,
            line=client_ev_line,
        )
        components[client_id].unit_kind = "application"
        client_ids = [client_id]

    if cdn_id and cdn_ev:
        cdn_proto = _detect_entry_protocol(cdn_ev[2], clean[cdn_ev[2]], line=cdn_ev[3], is_cdn=True)
        for cid in client_ids:
            connect(
                cid,
                cdn_id,
                cdn_proto,
                "request",
                cdn_ev[2],
                protocol=cdn_proto,
                line=cdn_ev[3],
            )

    if edge_chain:
        first_edge = edge_chain[0]
        edge_ev = _find_target_entry_evidence(components[first_edge], clean, proofs)
        if edge_ev:
            ev_path, ev_line, proto = edge_ev
            for cid in client_ids:
                # Drop reverse static-hosting proxy edge (e.g. nginx -> web-client) so the
                # diagram shows one clean downward client -> edge flow instead of 2 opposite arrows.
                for eid, existing in list(edges.items()):
                    if existing.source == first_edge and existing.target == cid:
                        del edges[eid]
                if not any(e.source == cid and e.target == first_edge for e in edges.values()):
                    connect(
                        cid,
                        first_edge,
                        proto,
                        "request",
                        ev_path,
                        protocol=proto,
                        line=ev_line,
                    )
        for idx in range(len(edge_chain) - 1):
            src_e, dst_e = edge_chain[idx], edge_chain[idx + 1]
            if not any(e.source == src_e and e.target == dst_e for e in edges.values()):
                hop_ev = _find_target_entry_evidence(
                    components[src_e], clean, proofs
                ) or _find_target_entry_evidence(components[dst_e], clean, proofs)
                if hop_ev:
                    connect(
                        src_e,
                        dst_e,
                        "HTTP/proxy",
                        "request",
                        hop_ev[0],
                        protocol="HTTP Proxy",
                        line=hop_ev[1],
                    )
        last_edge = edge_chain[-1]
        already_routed = any(
            e.source == last_edge
            and e.target in components
            and components[e.target].category in {"backend", "worker", "infrastructure"}
            for e in edges.values()
        )
        if not already_routed:
            edge_route_ev = _find_target_entry_evidence(components[last_edge], clean, proofs)
            for target_id in downstream_targets:
                if target_id == last_edge:
                    continue
                if not any(e.source == last_edge and e.target == target_id for e in edges.values()):
                    hop_ev = (
                        _find_target_entry_evidence(components[target_id], clean, proofs)
                        or edge_route_ev
                    )
                    if hop_ev:
                        connect(
                            last_edge,
                            target_id,
                            "HTTP/proxy",
                            "request",
                            hop_ev[0],
                            protocol="HTTP Proxy",
                            line=hop_ev[1],
                        )
    else:
        for cid in client_ids:
            for target_id in downstream_targets:
                if cid == target_id:
                    continue
                if not any(e.source == cid and e.target == target_id for e in edges.values()):
                    target_ev = _find_target_entry_evidence(components[target_id], clean, proofs)
                    if not target_ev:
                        continue
                    ev_path, ev_line, proto = target_ev
                    connect(
                        cid,
                        target_id,
                        proto,
                        "request",
                        ev_path,
                        protocol=proto,
                        line=ev_line,
                    )


def identity(*values):
    return "s" + hashlib.sha256("\0".join(values).encode()).hexdigest()[:23]


def candidate_path(path):
    validate_snapshot_paths([path])
    name = PurePosixPath(path).name.casefold()
    if contains_recognized_secret(path):
        return False
    if PurePosixPath(path).suffix.lower() in {".pem", ".key", ".p12", ".pfx", ".keystore", ".jks"}:
        return False
    if set(path.casefold().split("/")) & IGNORED:
        return False
    if exclusion_reason(str(PurePosixPath(path).with_suffix(".py")), b"") == "forbidden_path":
        return False
    if name.endswith((".tfstate", ".tfplan", "lock.json", "lock.yaml", "lock.yml")):
        return False
    binary = {
        ".png",
        ".svg",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".pdf",
        ".zip",
        ".gz",
        ".tar",
        ".skill",
        ".mp4",
        ".mp3",
        ".woff",
        ".woff2",
        ".ttf",
        ".exe",
        ".dll",
        ".so",
        ".bin",
        ".pt",
        ".pth",
        ".onnx",
        ".pkl",
        ".parquet",
        ".lock",
    }
    return PurePosixPath(path).suffix.lower() not in binary


def without_comments(text):
    # Preserve strings and original line numbers; examples in comments aren't facts.
    return re.sub(
        "(\"(?:\\\\.|[^\"\\\\])*\"|'(?:\\\\.|[^'\\\\])*'|`(?:\\\\.|[^`"
        "\\\\])*`)|(/\\*[\\s\\S]*?\\*/|//[^\\n]*|\\#[^\\n]*)",
        lambda m: m[1] if m[1] is not None else "\n" * m[0].count("\n"),
        text,
    )


AWS = {
    "aws_dynamodb_table": ("database", "DynamoDB"),
    "aws_db_instance": ("database", "Amazon RDS"),
    "aws_rds_cluster": ("database", "Amazon RDS"),
    "aws_elasticache_cluster": ("database", "ElastiCache"),
    "aws_elasticache_replication_group": ("database", "ElastiCache"),
    "aws_s3_bucket": ("infrastructure", "Amazon S3"),
    "aws_ecs_service": ("infrastructure", "Amazon ECS"),
    "aws_ecs_cluster": ("infrastructure", "ECS Cluster"),
    "aws_ecs_task_definition": ("infrastructure", "ECS Task"),
    "aws_lb": ("infrastructure", "Load Balancer"),
    "aws_alb": ("infrastructure", "Load Balancer"),
    "aws_cloudfront_distribution": ("infrastructure", "CloudFront"),
    "aws_vpc": ("infrastructure", "Amazon VPC"),
    "aws_subnet": ("infrastructure", "Subnet"),
    "aws_apigatewayv2_api": ("infrastructure", "API Gateway"),
    "aws_apigatewayv2_integration": ("infrastructure", "API Integration"),
    "aws_apigatewayv2_route": ("infrastructure", "API Route"),
    "aws_lambda_function": ("worker", "AWS Lambda"),
    "aws_cognito_user_pool": ("security", "Amazon Cognito"),
    "aws_security_group": ("security", "Security Group"),
    "aws_iam_role": ("security", "IAM Role"),
    "aws_wafv2_web_acl": ("security", "AWS WAF"),
    "aws_secretsmanager_secret": ("security", "Secrets Manager"),
    "aws_kms_key": ("security", "AWS KMS"),
    "aws_sqs_queue": ("messaging", "Amazon SQS"),
    "aws_sns_topic": ("messaging", "Amazon SNS"),
    "aws_cloudwatch_metric_alarm": ("infrastructure", "CloudWatch"),
}


def discover_system(url, commit, sources, *, syntax=None, inventory_entries=None, skipped=None):
    clean, omitted = {}, Counter(skipped or {})
    support_count = 0
    for path, source in sorted(sources.items()):
        validate_snapshot_paths([path])
        if supporting_source(path):
            support_count += 1
        elif not candidate_path(path):
            omitted["excluded_path"] += 1
        elif contains_recognized_secret(source):
            omitted["recognized_secret"] += 1
        else:
            clean[path] = source
    omitted["supporting_source"] = max(omitted.get("supporting_source", 0), support_count)
    if not omitted["supporting_source"]:
        del omitted["supporting_source"]
    text = {p: without_comments(s) for p, s in clean.items()}
    components, edges, proofs, scopes, resource_attrs = {}, {}, {}, {}, {}
    limitations = []
    syntax = dict(syntax or {})
    for path, value in clean.items():
        if path.endswith(".py") and path not in syntax:
            try:
                parsed = ast.parse(value)
                syntax[path] = {
                    "calls": [
                        {
                            "callee": ast.unparse(n.func),
                            "kind": "call",
                            "line": n.lineno,
                            "end": n.end_lineno,
                        }
                        for n in ast.walk(parsed)
                        if isinstance(n, ast.Call)
                    ],
                    "syntax_errors": 0,
                }
            except SyntaxError, ValueError, RecursionError:
                syntax[path] = {"calls": [], "syntax_errors": 1}
    for capture in syntax.values():
        if capture.get("syntax_errors"):
            omitted["syntax_error"] += 1
        if capture.get("partial"):
            omitted["syntax_capture_limit"] += 1

    def observed(path, pattern):
        if path not in syntax:
            return bool(re.search(pattern, text[path]))
        return any(
            isinstance(c.get("callee"), str)
            and re.search(pattern, ("new " if c.get("kind") == "new" else "") + c["callee"] + "(")
            for c in syntax[path].get("calls", [])
        )

    def evidence(path, pattern=None, *, line=None):
        raw = clean[path]
        match = re.search(pattern, text[path], re.I) if pattern else None
        start = line or (text[path][: match.start()].count("\n") + 1 if match else 1)
        end = min(len(raw.splitlines()) or 1, start + 8)
        key = identity(commit, path, str(start), str(end))
        proofs[key] = GraphEvidence(
            id=key, commit=commit, path=path, line_start=start, line_end=end
        )
        return key

    def node(
        key,
        category,
        label,
        technology,
        path,
        pattern=None,
        *,
        env="application",
        basis="source",
        role=None,
        line=None,
    ):
        key = identity(key, env)
        proof = evidence(path, pattern, line=line)
        if key not in components:
            components[key] = SystemComponent(
                id=key,
                category=category,
                group_id="group-" + category,
                label=label,
                technology=technology,
                environment=env,
                basis=basis,
                role=role or f"{label}; được xác định từ {path}.",
                evidence_ids=[proof],
            )
        elif proof not in components[key].evidence_ids and len(components[key].evidence_ids) < 12:
            components[key].evidence_ids.append(proof)
        return key

    def connect(
        source, target, label, kind, path, pattern=None, condition="", protocol="", line=None
    ):
        if not source or source == target:
            return
        key = identity(source, target, kind, label)
        proof = evidence(path, pattern, line=line)
        if key not in edges:
            edges[key] = SystemRelationship(
                id=key,
                source=source,
                target=target,
                label=label,
                kind=kind,
                condition=condition,
                protocol=protocol,
                evidence_ids=[proof],
            )
        elif proof not in edges[key].evidence_ids and len(edges[key].evidence_ids) < 12:
            edges[key].evidence_ids.append(proof)
        return key

    # Runtime roots follow declared package boundaries rather than folder names alone.
    declared_roots = package_roots(clean)
    for path in clean:
        root = str(PurePosixPath(path).parent)
        root = "" if root == "." else root + "/"
        if PurePosixPath(path).name == "package.json":
            try:
                package = json.loads(clean[path])
            except ValueError:
                omitted["invalid_manifest"] += 1
                continue
            if not isinstance(package, dict):
                omitted["invalid_manifest"] += 1
                continue
            deps = package.get("dependencies", {})
            if not isinstance(deps, dict):
                omitted["invalid_manifest"] += 1
                deps = {}
            dev_deps = package.get("devDependencies", {})
            if not isinstance(dev_deps, dict):
                dev_deps = {}
            owned = {
                p: t
                for p, t in text.items()
                if p.startswith(root)
                and PurePosixPath(p).suffix in SOURCE_EXT
                and not any(
                    other
                    and other != root.rstrip("/")
                    and p.startswith(other + "/")
                    and other.startswith(root)
                    for other in declared_roots
                )
            }
            for tech, category, pattern in (
                ("react", "frontend", r"(?:createRoot|ReactDOM|<[A-Z]|createElement)"),
                ("next", "frontend", r"(?:export\s+default|<[A-Z])"),
                ("vue", "frontend", r"createApp\("),
                ("astro", "frontend", r"(?:defineConfig|Astro|@astrojs/|<[A-Z])"),
                ("svelte", "frontend", r"(?:mount\s*\(|export\s+let\b)"),
                ("nuxt", "frontend", r"(?:defineNuxtConfig|definePageMeta)"),
                ("express", "backend", r"\bexpress\s*\("),
                ("fastify", "backend", r"\bfastify\s*\("),
                ("@nestjs/core", "backend", r"\bNestFactory\.create\s*\("),
                ("koa", "backend", r"\bnew\s+Koa\s*\("),
                ("hono", "backend", r"\bnew\s+Hono\s*\("),
            ):
                has_dep = tech in deps or (tech == "astro" and tech in dev_deps)
                found = next(
                    (
                        p
                        for p, t in owned.items()
                        if re.search(pattern, t)
                        and (
                            p not in syntax
                            or observed(p, pattern)
                            or category == "frontend"
                            and syntax[p].get("jsx")
                        )
                    ),
                    None,
                )
                if has_dep and found:
                    folder_name = root.strip("/").split("/")[-1] or package.get("name", "ứng dụng")
                    name_low = folder_name.casefold()
                    is_external_mock = any(
                        tok in name_low
                        for tok in (
                            "external",
                            "mock",
                            "stub",
                            "simulator",
                            "sandbox",
                            "thirdparty",
                            "third-party",
                        )
                    )
                    effective_cat = "external" if is_external_mock else category
                    label = (
                        folder_name
                        if is_external_mock
                        else ("Giao diện " if category == "frontend" else "API ") + folder_name
                    )
                    tech_labels = {
                        "react": "React / Vite",
                        "express": "Express",
                        "astro": "Astro",
                        "svelte": "Svelte",
                        "nuxt": "Nuxt",
                        "@nestjs/core": "NestJS",
                        "koa": "Koa",
                        "hono": "Hono",
                    }
                    key = node(
                        root + effective_cat,
                        effective_cat,
                        label[:100],
                        tech_labels.get(tech, tech),
                        found,
                        pattern,
                    )
                    scopes[(root, category)] = key
                    if effective_cat != category:
                        scopes[(root, effective_cat)] = key
        elif path.endswith(".py"):
            pattern = r"\b(FastAPI|Flask|Django)\s*\("
            match = re.search(pattern, text[path])
            if match and observed(path, pattern):
                key = node(root + "backend", "backend", "API " + match[1], match[1], path, pattern)
                scopes[(root, "backend")] = key

    def owner(path, category=None):
        candidates = [
            (len(root), key)
            for (root, cat), key in scopes.items()
            if path.startswith(root) and (not category or cat == category)
        ]
        return max(candidates)[1] if candidates else None

    logical_modules = set()
    generic_dirs = {
        "adapters",
        "src",
        "lib",
        "utils",
        "helpers",
        "services",
        "core",
        "app",
        "server",
        "common",
        "shared",
        "modules",
        "integrations",
        "infra",
        "infrastructure",
    }

    def package_scope(path):
        # Stores are owned by a declared package root: one connection target per root,
        # while separate roots keep separate stores (database per service).
        return max((r for r in declared_roots if in_scope(path, r)), key=len, default="")

    def store_node(path, category, technology, pattern=None, *, env="application", basis="source"):
        # Shared Event Buses (RabbitMQ/Kafka), External APIs, and Auth libs belong to one
        # canonical system-wide node rather than duplicating per service folder.
        scope_key = (
            "shared" if category in {"messaging", "external", "security"} else package_scope(path)
        )
        return node(
            "store:" + scope_key + ":" + technology,
            category,
            technology,
            technology,
            path,
            pattern,
            env=env,
            basis=basis,
        )

    def module_node(path, pattern):
        # A connector outside any detected backend belongs to a module named by the
        # repository's own paths. It is an inference, never a deployed service.
        parent = PurePosixPath(path).parent
        name, unit = parent.name, str(parent)
        if not name or name.casefold() in generic_dirs:
            name, unit = PurePosixPath(path).stem, path
        key = node(
            "module:" + unit,
            "backend",
            ("Module " + name)[:100],
            "Logical module",
            path,
            pattern,
            role=(
                "Module suy luận từ cấu trúc thư mục; chưa chứng minh là service triển khai riêng."
            ),
        )
        logical_modules.add(key)
        return key

    # Constructors are described as configuration, operations as I/O; imports alone
    # never create stores or external services.
    detectors = [
        (
            "database",
            "MongoDB",
            r"\bmongoose\.connect\s*\(|\bnew\s+MongoClient\s*\(",
            "Kết nối dữ liệu",
            "storage",
        ),
        (
            "database",
            "PostgreSQL",
            r"\b(?:psycopg(?:2)?\.connect|asyncpg\.connect|new\s+Pool)\s*\(",
            "Kết nối dữ liệu",
            "storage",
        ),
        (
            "database",
            "DynamoDB",
            r"\b(?:new\s+DynamoDBClient|DynamoDBDocumentClient\.from)\s*\(",
            "Khởi tạo truy cập dữ liệu",
            "configuration",
        ),
        (
            "database",
            "Redis",
            r"(?:\b(?:createClient|new\s+Redis|redis\.Redis)\s*\(|\bRedis\s*\(\s*host\s*=)",
            "Khởi tạo cache",
            "configuration",
        ),
        (
            "external",
            "Amazon Bedrock",
            r"\bnew\s+Bedrock(?:AgentRuntime|Runtime)Client\s*\(",
            "Khởi tạo client AI",
            "configuration",
        ),
        (
            "external",
            "Gemini",
            r"\b(?:new\s+GoogleGenAI|new\s+GoogleGenerativeAI|genai\.Client)\s*\(",
            "Khởi tạo client AI",
            "configuration",
        ),
        (
            "external",
            "Amazon S3",
            r"\bnew\s+S3Client\s*\(",
            "Khởi tạo lưu trữ tệp",
            "configuration",
        ),
        (
            "external",
            "Email SMTP",
            r"\b(?:nodemailer\.createTransport|smtplib\.SMTP)\s*\(",
            "Cấu hình gửi email",
            "configuration",
        ),
        (
            "external",
            "PayOS",
            r"\bnew\s+PayOS\s*\(|api-merchant\.payos\.vn",
            "HTTPS/REST · Payment",
            "integration",
        ),
        (
            "external",
            "Stripe Payment",
            r"\b(?:new\s+Stripe|StripeClient|stripe\.PaymentIntent|api\.stripe\.com)\b",
            "HTTPS/REST · Payment",
            "integration",
        ),
        (
            "external",
            "PayPal Payment",
            r"\b(?:PayPalHttpClient|PayPalEnvironment)\b|api(?:-m)?(?:\.sandbox)?\.paypal\.com",
            "HTTPS/REST · Payment",
            "integration",
        ),
        (
            "external",
            "VNPay / MoMo Payment",
            r"vnpayment\.vn|payment\.momo\.vn|test-payment\.momo\.vn",
            "HTTPS/REST · Payment",
            "integration",
        ),
        (
            "external",
            "SendGrid / Mailgun",
            r"\b(?:sgMail\.send|SendGridAPIClient)\b|api\.sendgrid\.com|api\.mailgun\.net",
            "HTTPS/REST · Email",
            "integration",
        ),
        (
            "external",
            "Twilio API",
            r"\bTwilioClient\b|api\.twilio\.com",
            "HTTPS/REST · SMS",
            "integration",
        ),
        (
            "external",
            "GitHub API",
            r"api\.github\.com|github\.com/login/oauth",
            "HTTPS/REST · GitHub",
            "integration",
        ),
        (
            "external",
            "Google OAuth",
            r"oauth2\.googleapis\.com|accounts\.google\.com/o/oauth2",
            "HTTPS/REST · OAuth",
            "integration",
        ),
        (
            "external",
            "Cloudinary",
            r"\bcloudinary\.(?:config|uploader\.[a-z]+)\s*\(",
            "Dịch vụ ảnh",
            "integration",
        ),
        (
            "security",
            "JWT",
            r"\bjwt\.(?:verify|sign|decode)\s*\(",
            "Xử lý token xác thực",
            "authorization",
        ),
        ("messaging", "RabbitMQ", r"\bamqp\.connect\s*\(", "Kết nối hàng đợi", "message"),
        (
            "external",
            "NVIDIA NIM",
            r"integrate\.api\.nvidia\.com|\bNvidiaClient\s*\(",
            "Khởi tạo client AI",
            "configuration",
        ),
        (
            "external",
            "OpenAI",
            r"\b(?:new\s+OpenAI|OpenAI)\s*\(",
            "Khởi tạo client AI",
            "configuration",
        ),
        (
            "messaging",
            "Kafka",
            r"\b(?:new\s+Kafka|KafkaProducer|KafkaConsumer)\s*\(",
            "Kết nối hàng đợi sự kiện",
            "message",
        ),
        ("worker", "Celery", r"\bCelery\s*\(", "Cấu hình tác vụ nền", "configuration"),
    ]
    external_scan_ext = SOURCE_EXT | {".java", ".kt", ".go", ".cs", ".php", ".rb"}
    external_url_host_re = re.compile(
        r"(?:https?://)?(?:"
        r"api-merchant\.payos\.vn|"
        r"api\.stripe\.com|"
        r"api(?:-m)?(?:\.sandbox)?\.paypal\.com|"
        r"(?:sandbox\.)?vnpayment\.vn|"
        r"(?:test-)?payment\.momo\.vn|"
        r"api\.sendgrid\.com|"
        r"api\.mailgun\.net|"
        r"api\.twilio\.com|"
        r"api\.github\.com|github\.com/login/oauth|"
        r"oauth2\.googleapis\.com|accounts\.google\.com/o/oauth2|"
        r"integrate\.api\.nvidia\.com"
        r")",
        re.I,
    )
    file_to_stores = {}
    file_to_modules = {}
    for path, content in text.items():
        suffix = PurePosixPath(path).suffix
        if suffix not in external_scan_ext:
            continue
        is_primary_source = suffix in SOURCE_EXT
        actor = owner(path, "backend")
        # Lambda handlers are executable entry units, not arbitrary JS files.
        if is_primary_source and re.search(
            r"(?:exports\.handler\s*=|export\s+(?:const|async function)\s+handler)", content
        ):
            actor = node(
                path,
                "worker",
                "Hàm " + PurePosixPath(path).parent.name,
                "Lambda handler",
                path,
                r"handler",
            )
            scopes[(str(PurePosixPath(path).parent) + "/", "worker")] = actor
        is_test_file = bool(
            re.search(
                r"(?:^|/)(?:tests?|__tests__|specs?)/|(?:\.test\.|\.spec\.|^test_[^/]+\.py$|/test_[^/]+\.py$)",
                path,
                re.I,
            )
        )
        external_hosts = (
            [m.group(0) for m in external_url_host_re.finditer(content)] if not is_test_file else []
        )
        for category, technology, pattern, label, kind in detectors:
            if not is_primary_source and category != "external":
                continue
            if category == "external" and is_test_file:
                continue
            matched = observed(path, pattern)
            if not matched and category == "external" and external_hosts:
                matched = any(re.search(pattern, host) for host in external_hosts)
            if not matched:
                continue
            own = (
                actor or owner(path) or (module_node(path, pattern) if is_primary_source else None)
            )
            if not own:
                continue
            target = store_node(path, category, technology, pattern)
            protocol = "HTTPS/REST" if category == "external" else ""
            connect(own, target, label, kind, path, pattern, protocol=protocol)
            file_to_stores.setdefault(path, []).append((target, label, kind, pattern))
            if own in logical_modules:
                file_to_modules.setdefault(path, set()).add(own)

    # Match relative API paths to actual backend registrations. No sole-backend guess
    # when a URL is dynamic or points at an unrelated external server.
    registrations = []
    for path, content in text.items():
        if PurePosixPath(path).suffix not in SOURCE_EXT:
            continue
        actor = owner(path, "backend")
        if actor:
            if path in syntax:
                for call in syntax[path].get("calls", []):
                    if not isinstance(call.get("callee"), str):
                        continue
                    args = call.get("args", [])
                    if (
                        re.fullmatch(
                            r"(?:app|router)\.(?:use|get|post|put|delete|patch)", call["callee"]
                        )
                        and args
                        and isinstance(args[0], str)
                    ):
                        registrations.append((actor, args[0], path))
            else:
                for match in re.finditer(
                    "\\b(?:app|router)\\.(?:use|get|post|put|delete|pat"
                    "ch)\\s*\\(\\s*[\"']([^\"']+)[\"']",
                    content,
                ):
                    registrations.append((actor, match[1], path))

    split_roots = discover_domain_services(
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
    )

    def resolve_local_module(from_path, spec):
        if not isinstance(spec, str) or not spec.startswith(".") or "\0" in spec:
            return None
        target = posixpath.normpath(posixpath.join(str(PurePosixPath(from_path).parent), spec))
        for resolved in (
            target,
            target + ".js",
            target + ".ts",
            target + ".tsx",
            target + ".jsx",
            target + "/index.js",
            target + "/index.ts",
        ):
            if resolved in clean:
                return resolved
        return None

    def client_prefixes(path, name):
        capture = syntax.get(path, {})
        candidates = [(path, capture)]
        for binding in capture.get("bindings", []):
            if binding["name"] != name:
                continue
            resolved = resolve_local_module(path, binding.get("source"))
            if resolved and resolved in syntax:
                candidates.append((resolved, syntax[resolved]))
        return [
            (p, prefix)
            for p, capture in candidates
            for client in capture.get("clients", [])
            if client["name"] == name or p != path
            for prefix in client["paths"]
        ]

    def imported_api_prefixes(path):
        found = []
        for spec in syntax.get(path, {}).get("imports", []):
            resolved = resolve_local_module(path, spec)
            if not resolved:
                continue
            for m in re.finditer(r"""["'](/api(?:/[a-z0-9_.-]+)*)["']""", text.get(resolved, "")):
                found.append((resolved, m[1]))
        return found

    for path, content in text.items():
        if PurePosixPath(path).suffix not in SOURCE_EXT:
            continue
        frontend = owner(path, "frontend")
        if not frontend:
            continue
        requests = (
            [
                (m[1], [])
                for m in re.finditer(
                    "\\b(?:fetch|axios\\.(?:get|post|put|delete)|api\\.("
                    "?:get|post|put|delete))\\s*\\(\\s*[\"'](/[^\"']+)[\"']",
                    content,
                )
            ]
            if path not in syntax
            else []
        )
        for call in syntax.get(path, {}).get("calls", []):
            if not isinstance(call.get("callee"), str):
                continue
            args = call.get("args", [])
            if not args or not isinstance(args[0], str) or not args[0].startswith("/"):
                continue
            client = re.fullmatch(
                r"([A-Za-z_$][\w$]*)\.(?:get|post|put|delete|patch)", call["callee"]
            )
            prefixes = client_prefixes(path, client[1]) if client else []
            if call["callee"] == "fetch" or client and (client[1] == "axios" or prefixes):
                requests.append((args[0], [])) if not prefixes else requests.extend(
                    (prefix.rstrip("/") + "/" + args[0].lstrip("/"), [config])
                    for config, prefix in prefixes
                )
            elif re.fullmatch(r"[A-Za-z_$][\w$]*", call["callee"]):
                helper_prefixes = imported_api_prefixes(path)
                if helper_prefixes:
                    for config, prefix in helper_prefixes:
                        requests.append((prefix.rstrip("/") + "/" + args[0].lstrip("/"), [config]))
                    requests.append((args[0], []))
        for request_path, configs in requests:
            targets = {
                actor
                for actor, route, _ in registrations
                if request_path == route or request_path.startswith(route.rstrip("/") + "/")
            }
            if len(targets) == 1:
                backend = next(iter(targets))
                connect(
                    frontend,
                    backend,
                    "Gửi yêu cầu API",
                    "request",
                    path,
                    r"(?:fetch|axios|api)",
                    condition="Đường dẫn tương đối trong client; địa chỉ máy ch"
                    "ủ phụ thuộc cấu hình."
                    if configs
                    else "Đường dẫn API tương đối; chưa xác minh môi trường triển khai.",
                    protocol="HTTP",
                )
                edge = next(
                    e
                    for e in edges.values()
                    if e.source == frontend and e.target == backend and e.kind == "request"
                )
                for actor, route, registered in registrations:
                    if actor == backend and (
                        request_path == route or request_path.startswith(route.rstrip("/") + "/")
                    ):
                        proof = evidence(registered, re.escape(route))
                        if proof not in edge.evidence_ids and len(edge.evidence_ids) < 12:
                            edge.evidence_ids.append(proof)
                for config in configs:
                    proof = evidence(config, r"baseURL")
                    if proof not in edge.evidence_ids and len(edge.evidence_ids) < 12:
                        edge.evidence_ids.append(proof)

    # Parse HCL as data. Traverse only local modules inside the frozen snapshot.
    import hcl2
    from hcl2.utils import SerializationOptions

    tf = {}
    for path in clean:
        if path.endswith(".tf"):
            try:
                tf[path] = hcl2.loads(
                    clean[path],
                    serialization_options=SerializationOptions(strip_string_quotes=True),
                )
            except Exception:
                # lark uses its own parse-error hierarchy; never surface source text.
                omitted["invalid_hcl"] += 1
    visited, refs, outputs, variables = set(), {}, {}, {}

    def referenced(value, env, instance):
        targets = set()
        for reference in re.findall(
            (
                "\\b(?:aws_[a-z0-9_]+\\.[a-zA-Z0-9_-]+|module\\.[a-zA-Z0-9_-]+\\.[a-zA"
                "-Z0-9_-]+|var\\.[a-zA-Z0-9_-]+)"
            ),
            json.dumps(value),
        ):
            if reference.startswith("module."):
                _, name, output = reference.split(".")
                targets.update(outputs.get((env, instance + "." + name, output), []))
            elif reference.startswith("var."):
                targets.update(variables.get((env, instance, reference[4:]), []))
            else:
                target = refs.get((env, instance, reference))
                if target:
                    targets.add(target)
        return targets

    def terraform(directory, env, instance="root", ancestry=()):
        if (directory, env, instance) in visited:
            return
        if directory in ancestry or len(ancestry) >= 12:
            omitted["module_recursion_limit"] += 1
            return
        visited.add((directory, env, instance))
        files = {p: v for p, v in tf.items() if str(PurePosixPath(p).parent) == directory}
        for path, value in files.items():
            for block in value.get("resource", []):
                for resource, instances in block.items():
                    if resource not in AWS:
                        continue
                    for name, attrs in instances.items():
                        category, technology = AWS[resource]
                        key = node(
                            path + resource + name + instance,
                            category,
                            (technology + " · " + name)[:100],
                            technology,
                            path,
                            re.escape(resource),
                            env=env,
                            basis="configuration",
                            role=f"Khai báo {instance} cho {env}; chưa xác minh đã triển khai.",
                        )
                        refs[(env, instance, resource + "." + name)] = key
                        resource_attrs[(env, instance, key)] = attrs
        modules = [
            (path, name, attrs)
            for path, value in files.items()
            for block in value.get("module", [])
            for name, attrs in block.items()
        ]
        # Dependencies may be declared after their consumers. Resolve module input
        # bindings in dependency order, without evaluating HCL or downloading code.
        pending = list(modules)
        while pending:
            ready = next(
                (
                    m
                    for m in pending
                    if not any(
                        other[1] != m[1]
                        and re.search(r"\bmodule\." + re.escape(other[1]) + r"\.", json.dumps(m[2]))
                        for other in pending
                    )
                ),
                pending[0],
            )
            pending.remove(ready)
            path, name, attrs = ready
            source = attrs.get("source", "")
            child_instance = instance + "." + name
            if isinstance(source, str) and source.startswith("."):
                child = posixpath.normpath(posixpath.join(directory, source))
                if child.startswith("../") or child == "..":
                    omitted["module_path_escape"] += 1
                    continue
                for key, value in attrs.items():
                    variables[(env, child_instance, key)] = referenced(value, env, instance)
                terraform(child, env, child_instance, (*ancestry, directory))
            else:
                key = node(
                    path + name + instance,
                    "infrastructure",
                    "Module " + name,
                    "Terraform module",
                    path,
                    r'\bmodule\s+"' + re.escape(name) + '"',
                    env=env,
                    basis="configuration",
                    role="Module bên ngoài được khai báo; chưa tải hoặc thực thi.",
                )
                # An external module has unknown outputs. Do not wire those outputs
                # to every resource in a module or invent the missing implementation.
        for value in files.values():
            for block in value.get("output", []):
                for name, attrs in block.items():
                    outputs[(env, instance, name)] = referenced(attrs.get("value"), env, instance)

    for path in tf:
        if "/modules/" in "/" + path:
            continue
        directory = str(PurePosixPath(path).parent)
        env = next(
            (
                p
                for p in PurePosixPath(path).parts
                if p in {"dev", "production", "staging", "prod", "local"}
            ),
            "configuration",
        )
        terraform(directory, "production" if env == "prod" else env)
    for (env, instance, source), attrs in resource_attrs.items():
        path = proofs[components[source].evidence_ids[0]].path
        for target in referenced(attrs, env, instance):
            connect(
                source,
                target,
                "Tham chiếu cấu hình",
                "configuration",
                path,
                condition=f"Cấu hình {env}; chưa xác minh đã triển khai",
            )

    # Environment summary cards belong to the overview as configuration pointers,
    # not a combined deployment. Full resource topology remains in its own view.
    environment_sources = {}
    for component in list(components.values()):
        if component.environment != "application":
            environment_sources.setdefault(
                component.environment, proofs[component.evidence_ids[0]].path
            )
    for environment, path in environment_sources.items():
        node(
            "deployment-" + environment,
            "infrastructure",
            "Hạ tầng " + environment,
            "Terraform",
            path,
            basis="configuration",
            role=(
                f"Có cấu hình cho môi trường {environment}. "
                "Chọn góc nhìn tương ứng để xem tài nguyên và tham chiếu; "
                "chưa xác minh đã triển khai."
            ),
        )

    import yaml

    for path, content in clean.items():
        name = PurePosixPath(path).name.casefold()
        if name not in {
            "compose.yml",
            "compose.yaml",
            "docker-compose.yml",
            "docker-compose.yaml",
        } and not path.startswith(".github/workflows/"):
            continue
        if len(re.findall(r"(?:^|\s)[&*][a-zA-Z_][a-zA-Z0-9_-]*", content)) > 30:
            omitted["yaml_alias_limit"] += 1
            continue
        try:
            config = yaml.safe_load(content)
        except yaml.YAMLError:
            omitted["invalid_yaml"] += 1
            continue
        if not isinstance(config, dict):
            continue
        if path.startswith(".github/workflows/"):
            if config.get("jobs"):
                node(
                    path,
                    "tooling",
                    "CI/CD · " + PurePosixPath(path).stem,
                    "GitHub Actions",
                    path,
                    env="ci",
                    basis="configuration",
                    role="Quy trình build/test/deploy được khai báo; chưa "
                    "chạy trong lần phân tích này.",
                )
            continue
        services = config.get("services", {})
        if not isinstance(services, dict):
            continue
        local = {}
        for name, service in services.items():
            if not isinstance(service, dict):
                continue
            image = str(service.get("image", ""))
            technology = next(
                (
                    tech
                    for prefix, tech in (
                        ("mongo", "MongoDB"),
                        ("postgres", "PostgreSQL"),
                        ("redis", "Redis"),
                        ("mysql", "MySQL"),
                        ("rabbitmq", "RabbitMQ"),
                    )
                    if image.split("/")[-1].startswith(prefix)
                ),
                "Docker service",
            )
            category = (
                "database"
                if technology in {"MongoDB", "PostgreSQL", "Redis", "MySQL"}
                else "messaging"
                if technology == "RabbitMQ"
                else "infrastructure"
            )
            local_label = (
                "Local · " + str(name)
                if normalize_build_context(path, service) is not None
                else str(name)
            )
            local[name] = node(
                path + str(name),
                category,
                local_label[:100],
                technology,
                path,
                env="local",
                basis="configuration",
                role="Service được khai báo trong Compose local; chưa xác minh đang chạy.",
            )
        for name, service in services.items():
            if name not in local or not isinstance(service, dict):
                continue
            dependencies = service.get("depends_on", [])
            if isinstance(dependencies, (list, dict)):
                for dependency in dependencies:
                    if dependency in local:
                        connect(
                            local[name],
                            local[dependency],
                            "Phụ thuộc khởi động",
                            "configuration",
                            path,
                            condition="Theo depends_on; không chứng minh có kết nối mạng.",
                        )
        promote_compose_services(path, services, clean, scopes, components, node, connect, evidence)

    subsystems = discover_parts(
        clean, syntax, node, connect, evidence, components, edges, proofs, identity
    )
    discover_package_modules(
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
    )
    for key in logical_modules:
        if key in components:
            components[key].assessment = "inferred"
            components[key].unit_kind = "logical"
    merged_components = reconcile_overview_components(components, edges, proofs)
    for subsystem in subsystems:
        remapped = [merged_components.get(i, i) for i in subsystem.component_ids]
        subsystem.component_ids = list(dict.fromkeys(i for i in remapped if i in components))
    discover_inter_service_calls(clean, components, edges, proofs, node, connect, evidence=evidence)

    # Polyglot External Service detection (Payment/Bank/Email/OAuth/Cloud APIs) after all
    # Compose & language services have been reconciled into canonical overview nodes.
    external_detectors = [d for d in detectors if d[0] == "external"]
    polyglot_ext = SOURCE_EXT | {".java", ".kt", ".go", ".cs", ".php", ".rb", ".properties"}
    scope_owners: list[tuple[str, str]] = []
    seen_prefixes: set[str] = set()
    for (prefix, _cat), cid in scopes.items():
        resolved_cid = merged_components.get(cid, cid)
        if resolved_cid in components and prefix and prefix not in seen_prefixes:
            seen_prefixes.add(prefix)
            scope_owners.append((prefix, resolved_cid))
    wrappers = {"src", "services", "microservices", "apps", "packages", "modules"}
    for cid, comp in components.items():
        if (
            comp.environment != "application"
            or comp.technology in {"Logical service", "Logical module"}
            or comp.category
            not in {
                "backend",
                "frontend",
                "worker",
                "infrastructure",
            }
        ):
            continue
        for eid in comp.evidence_ids:
            ev = proofs.get(eid)
            if not ev or "/" not in ev.path:
                continue
            parts = ev.path.split("/")
            if len(parts) >= 3 and parts[0].casefold() in wrappers:
                prefix = f"{parts[0]}/{parts[1]}/"
            elif len(parts) >= 2 and parts[0].casefold() not in wrappers:
                prefix = f"{parts[0]}/"
            else:
                continue
            if prefix not in seen_prefixes:
                seen_prefixes.add(prefix)
                scope_owners.append((prefix, cid))
    scope_owners.sort(key=lambda item: len(item[0]), reverse=True)
    for path in text:
        if PurePosixPath(path).suffix.casefold() not in polyglot_ext:
            continue
        matched_owner = next(
            (cid for prefix, cid in scope_owners if path.startswith(prefix)),
            None,
        )
        if not matched_owner:
            continue
        for category, technology, pattern, label, kind in external_detectors:
            if not observed(path, pattern):
                continue
            target = store_node(path, category, technology, pattern)
            proto = "SMTP" if "smtp" in technology.casefold() else "HTTPS/REST"
            connect(matched_owner, target, label, kind, path, pattern, protocol=proto)
    _attach_client_and_edge_entry(clean, components, edges, proofs, node, connect)
    enrich_static_service_interactions(clean, components, edges, proofs)
    # CI-only results must not suppress the application/documentation fallback.
    if not any(c.environment == "application" for c in components.values()) and clean:
        readme = next((p for p in clean if PurePosixPath(p).name.lower() == "readme.md"), None)
        if readme:
            node(
                "documentation",
                "tooling",
                "Giới thiệu dự án",
                "Documentation",
                readme,
                basis="documentation",
                role="Chưa đủ bằng chứng mã/cấu hình để dựng luồng hệ "
                "thống. Nội dung tài liệu được giữ riêng.",
            )
        elif not any(PurePosixPath(p).name == "package.json" for p in clean):
            first = next(iter(clean))
            key = node(
                "unclassified",
                "other",
                "Phần dự án cần tìm hiểu thêm",
                "Chưa xác định",
                first,
                role=(
                    "Đã đọc nguồn nhưng chưa nhận diện được vai trò; có thể dùng AI "
                    "đọc trong phạm vi đã đồng ý."
                ),
            )
            components[key].unit_kind = "logical"
    if len(components) > 500:
        omitted["component_limit"] += len(components) - 500
        components = dict(list(components.items())[:500])
    eligible_edges = {
        k: e for k, e in edges.items() if e.source in components and e.target in components
    }
    if len(eligible_edges) > 1000:
        omitted["relationship_limit"] += len(eligible_edges) - 1000
    edges = dict(list(eligible_edges.items())[:1000])
    for subsystem in subsystems:
        subsystem.component_ids = [i for i in subsystem.component_ids if i in components]
    group_list = [
        SystemGroup(
            id="group-" + cat,
            label=label,
            category=cat,
            component_ids=[c.id for c in components.values() if c.category == cat],
        )
        for cat, label in CATEGORIES.items()
        if any(c.category == cat for c in components.values())
    ]
    views = []
    environments = sorted(
        {c.environment for c in components.values()} - {"application", "ci", "local"}
    )
    for env in ["overview", *environments]:
        selected = {
            c.id
            for c in components.values()
            if c.environment == ("application" if env == "overview" else env)
        }
        views.append(
            SystemView(
                id=env,
                label={
                    "overview": "Tổng quan dự án",
                    "dev": "AWS Dev",
                    "production": "AWS Production",
                    "configuration": "Hạ tầng cấu hình",
                    "staging": "Môi trường Staging",
                }.get(env, env),
                description="Theo mã nguồn"
                if env == "overview"
                else "Theo cấu hình; chưa xác minh hạ tầng đang chạy",
                component_ids=sorted(selected),
                relationship_ids=[e.id for e in edges.values() if {e.source, e.target} <= selected],
            )
        )
    flows = []
    comp_by_id = {c.id: c for c in components.values()}
    overview_edges = [
        e
        for e in edges.values()
        if comp_by_id.get(e.source)
        and comp_by_id.get(e.target)
        and comp_by_id[e.source].environment == "application"
        and comp_by_id[e.target].environment == "application"
    ]
    seen_flow_keys: set[tuple[str, ...]] = set()
    for edge in overview_edges:
        if edge.kind != "request":
            continue
        src_comp = comp_by_id[edge.source]
        tgt_comp = comp_by_id[edge.target]
        downstream_edges = [
            e
            for e in overview_edges
            if e.source == edge.target
            and e.kind in {"storage", "message", "authorization", "request"}
            and e.target != edge.source
        ]
        chain = [edge.id, *(e.id for e in downstream_edges)]
        # Extend 1 hop beyond any Event Bus / Message Broker to include consumers/workers.
        broker_ids = {
            e.target
            for e in downstream_edges
            if comp_by_id.get(e.target) and comp_by_id[e.target].category == "messaging"
        }
        worker_labels: list[str] = []
        for broker_id in sorted(broker_ids):
            for peer_edge in overview_edges:
                if peer_edge.id in chain:
                    continue
                other = (
                    peer_edge.target
                    if peer_edge.source == broker_id
                    else peer_edge.source
                    if peer_edge.target == broker_id
                    else None
                )
                if other and other not in {edge.source, edge.target}:
                    peer_comp = comp_by_id.get(other)
                    if peer_comp and peer_comp.category not in {"database", "messaging"}:
                        chain.append(peer_edge.id)
                        if peer_comp.label not in worker_labels:
                            worker_labels.append(peer_comp.label)
        flow_key = tuple(chain[:20])
        if flow_key in seen_flow_keys:
            continue
        seen_flow_keys.add(flow_key)

        entry_tag = (
            src_comp.technology
            if src_comp.technology not in {"Docker service", "Logical service", "Logical module"}
            else src_comp.label
        )
        stages = [f"{src_comp.label} ({entry_tag})", tgt_comp.label]
        downstream_notes: list[str] = []
        for de in downstream_edges:
            dc = comp_by_id.get(de.target)
            if not dc:
                continue
            low_tech = dc.technology.casefold()
            if dc.category == "database" and any(
                k in low_tech for k in ("cache", "redis", "memcached", "valkey")
            ):
                downstream_notes.append(f"Cache {dc.label}")
            elif dc.category == "database":
                downstream_notes.append(f"DB {dc.label}")
            elif dc.category == "messaging":
                downstream_notes.append(f"Event Bus {dc.label}")
            else:
                downstream_notes.append(dc.label)
        if downstream_notes:
            stages.append(" / ".join(downstream_notes[:3]))
        if worker_labels:
            stages.append("Worker " + ", ".join(worker_labels[:2]))
        flow_label = " → ".join(stages)[:100]
        flows.append(
            SystemFlow(
                id="flow-" + edge.id,
                label=flow_label,
                description=(
                    f"Luồng End-to-End từ {src_comp.label} ({entry_tag}) qua {tgt_comp.label}"
                    + (f" tới {', '.join(downstream_notes[:4])}" if downstream_notes else "")
                    + (
                        f" và xử lý tiếp bởi {', '.join(worker_labels[:2])}"
                        if worker_labels
                        else ""
                    )
                    + "; quan sát từ mã/cấu hình, chưa phải runtime trace."
                ),
                relationship_ids=chain[:20],
            )
        )
    if not syntax:
        limitations.append(
            "Quan hệ mã được dò từ mẫu cú pháp có giới hạn; chưa có capture AST cho lượt này."
        )
    limitations += [
        "Không thực thi dự án đầu vào hoặc xác minh tài nguyên cloud đang hoạt động.",
        "Dependencies, imports và cấu hình riêng lẻ không chứng minh toàn bộ hành vi runtime.",
    ]
    unclassified = not components or any(
        c.category == "other" or c.technology == "Documentation" for c in components.values()
    )
    unsupported = sorted(
        p
        for p in clean
        if PurePosixPath(p).suffix
        in {".go", ".rs", ".php", ".rb", ".cs", ".cpp", ".kt", ".swift", ".dart", ".zig"}
    )
    for c in components.values():
        if c.basis == "documentation":
            c.assessment = "documented"
    return SystemDocument(
        schema_version="2.0.0",
        profile=PROFILE,
        analyzer_version=ANALYZER_VERSION,
        subsystems=subsystems,
        repository_url=url,
        commit=commit,
        title="Kiến trúc tổng thể dự án",
        introduction="Các thành phần được tìm thấy trong mã nguồn và c"
        "ấu hình, kèm các quan hệ có bằng chứng. Chọn môi"
        " trường hoặc nhóm để xem sâu.",
        components=list(components.values()),
        relationships=list(edges.values()),
        groups=group_list,
        views=views,
        flows=flows,
        evidence=list(proofs.values()),
        coverage=SystemCoverage(
            read_files=len(sources),
            indexed_files=len(clean),
            inventory_entries=inventory_entries or len(sources),
            eligible_files=len(sources),
            skipped=dict(omitted),
            partial=bool(omitted) or bool(unsupported) or unclassified,
            ast_files=len(syntax or {}),
            limitations=[],
            unsupported_files=unsupported,
            unresolved=(
                [
                    "Chưa xác định đầy đủ vai trò từ mã/cấu hình; "
                    "bản đồ và tài liệu đã đọc vẫn được giữ."
                ]
                if unclassified
                else []
            )
            + (
                [
                    (
                        "Một số ngôn ngữ chưa có parser chuyên sâu; tổng quan chỉ dựa "
                        "trên tài liệu/cấu hình và nguồn chọn lọc."
                    )
                ]
                if unsupported
                else []
            ),
        ),
        created_at=datetime.now(UTC).isoformat(),
        limitations=limitations,
    )
