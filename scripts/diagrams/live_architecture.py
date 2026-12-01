"""Explicit authorized live architecture smoke; keeps all historical quota/ledgers."""

import argparse
import json
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import text

from smartregression.composition import (
    account_service,
    personal_project_service,
    product_ai_service,
    product_explorer_service,
    product_repository_job_service,
)
from smartregression.contracts.repository_jobs import ArchitectureGenerate


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    project = "f7bcd0d4-1101-4d5e-9a48-6f865763828e"
    commit = "7dbb808417af25a379027cb43231418effe8f4cd"
    with ExitStack() as stack:
        auth, _ = account_service(stack, required=True)
        with auth.store.engine.connect() as connection:
            owner = str(
                connection.execute(
                    text("SELECT owner_id FROM smartregression.web_projects WHERE id=:id"),
                    {"id": project},
                ).scalar_one()
            )
        projects = personal_project_service(auth)
        explorer = product_explorer_service(auth)
        ai = product_ai_service(
            auth, SimpleNamespace(store=SimpleNamespace(report=lambda *_: None)), recover=False
        )
        service = product_repository_job_service(auth, projects, explorer, ai)
        preview = service.preview(owner, project, commit)
        print(
            json.dumps(
                {
                    "files": [p.evidence.path for p in preview.excerpts],
                    "bytes": preview.bytes,
                    "quota": ai.store.quota(owner).model_dump(),
                },
                ensure_ascii=True,
            ),
            flush=True,
        )
        if not args.generate:
            return
        body = ArchitectureGenerate(
            commit=commit,
            context_hash=preview.context_hash,
            allow_metadata_egress=True,
            allow_excerpt_egress=True,
            idempotency_key="architecture-live-smoke-" + preview.context_hash[:30],
        )
        job, created, batch, campaign = service.generate(owner, project, body)
        if created:
            service.execute_architecture(owner, project, str(job.id), batch, campaign, commit)
        result = ai.store.scoped_get(owner, project, str(job.id))
        artifact = service.store.architecture(owner, project, commit=commit, origin="gemini")
        output = {
            "status": result.status,
            "result": result.result.model_dump(mode="json") if result.result else None,
            "artifact": artifact.model_dump(mode="json") if artifact else None,
            "provider_attempt_created": created,
        }
        Path("var/ux-upgrade/live-architecture.json").write_text(
            json.dumps(output, ensure_ascii=False, indent=2), "utf-8"
        )
        print(
            json.dumps(
                {
                    "status": result.status,
                    "error": result.result.error_code if result.result else None,
                    "components": len(artifact.meaning.components) if artifact else 0,
                    "connections": len(artifact.meaning.connections) if artifact else 0,
                    "model": result.result.model if result.result else None,
                }
            ),
            flush=True,
        )
        if result.status != "completed":
            raise SystemExit(1)


if __name__ == "__main__":
    main()
