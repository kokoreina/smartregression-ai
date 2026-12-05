"""Pure structural detector for microservice / multi-service repositories."""

from __future__ import annotations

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
_SERVICE_ROOT_DIRS = frozenset({"services", "microservices", "apps", "packages"})


def _is_dockerfile(name_low: str) -> bool:
    return (
        name_low == "dockerfile"
        or name_low.startswith("dockerfile.")
        or name_low.endswith(".dockerfile")
    )


def _is_compose_file(name_low: str) -> bool:
    return (
        name_low.startswith("docker-compose") or name_low.startswith("compose")
    ) and name_low.endswith((".yml", ".yaml"))


def _is_service_manifest(name_low: str) -> bool:
    return name_low in _MANIFEST_NAMES or _is_dockerfile(name_low) or name_low.endswith(".csproj")


def is_microservice_repository(paths: Iterable[str]) -> bool:
    """Return True when repository paths show microservice / multi-service structure."""
    dockerfiles = 0
    service_dirs: set[str] = set()
    named_service_roots: set[str] = set()

    for raw in paths:
        norm = raw.strip().lstrip("/")
        if not norm:
            continue
        parts = PurePosixPath(norm).parts
        if not parts:
            continue
        lower_parts = tuple(p.lower() for p in parts)
        filename = lower_parts[-1]

        if _is_compose_file(filename) or filename in {"skaffold.yaml", "tiltfile"}:
            return True
        if any(part in _ORCHESTRATION_DIRS for part in lower_parts[:-1]):
            return True
        if _is_dockerfile(filename):
            dockerfiles += 1
            if dockerfiles >= 2:
                return True

        # Multi-service layout under services/, microservices/, apps/, packages/
        for idx, part in enumerate(lower_parts[:-1]):
            if part in _SERVICE_ROOT_DIRS and idx + 1 < len(lower_parts) - 1:
                svc_key = "/".join(lower_parts[: idx + 2])
                if _is_service_manifest(filename):
                    service_dirs.add(svc_key)
                    if len(service_dirs) >= 2:
                        return True

        # Top-level *-service / *_service directories with a manifest
        if (
            len(lower_parts) >= 2
            and (lower_parts[0].endswith("-service") or lower_parts[0].endswith("_service"))
            and _is_service_manifest(filename)
        ):
            named_service_roots.add(lower_parts[0])
            if len(named_service_roots) >= 2:
                return True

    return False
