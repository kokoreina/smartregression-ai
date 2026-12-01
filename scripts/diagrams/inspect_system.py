"""Explicit public-repo static acceptance; never executes source or calls an AI model."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack
from pathlib import Path

from smartregression.adapters.architecture_renderer import render_native
from smartregression.adapters.architecture_syntax import capture_syntax
from smartregression.composition import account_service, product_github_gate, repository_web_service
from smartregression.contracts.repository import RepositoryLookup
from smartregression.core.architecture_system import discover_system
from smartregression.core.retrieval.exclusions import contains_recognized_secret


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository-url", required=True)
    parser.add_argument("--commit")
    args = parser.parse_args()
    url = RepositoryLookup(repository_url=args.repository_url).repository_url
    with ExitStack() as stack:
        auth, _ = account_service(stack, required=True)
        service = repository_web_service(gate=product_github_gate(auth))
        with service.source_factory(url) as source:
            overview = source.inspect()
            sha = args.commit or overview.commits[0].sha
            tree, entries = source.architecture_manifest(sha)
        root = Path("var/architecture-system-20261201") / ("public-" + sha)
        root.mkdir(parents=True, exist_ok=True)
        sources_file = root / "sources.json"
        sources = json.loads(sources_file.read_text("utf-8")) if sources_file.exists() else {}
        selected, size = [], 0
        for e in entries:
            if len(selected) < 2000 and size + e.size <= 16_000_000:
                selected.append(e)
                size += e.size
        skipped = {}
        for index in range(0, len(selected), 150):
            pending = [e for e in selected[index : index + 150] if e.path not in sources]
            if not pending:
                continue
            with service.source_factory(url) as source:
                source.verify_public()
                source.prepare_web_batch(sha, tree)

                def read(entry):
                    raw = source.web_blob(sha, entry)
                    try:
                        text = raw.decode("utf-8")
                    except UnicodeError:
                        return entry.path, None
                    if contains_recognized_secret(text) or "\0" in text:
                        return entry.path, None
                    return entry.path, text

                with ThreadPoolExecutor(max_workers=4) as pool:
                    for future in as_completed([pool.submit(read, e) for e in pending]):
                        path, text = future.result()
                        sources[path] = text
                sources_file.write_text(json.dumps(sources, ensure_ascii=False), "utf-8")
            print(json.dumps({"read": len(sources), "selected": len(selected)}), flush=True)
        for text in sources.values():
            if text is None:
                skipped["excluded_content"] = skipped.get("excluded_content", 0) + 1
        allowed = {p: t for p, t in sources.items() if t is not None}
        syntax = capture_syntax(allowed)
        doc = discover_system(
            url, sha, allowed, syntax=syntax, inventory_entries=len(tree.entries), skipped=skipped
        )
        (root / "document.json").write_text(doc.model_dump_json(indent=2), "utf-8")
        for view in doc.views:
            result = render_native(doc, view.id)
            (root / (view.id + ".html")).write_text(result["html"], "utf-8")
        summary = {
            "repository": url,
            "branch": overview.default_branch,
            "commit": sha,
            "files": len(allowed),
            "ast_files": len(syntax),
            "components": len(doc.components),
            "relationships": len(doc.relationships),
            "groups": [g.label for g in doc.groups],
            "views": [v.id for v in doc.views],
            "ai_calls": 0,
        }
        (root / "summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False), "utf-8"
        )
        print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
