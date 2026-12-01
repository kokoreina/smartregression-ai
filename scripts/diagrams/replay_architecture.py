"""Read-only diagnostic replay of cached public source; never publishes product data."""

import argparse
import json
from pathlib import Path
from uuid import UUID

from sqlalchemy import text

from smartregression.adapters.architecture_syntax import capture_syntax
from smartregression.adapters.storage.config import load_database_settings
from smartregression.adapters.storage.connection import database_engine
from smartregression.adapters.storage.repository_job_store import signature
from smartregression.auth_config import web_environment
from smartregression.core.architecture_system import discover_system


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-id", type=UUID, required=True)
    args = parser.parse_args()
    with database_engine(
        load_database_settings(web_environment(), allow_loopback_test=True)
    ) as engine:
        with engine.connect() as conn:
            transaction = conn.begin()
            conn.execute(text("SET TRANSACTION READ ONLY"))
            project = (
                conn.execute(
                    text(
                        "SELECT repository_url,deleted FROM smartregression.web_projects "
                        "WHERE id=:id"
                    ),
                    {"id": args.project_id},
                )
                .mappings()
                .one()
            )
            records = (
                conn.execute(
                    text(
                        "SELECT commit,key,payload,payload_digest FROM "
                        "smartregression.web_architecture_sources WHERE project_id=:id "
                        "AND profile='system-architecture/1' ORDER BY commit,key"
                    ),
                    {"id": args.project_id},
                )
                .mappings()
                .all()
            )
            transaction.rollback()
    assert all(signature(r["payload"]) == r["payload_digest"] for r in records)
    commit = max(r["commit"] for r in records)
    sources = {
        r["key"]: r["payload"]["source"]
        for r in records
        if r["commit"] == commit and r["payload"].get("source")
    }
    syntax, batch, size = {}, {}, 0
    for path, source in [*sources.items(), (None, None)]:
        if batch and (path is None or len(batch) >= 250 or size + len(source.encode()) > 4_000_000):
            syntax.update(capture_syntax(batch))
            batch, size = {}, 0
        if path is not None:
            batch[path] = source
            size += len(source.encode())
    doc = discover_system(project["repository_url"], commit, sources, syntax=syntax)
    output = Path("var/architecture-v2/replay")
    output.mkdir(parents=True, exist_ok=True)
    (output / (str(args.project_id) + ".json")).write_text(
        json.dumps(
            {
                "read_only_replay": True,
                "published": False,
                "project_deleted": project["deleted"],
                "document": doc.model_dump(mode="json"),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "published": False,
                "project_deleted": project["deleted"],
                "files": doc.coverage.indexed_files,
                "categories": sorted({c.category for c in doc.components}),
                "overview_components": len(
                    next(v for v in doc.views if v.id == "overview").component_ids
                ),
            }
        )
    )


if __name__ == "__main__":
    main()
