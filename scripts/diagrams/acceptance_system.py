"""Authorized public Kicks acceptance in the owned local product DB, no input execution.

Preview/consent is explicit via --generate. No grants, retry, model or ledger resets.
"""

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
    product_system_architecture_service,
)
from smartregression.contracts.architecture_system import SystemGenerate, SystemJobInput
from smartregression.contracts.projects import ProjectCreate

URL = "https://github.com/PTienhocSE/Kicks-Shoes-AWS"
SHA = "933ae6f1580c9d29aa621ff86e4c04c97506a3c6"
ROOT = Path(__file__).resolve().parents[2] / "var/architecture-system-20261201/product"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    ROOT.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        auth, _ = account_service(stack, required=True)
        projects = personal_project_service(auth)
        with auth.store.engine.connect() as conn:
            owner = str(
                conn.execute(
                    text(
                        "SELECT p.owner_id FROM smartregression.web_projects p "
                        "JOIN smartregression.web_users u ON u.id=p.owner_id "
                        "WHERE p.id='f7bcd0d4-1101-4d5e-9a48-6f865763828e' "
                        "AND u.enabled AND u.verified AND NOT p.deleted"
                    )
                ).scalar_one()
            )
            existing = conn.execute(
                text(
                    "SELECT id FROM smartregression.web_projects WHERE owner_id=:owner "
                    "AND lower(repository_url)=lower(:url) AND NOT deleted"
                ),
                {"owner": owner, "url": URL},
            ).scalar_one_or_none()
        project = (
            projects.get(owner, str(existing))
            if existing
            else projects.create(
                owner,
                ProjectCreate(
                    title="Kicks Shoes · Kiến trúc hệ thống",
                    repository_url=URL,
                    description="Repo public nghiệm thu được người dùng lựa chọn.",
                ),
            )
        )
        project_id = str(project.id)
        ai = product_ai_service(
            auth, SimpleNamespace(store=SimpleNamespace(report=lambda *_: None)), recover=False
        )
        service = product_system_architecture_service(auth, projects, ai)
        job, created = service.prepare(
            owner,
            project_id,
            SystemJobInput(commit=SHA, idempotency_key="system-kicks-static-" + SHA),
        )
        if created:
            service.execute(owner, project_id, str(job.id))
        elif job.status in {"interrupted", "failed"}:
            service.execute(owner, project_id, str(job.id), resume=True)
        state = service.store.get(owner, project_id, str(job.id))
        doc = service.store.document(owner, project_id, SHA, origin="static")
        summary = {
            "project": project_id,
            "commit": SHA,
            "static_status": state.status,
            "error_code": state.error_code,
            "ai_job_created": False,
        }
        if not doc:
            (ROOT / "result.json").write_text(json.dumps(summary, indent=2), "utf-8")
            print(json.dumps(summary), flush=True)
            return
        (ROOT / "static.json").write_text(doc.model_dump_json(indent=2), "utf-8")
        preview = service.context(owner, project_id, SHA)
        (ROOT / "context-preview.json").write_text(preview.model_dump_json(indent=2), "utf-8")
        quota = ai.store.quota(owner)
        summary.update(
            components=len(doc.components),
            relationships=len(doc.relationships),
            packets=len(preview.packets),
            generations=preview.generation_limit,
            quota=quota.model_dump(),
        )
        print(json.dumps(summary), flush=True)
        if args.generate:
            body = SystemGenerate(
                commit=SHA,
                context_hash=preview.context_hash,
                preview_id=preview.preview_id,
                allow_metadata_egress=True,
                allow_excerpt_egress=True,
                idempotency_key="system-kicks-ai-" + preview.context_hash[:40],
            )
            # Authorized plan permits this public source. Preview is saved before
            # consent/generation; real account and campaign quotas still apply.
            job, created = service.generate(owner, project_id, body)
            if created:
                service.execute(owner, project_id, str(job.id))
            final = service.store.get(owner, project_id, str(job.id))
            artifact = service.store.document(owner, project_id, SHA)
            summary.update(
                ai_job_created=created,
                ai_status=final.status,
                ai_error=final.error_code,
                origin=artifact.origin,
                model=artifact.model,
            )
            (ROOT / "latest.json").write_text(artifact.model_dump_json(indent=2), "utf-8")
        (ROOT / "result.json").write_text(json.dumps(summary, indent=2), "utf-8")
        print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
