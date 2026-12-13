"""Pure structural detector for true microservice / multi-service repositories."""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import PurePosixPath

_MANIFEST_NAMES = frozenset(
    {
        "package.json",
        "pyproject.toml",
        "requirements.txt",
        "go.mod",
        "pom.xml",
        "build.gradle",
        "build.gradle.kts",
        "cargo.toml",
        "dockerfile",
    }
)
_ORCHESTRATION_DIRS = frozenset({"k8s", "kubernetes", "helm", "charts", "dapr"})
_SERVICE_ROOT_DIRS = frozenset({"services", "microservices", "src"})
_NON_APP_TOP_DIRS = frozenset(
    {
        "scripts",
        "script",
        "deploy",
        "deployment",
        "deployments",
        "infra",
        "infrastructure",
        "terraform",
        "docs",
        "doc",
        "documentation",
        "tests",
        "test",
        "e2e",
        "examples",
        "example",
        "benchmarks",
        "benchmark",
        "tools",
        "tooling",
        "migrations",
        "migration",
        "database",
        "databases",
        "db",
        "packages",
        "libs",
        "lib",
        "shared",
        "common",
        ".agents",
        ".agent",
        ".github",
        "vendor",
        "external",
        "external-systems",
    }
)
_NON_DOMAIN_SERVICE_TOKENS = frozenset(
    {
        "frontend",
        "web",
        "client",
        "ui",
        "mobile",
        "ios",
        "android",
        "admin",
        "portal",
        "shared",
        "common",
        "contracts",
        "types",
        "brand",
        "worker",
        "workers",
        "celery",
        "migrate",
        "migration",
        "migrations",
        "migrator",
        "seed",
        "seeder",
        "sync",
        "poller",
        "cron",
        "scheduler",
        "gateway",
        "bff",
        "proxy",
        "nginx",
        "caddy",
        "traefik",
        "envoy",
        "ingress",
        "balancer",
        "storage",
        "minio",
        "mock",
        "stub",
        "simulator",
        "sandbox",
        "external",
        "e2e",
        "test",
        "tests",
        "docs",
        "storybook",
        "runtime",
        "handoff",
    }
)
_GENERIC_MONOLITH_TOKENS = frozenset(
    {
        "backend",
        "server",
        "monolith",
        "api",
        "core",
        "app",
        "main",
        "business",
    }
)


def _is_dockerfile(name_low: str) -> bool:
    return (
        name_low == "dockerfile"
        or name_low.startswith("dockerfile.")
        or name_low.endswith(".dockerfile")
    )


def _is_service_manifest(name_low: str) -> bool:
    return name_low in _MANIFEST_NAMES or _is_dockerfile(name_low) or name_low.endswith(".csproj")


def _is_non_domain_dir(segment: str) -> bool:
    tokens = [t for t in re.split(r"[^a-z0-9]+", segment.lower()) if t]
    if not tokens:
        return True
    if any(t in _NON_DOMAIN_SERVICE_TOKENS for t in tokens):
        return True
    if all(t in _GENERIC_MONOLITH_TOKENS for t in tokens):
        return True
    return False


def is_microservice_repository(paths: Iterable[str]) -> bool:
    """Return True only when repository paths indicate >= 2 distinct domain microservices.

    Rejects single-backend web monoliths (even with docker-compose.yml, frontend+backend
    Dockerfiles, migration/sync/worker sidecars, or multi-app frontend/mobile monorepos).
    """
    domain_service_dirs: set[str] = set()
    named_service_roots: set[str] = set()
    k8s_workloads: set[str] = set()

    for raw in paths:
        norm = raw.strip().replace("\\", "/").lstrip("/")
        if not norm:
            continue
        parts = PurePosixPath(norm).parts
        if not parts:
            continue
        lower_parts = tuple(p.lower() for p in parts)
        filename = lower_parts[-1]
        if any(seg.startswith(".") for seg in lower_parts[:-1]):
            continue

        # 1. Kubernetes / Helm / Dapr workload manifests (require >= 2 distinct YAML manifests)
        if any(part in _ORCHESTRATION_DIRS for part in lower_parts[:-1]):
            if filename.endswith((".yml", ".yaml")) and not filename.startswith(
                ("kustomization", "values", "chart")
            ):
                k8s_workloads.add("/".join(lower_parts))
                if len(k8s_workloads) >= 2:
                    return True
            continue

        if lower_parts[0] in _NON_APP_TOP_DIRS:
            continue

        # 2. Explicit *-service / *_service directories with a manifest (root or nested under apps/)
        for idx in range(min(2, len(lower_parts) - 1)):
            seg = lower_parts[idx]
            if (
                (
                    seg.endswith("-service")
                    or seg.endswith("_service")
                    or (seg.endswith("service") and len(seg) > len("service"))
                )
                and not _is_non_domain_dir(seg)
                and _is_service_manifest(filename)
            ):
                named_service_roots.add("/".join(lower_parts[: idx + 1]))
                if len(named_service_roots) >= 2:
                    return True

        # 3. Multi-service layout under services/, microservices/, src/<svc>/
        for idx, part in enumerate(lower_parts[:-1]):
            if part in _SERVICE_ROOT_DIRS and idx + 1 < len(lower_parts) - 1:
                svc_name = lower_parts[idx + 1]
                if _is_non_domain_dir(svc_name):
                    continue
                svc_key = "/".join(lower_parts[: idx + 2])
                if _is_service_manifest(filename):
                    domain_service_dirs.add(svc_key)
                    if len(domain_service_dirs) >= 2:
                        return True

        # 4. Two distinct top-level domain service directories with their own Dockerfile/manifest
        #    (excluding frontend/web/mobile/worker/gateway/shared/infra/scripts/deploy)
        if len(lower_parts) >= 2 and _is_dockerfile(filename):
            svc_root = lower_parts[0]
            if not _is_non_domain_dir(svc_root) and svc_root not in {"apps", "app"}:
                # Ignore nested runtime/worker folders like ai/runtime/Dockerfile
                if not any(_is_non_domain_dir(seg) for seg in lower_parts[:-1]):
                    domain_service_dirs.add(svc_root)
                    if len(domain_service_dirs) >= 2:
                        return True

    return len(domain_service_dirs | named_service_roots) >= 2
