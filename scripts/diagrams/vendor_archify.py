"""Reproducible mechanical vendoring of the authorized, pinned Archify layout runtime."""

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PIN = "fe63737a"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, nargs="?")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    destination = ROOT / "backend/src/smartregression/vendor/archify"
    if args.check:
        manifest = json.loads((destination / "provenance.json").read_text("utf-8"))
        for relative, digest in manifest["files"].items():
            path = destination / relative
            if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise SystemExit("vendor_integrity_failed")
        print(f"Verified {len(manifest['files'])} pinned vendor files and local patch hashes.")
        return
    if args.source is None:
        parser.error("source or --check required")
    source = args.source.resolve(strict=True)
    revision = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
    ).strip()
    if not revision.startswith(PIN):
        raise SystemExit("unexpected_archify_revision")
    destination.mkdir(parents=True, exist_ok=True)
    names = ["LICENSE", "NOTICE", "LICENSE-MIT", "THIRD_PARTY_NOTICES.md"]
    selected = [source / name for name in names] + [source / "archify" / name for name in names]
    for directory in ["renderers/shared", "renderers/architecture", "renderers/tree", "locales"]:
        selected.extend((source / "archify" / directory).rglob("*"))
    selected += [
        source / "archify/assets/template.html",
        source / "archify/assets/JetBrainsMono-OFL.txt",
    ]
    manifest = {}
    for path in selected:
        if path.is_symlink():
            raise SystemExit("unexpected_vendor_symlink")
        if not path.is_file():
            continue
        relative = path.relative_to(source)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        manifest[relative.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    analysis = {
        "typescript.cjs": "vendor/typescript.cjs",
        "LICENSE": "LICENSE",
        "LICENSES.txt": "vendor/LICENSES.txt",
    }
    for name, relative in analysis.items():
        target = destination / "analysis" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / "archify/modules/code-analysis" / relative, target)
        manifest["analysis/" + name] = hashlib.sha256(target.read_bytes()).hexdigest()
    cli = "archify/renderers/shared/cli.mjs"
    upstream_hash = manifest[cli]
    patch = ROOT / "scripts/diagrams/archify-embedding.patch"
    subprocess.run(["git", "apply", "--check", str(patch)], cwd=destination, check=True)
    subprocess.run(["git", "apply", str(patch)], cwd=destination, check=True)
    manifest[cli] = hashlib.sha256((destination / cli).read_bytes()).hexdigest()
    (destination / "provenance.json").write_text(
        json.dumps(
            {
                "source": "https://github.com/tt-a1i/archify",
                "revision": revision,
                "purpose": "native tree/architecture rendering and bounded TypeScript AST capture",
                "patches": {
                    cli: {
                        "upstream_sha256": upstream_hash,
                        "patch": "scripts/diagrams/archify-embedding.patch",
                        "description": (
                            "Validated HTML stdout embedding and SVG semantic group styles"
                        ),
                    }
                },
                "analysis": {
                    "compiler": "TypeScript 5.9.3",
                    "licenses": ["analysis/LICENSE", "analysis/LICENSES.txt"],
                },
                "files": manifest,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(
        f"Vendored {len(manifest)} files from {revision}; "
        "no installation or project source executed."
    )


if __name__ == "__main__":
    main()
