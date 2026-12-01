"""Explicit operator acceptance on the user's named public project; metadata only."""

import argparse
import json
from contextlib import ExitStack, contextmanager
from pathlib import Path

from sqlalchemy import text

from smartregression.composition import account_service, personal_project_service


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-id", required=True, type=__import__("uuid").UUID)
    args = parser.parse_args()
    project_id = str(args.project_id)
    with ExitStack() as stack:
        auth, _ = account_service(stack, required=True)
        with auth.store.engine.connect() as conn:
            owner = str(
                conn.execute(
                    text("SELECT owner_id FROM smartregression.web_projects WHERE id=:id"),
                    {"id": project_id},
                ).scalar_one()
            )
        projects = personal_project_service(auth)
        project = projects.get(owner, project_id)
        sync = projects.repository_sync
        upstream = sync.source_factory
        responses = []

        @contextmanager
        def observed(url):
            with upstream(url) as source:
                source.client.event_hooks["response"].append(
                    lambda response: responses.append(response.status_code)
                )
                yield source

        sync.source_factory = observed

        def counts():
            with auth.store.engine.connect() as conn:
                return {
                    table: conn.execute(
                        text(
                            "SELECT count(*) FROM smartregression."
                            + table
                            + " WHERE project_id=:id"
                        ),
                        {"id": project_id},
                    ).scalar_one()
                    for table in (
                        "web_repository_jobs",
                        "web_ai_requests",
                    )
                }

        before = counts()
        job, created = sync.request(project)
        sync.process_once(str(job["id"]))
        status = sync.status(project, owner)
        assert status.repository and status.cache_status == "fresh", status.error_code
        initial = list(responses)
        responses.clear()
        for _ in range(5):
            assert sync.overview(project.repository_url) == status.repository
        repeated, duplicate_created = sync.request(project)
        assert not duplicate_created and repeated["id"] == job["id"]
        sync.process_once(str(repeated["id"]))
        assert responses == [] and counts() == before
        with observed(project.repository_url) as source:
            conditional = source.metadata(sync.store.payload(project.repository_url))
        assert conditional["overview"]["commits"][0]["sha"] == status.repository.commits[0].sha
        result = {
            "passed": True,
            "repository_url": project.repository_url,
            "default_branch": status.repository.default_branch,
            "latest_commit": status.repository.commits[0].sha,
            "commits": len(status.repository.commits),
            "new_check": created,
            "initial_http_statuses": initial,
            "cached_and_duplicate_requests": 0,
            "conditional_http_statuses": responses,
            "source_jobs_created": 0,
            "ai_requests_created": 0,
            "token_configured": status.token_configured,
        }
        output = Path("var/repo-sync-20261201")
        output.mkdir(parents=True, exist_ok=True)
        (output / "live-github.json").write_text(json.dumps(result, indent=2), "utf-8")
        print(json.dumps(result))


if __name__ == "__main__":
    main()
