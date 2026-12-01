"""Operate only the user's named ABC fixture through real services, no generation."""

import argparse
import json
from contextlib import ExitStack
from pathlib import Path

from sqlalchemy import text

from smartregression.composition import (
    account_service,
    personal_project_service,
    product_explorer_service,
    product_repository_job_service,
)
from smartregression.contracts.repository_jobs import RepositoryJobInput


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--changes", action="store_true")
    args = parser.parse_args()
    with ExitStack() as stack:
        auth, _ = account_service(stack, required=True)
        project = "f7bcd0d4-1101-4d5e-9a48-6f865763828e"
        with auth.store.engine.connect() as connection:
            owner = str(
                connection.execute(
                    text("SELECT owner_id FROM smartregression.web_projects WHERE id=:id"),
                    {"id": project},
                ).scalar_one()
            )
        projects = personal_project_service(auth)
        explorer = product_explorer_service(auth)
        service = product_repository_job_service(auth, projects, explorer, None)
        job, created = service.create(
            owner,
            project,
            RepositoryJobInput(
                operation="changes" if args.changes else "index",
                commit="7dbb808417af25a379027cb43231418effe8f4cd",
                idempotency_key="uxupgrade-abc-changes-v1"
                if args.changes
                else "uxupgrade-abc-index-v2",
            ),
        )
        print(
            json.dumps({"created": created, "job": str(job.id), "status": job.status}), flush=True
        )
        original = service.store.progress

        def observed(*args, **kwargs):
            original(*args, **kwargs)
            print(
                json.dumps(
                    {
                        "processed": args[4],
                        "total": args[5],
                        "phase": args[6],
                        "status": args[7] if len(args) > 7 else "reading",
                    }
                ),
                flush=True,
            )

        service.store.progress = observed
        if not created and job.status in {"failed", "interrupted"}:
            service.store.resume(owner, project, str(job.id))
            created = True
        if created:
            service.execute(owner, project, str(job.id))
        final = service.store.get(owner, project, str(job.id))
        result = final.model_dump(mode="json")
        out = Path("var/ux-upgrade")
        out.mkdir(parents=True, exist_ok=True)
        (out / ("abc-changes.json" if args.changes else "abc-index.json")).write_text(
            json.dumps(result, ensure_ascii=False, indent=2), "utf-8"
        )
        print(
            json.dumps(
                {
                    "status": final.status,
                    "error_code": final.error_code,
                    "changed_files": len(final.result.get("changes", [])) if final.result else None,
                }
            ),
            flush=True,
        )
        if final.status not in {"completed", "partial"}:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
