"""Explicit local acceptance of existing public projects; no grants or source execution."""

import argparse
import json
import platform
import time
import tracemalloc
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import text

from smartregression.adapters.architecture_renderer import render_native
from smartregression.application.architecture_system import signature
from smartregression.composition import (
    account_service,
    personal_project_service,
    product_ai_service,
    product_system_architecture_service,
)
from smartregression.contracts.architecture_system import SystemGenerate, SystemJobInput
from smartregression.core.architecture_system import ANALYZER_VERSION

CASES = {
    "https://github.com/NV-DuyManh/MathVisionKid": "51cd5870ea7743c7b2f68abc5c4283edd2828842",
    "https://github.com/andialbrecht/sqlparse": "7d5bbe37a381913c2e86c135833ce4329c642cd0",
    "https://github.com/PTienhocSE/Kicks-Shoes-AWS": "933ae6f1580c9d29aa621ff86e4c04c97506a3c6",
}
ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--no-trace", action="store_true")
    parser.add_argument("--only", default="")
    args = parser.parse_args()
    output = ROOT / "var/architecture-v2/product"
    output.mkdir(parents=True, exist_ok=True)
    results = []
    with ExitStack() as stack:
        auth, _ = account_service(stack, required=True)
        projects = personal_project_service(auth)
        ai = product_ai_service(
            auth, SimpleNamespace(store=SimpleNamespace(report=lambda *_: None)), recover=False
        )
        service = product_system_architecture_service(auth, projects, ai)
        for url, sha in CASES.items():
            if args.only and args.only.lower() not in url.lower():
                continue
            with auth.store.engine.connect() as conn:
                row = (
                    conn.execute(
                        text(
                            "SELECT p.id,p.owner_id FROM smartregression.web_projects p "
                            "JOIN smartregression.web_users u ON u.id=p.owner_id "
                            "WHERE lower(repository_url)=:url AND NOT p.deleted AND NOT p.archived "
                            "AND u.enabled AND u.verified ORDER BY p.created_at DESC LIMIT 1"
                        ),
                        {"url": url.lower()},
                    )
                    .mappings()
                    .first()
                )
            if not row:
                results.append({"repository": url, "status": "no_active_owned_project"})
                continue
            owner, project = str(row["owner_id"]), str(row["id"])
            started = time.monotonic()
            if not args.no_trace:
                tracemalloc.start()
            job, created = service.prepare(
                owner,
                project,
                SystemJobInput(
                    commit=sha,
                    idempotency_key="architecture-acceptance-"
                    + sha
                    + "-"
                    + signature(ANALYZER_VERSION)[:12],
                ),
            )
            if created or job.status in {"interrupted", "failed"}:
                service.execute(owner, project, str(job.id), resume=not created)
            state = service.store.get(owner, project, str(job.id))
            doc = service.store.document(owner, project, sha, origin="static")
            peak = None
            if not args.no_trace:
                _, peak = tracemalloc.get_traced_memory()
                tracemalloc.stop()
            summary = {
                "repository": url,
                "commit": sha,
                "status": state.status,
                "error_code": state.error_code,
                "seconds": round(time.monotonic() - started, 3),
                "python_peak_bytes": peak,
                "machine": platform.platform(),
                "ai_requested": False,
            }
            if doc:
                summary.update(
                    files=doc.coverage.indexed_files,
                    ast_files=doc.coverage.ast_files,
                    components=len(doc.components),
                    relationships=len(doc.relationships),
                    subsystems=[{"path": s.path, "ecosystem": s.ecosystem} for s in doc.subsystems],
                    categories=sorted({c.category for c in doc.components}),
                    partial=doc.coverage.partial,
                )
                artifact = output / (url.rsplit("/", 1)[-1] + "-static.json")
                artifact.write_text(doc.model_dump_json(indent=2), encoding="utf-8")
                try:
                    native = render_native(doc)
                    (output / (url.rsplit("/", 1)[-1] + "-overview.html")).write_text(
                        native["html"], encoding="utf-8"
                    )
                    summary["native_components"] = native["components"]
                    summary["native_truncated"] = native["truncated"]
                except ValueError as error:
                    summary["native_error"] = str(error)
                if args.generate:
                    preview = service.context(owner, project, sha)
                    summary["quota_before"] = ai.store.quota(owner).model_dump(mode="json")
                    try:
                        generated, fresh = service.generate(
                            owner,
                            project,
                            SystemGenerate(
                                commit=sha,
                                context_hash=preview.context_hash,
                                preview_id=preview.preview_id,
                                allow_metadata_egress=True,
                                allow_excerpt_egress=True,
                                idempotency_key="architecture-v2-live-" + preview.context_hash[:40],
                            ),
                        )
                        if fresh:
                            service.execute(owner, project, str(generated.id))
                        final = service.store.get(owner, project, str(generated.id))
                        summary.update(
                            ai_requested=fresh, ai_status=final.status, ai_error=final.error_code
                        )
                    except Exception as error:
                        summary.update(
                            ai_status="pending",
                            ai_error=getattr(error, "code", type(error).__name__),
                        )
            results.append(summary)
            print(json.dumps(summary, ensure_ascii=True), flush=True)
            (output / "results.json").write_text(
                json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
            )


if __name__ == "__main__":
    main()
