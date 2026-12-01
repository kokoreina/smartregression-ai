"""Actual PostgreSQL: shared public cache, fencing, cooldown and owned API boundary."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from types import SimpleNamespace
from uuid import uuid4

import pytest
from backend.tests.integration.storage.test_projects import projects as projects
from sqlalchemy import text

from smartregression.adapters.github_errors import RepositoryRateLimit
from smartregression.adapters.storage.repository_sync_store import (
    PostgresGitHubGate,
    PostgresRepositorySyncStore,
)
from smartregression.application.auth import AuthFailure
from smartregression.application.repository_sync import RepositorySyncService
from smartregression.contracts.projects import ProjectCreate
from smartregression.contracts.repository import RepositoryOverview


@pytest.fixture
def sync_fixture(request):  # noqa: F811
    projects, user, stranger, owner = request.getfixturevalue("projects")
    url = "https://github.com/sync-fixture/" + uuid4().hex
    project = projects.create(user, ProjectCreate(title="Sync test", repository_url=url))
    store = PostgresRepositorySyncStore(projects.store.engine)
    return store, projects, project, user, stranger, owner


def payload(url, sha="a" * 40):
    return {
        "overview": RepositoryOverview(
            repository_url=url,
            full_name=url.split("github.com/")[1],
            default_branch="main",
            commits=[{"sha": sha, "message": "Test", "date": "", "parents": []}],
        ).model_dump(mode="json")
    }


def test_shared_cache_replays_and_no_network_until_manual_check(sync_fixture):
    store, _, project, _, _, _ = sync_fixture
    calls = []
    source = SimpleNamespace(
        metadata=lambda old: calls.append(old) or payload(project.repository_url)
    )
    service = RepositorySyncService(store, lambda _: nullcontext(source))
    assert service.status(project).cache_status == "empty"
    job, _ = service.request(project)
    service.process_once(str(job["id"]))
    assert service.status(project).repository.commits[0].sha == "a" * 40
    for _ in range(5):
        assert service.overview(project.repository_url).default_branch == "main"
    repeated, created = service.request(project)
    assert not created and repeated["id"] == job["id"]
    assert len(calls) == 1


def test_concurrent_requests_and_workers_are_fenced(sync_fixture):
    store, _, project, _, _, owner = sync_fixture
    with ThreadPoolExecutor(max_workers=2) as pool:
        values = list(pool.map(lambda _: store.enqueue(project.repository_url), range(2)))
    assert len({r[0]["id"] for r in values}) == 1
    assert sum(r[1] for r in values) == 1
    first = store.claim(str(values[0][0]["id"]))
    assert store.claim(str(first["id"])) is None
    with owner.begin() as conn:
        conn.execute(
            text(
                "UPDATE smartregression.web_repository_sync_checks SET "
                "lease_until=now()-interval '1 second' WHERE id=:id"
            ),
            {"id": first["id"]},
        )
    # Expired lease cannot publish after a newer check succeeds.
    with owner.begin() as conn:
        conn.execute(
            text(
                "UPDATE smartregression.web_repository_sync_checks SET "
                "created_at=now()-interval '2 minutes' WHERE id=:id"
            ),
            {"id": first["id"]},
        )
    job, _ = store.enqueue(project.repository_url)
    current = store.claim(str(job["id"]))
    assert store.finish(current, payload(project.repository_url, "b" * 40))
    assert not store.finish(first, payload(project.repository_url))
    assert store.status(project.repository_url).repository.commits[0].sha == "b" * 40


def test_failures_preserve_good_payload_and_last_success(sync_fixture):
    store, _, project, _, _, owner = sync_fixture
    job, _ = store.enqueue(project.repository_url)
    store.finish(store.claim(str(job["id"])), payload(project.repository_url))
    before = store.status(project.repository_url)
    with owner.begin() as conn:
        conn.execute(
            text(
                "UPDATE smartregression.web_repository_sync_checks SET "
                "created_at=now()-interval '2 minutes' WHERE id=:id"
            ),
            {"id": job["id"]},
        )
    job, _ = store.enqueue(project.repository_url)
    store.finish(store.claim(str(job["id"])), error="github_timeout")
    after = store.status(project.repository_url)
    assert after.repository == before.repository and after.last_success_at == before.last_success_at
    assert after.error_code == "github_timeout"


def test_global_cooldown_survives_instances_and_late_headers(sync_fixture):
    store, *_ = sync_fixture
    token = "synthetic-" + uuid4().hex
    gate = PostgresGitHubGate(store.engine, token)
    gate.reserve()
    gate.observe(
        {
            "x-ratelimit-remaining": "0",
            "x-ratelimit-limit": "5000",
            "x-ratelimit-reset": "4102444800",
        },
        RepositoryRateLimit(180),
    )
    gate.observe({"x-ratelimit-remaining": "4000", "x-ratelimit-reset": "4102444800"})
    with pytest.raises(RepositoryRateLimit):
        PostgresGitHubGate(store.engine, token).reserve()
    assert gate.state()["remaining"] == 0
    assert token not in str(gate.state())


def test_archived_and_foreign_owners_cannot_request(sync_fixture):
    store, projects, project, user, stranger, _ = sync_fixture
    with pytest.raises(AuthFailure) as error:
        projects.get(stranger, str(project.id))
    assert error.value.status == 404
    archived = projects.archive(user, str(project.id), project.version, True)
    service = RepositorySyncService(store, lambda _: pytest.fail("No network"))
    with pytest.raises(AuthFailure, match="project_archived"):
        service.request(archived)


def test_scheduler_only_queues_metadata_and_requires_token(sync_fixture):
    store, _, project, *_ = sync_fixture
    service = RepositorySyncService(store, lambda _: pytest.fail("Scheduler must not fetch source"))
    service.schedule()
    assert store.status(project.repository_url).check is None
    service.automatic = True
    service.schedule()
    status = store.status(project.repository_url)
    assert status.check and status.check.status == "queued"


def test_archived_automatic_queue_does_not_hold_shared_slot(sync_fixture):
    store, projects, project, user, _, owner = sync_fixture
    first, _ = store.enqueue(project.repository_url, automatic=True)
    projects.archive(user, str(project.id), project.version, True)
    assert store.claim(str(first["id"])) is None
    assert store.status(project.repository_url).check.status == "failed"
    with owner.begin() as conn:
        conn.execute(
            text(
                "UPDATE smartregression.web_repository_sync_checks SET "
                "created_at=now()-interval '2 minutes' WHERE id=:id"
            ),
            {"id": first["id"]},
        )
    next_job, created = store.enqueue(project.repository_url)
    assert created
    claimed = store.claim(str(next_job["id"]))
    assert claimed
    store.finish(claimed, payload(project.repository_url))


def test_two_worker_slots_are_global_and_heartbeat_is_shared(sync_fixture):
    store, projects, project, user, *_ = sync_fixture
    jobs = [store.enqueue(project.repository_url)[0]]
    for _ in range(2):
        other = projects.create(
            user,
            ProjectCreate(
                title="Other", repository_url="https://github.com/sync-fixture/" + uuid4().hex
            ),
        )
        jobs.append(store.enqueue(other.repository_url)[0])
    claimed = [store.claim(str(job["id"])) for job in jobs]
    assert sum(job is not None for job in claimed) == 2
    for job in claimed:
        if job:
            store.finish(job, payload(job["repository_url"]))
    final = store.claim(str(jobs[2]["id"]))
    assert final
    store.finish(final, payload(final["repository_url"]))
    token = "synthetic-heartbeat-" + uuid4().hex
    gate = PostgresGitHubGate(store.engine, token)
    assert not gate.worker_alive()
    gate.heartbeat()
    assert PostgresGitHubGate(store.engine, token).worker_alive()


def test_scheduler_orders_oldest_due_and_ignores_active_checks(sync_fixture):
    store, projects, project, user, _, owner = sync_fixture
    other = projects.create(
        user,
        ProjectCreate(
            title="Other", repository_url="https://github.com/sync-fixture/" + uuid4().hex
        ),
    )
    for item in (project, other):
        job, _ = store.enqueue(item.repository_url)
        store.finish(store.claim(str(job["id"])), payload(item.repository_url))
    with owner.begin() as conn:
        for item, days in ((project, 2), (other, 1)):
            conn.execute(
                text(
                    "UPDATE smartregression.web_repository_metadata "
                    "SET next_check_at=now()-make_interval(days=>:days) WHERE repository_url=:url"
                ),
                {"days": days, "url": item.repository_url},
            )
    urls = store.due(limit=10000)
    assert urls.index(project.repository_url) < urls.index(other.repository_url)
    with owner.begin() as conn:
        conn.execute(
            text(
                "UPDATE smartregression.web_repository_sync_checks SET "
                "created_at=now()-interval '2 minutes' WHERE repository_url=:url"
            ),
            {"url": project.repository_url},
        )
    store.enqueue(project.repository_url)
    assert project.repository_url not in store.due(limit=10000)


def test_retention_prunes_unreferenced_metadata_but_preserves_active_cache(sync_fixture):
    from smartregression.adapters.storage.retention import prune_cache

    store, projects, project, user, _, owner = sync_fixture
    abandoned = "https://github.com/sync-fixture/" + uuid4().hex
    for url in (project.repository_url, abandoned):
        job, _ = store.enqueue(url)
        store.finish(store.claim(str(job["id"])), payload(url))
        with owner.begin() as conn:
            conn.execute(
                text(
                    "UPDATE smartregression.web_repository_metadata "
                    "SET last_checked_at=now()-interval '100 days' WHERE repository_url=:url"
                ),
                {"url": url},
            )
    prune_cache(owner, apply=False)
    assert store.payload(abandoned)
    prune_cache(owner, apply=True)
    assert store.payload(abandoned) is None
    assert store.payload(project.repository_url)
    assert projects.get(user, str(project.id)).id == project.id
