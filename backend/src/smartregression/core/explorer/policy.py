"""Shared eligibility for web snapshot source and assistance; no source execution."""

from pathlib import PurePosixPath

from smartregression.core.explorer.parsing import is_js_ts_path
from smartregression.core.retrieval.exclusions import exclusion_reason


def source_allowed(path: str, raw: bytes) -> bool:
    check = str(PurePosixPath(path).with_suffix(".py")) if is_js_ts_path(path) else path
    if path.rsplit("/", 1)[-1] in {"pyproject.toml", "package.json", "setup.cfg", "tsconfig.json"}:
        check = path.rsplit("/", 1)[0] + "/README.md" if "/" in path else "README.md"
    return exclusion_reason(check, raw) is None
