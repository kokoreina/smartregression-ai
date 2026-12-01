"""Real PostgreSQL admission, replay, lease/checkpoint and semantic owner isolation."""

from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest
from backend.tests.integration.storage.test_projects import projects  # noqa: F401

from smartregression.adapters.storage.repository_job_store import PostgresRepositoryJobStore
from smartregression.adapters.storage.web_run_store import PostgresWebRunStore
from smartregression.application.auth import AuthFailure
from smartregression.contracts.projects import ProjectCreate
from smartregression.contracts.repository_jobs import RepositoryJobInput
from smartregression.contracts.web_runs import RunCreate
from smartregression.core.explorer.architecture import artifact_for, preview_sources, static_meaning

SHA = "a" * 40
URL = "https://github.com/owner/repo"


@pytest.fixture
def repository_job_fixture(request):
    service, user, stranger, owner = request.getfixturevalue("projects")
    project = service.create(
        user, ProjectCreate(title="Repository job fixture", repository_url=URL)
    )
    try:
        yield (
            PostgresRepositoryJobStore(service.store.engine),
            user,
            stranger,
            str(project.id),
            owner,
        )
    finally:
        from sqlalchemy import text

        with owner.begin() as connection:
            connection.execute(
                text(
                    "UPDATE smartregression.web_repository_jobs SET status='interrupted"
                    "',lease=NULL,lease_until=NULL WHERE owner_id=:owner AND project_id"
                    "=:project AND status IN ('queued','reading','parsing','summarizing"
                    "')"
                ),
                {"owner": user, "project": str(project.id)},
            )


def test_replay_conflict_and_owner_before_cache(repository_job_fixture):
    store, user, stranger, project, _ = repository_job_fixture
    body = RepositoryJobInput(commit=SHA, idempotency_key="storage-replay")
    first, created = store.create(user, project, body, SHA, None, URL)
    second, created_again = store.create(user, project, body, SHA, None, URL)
    assert created and not created_again and first.id == second.id
    with pytest.raises(AuthFailure, match="idempotency_conflict"):
        store.create(user, project, body, "b" * 40, None, URL)
    with pytest.raises(AuthFailure) as error:
        store.get(stranger, project, str(first.id))
    assert error.value.status == 404
    with pytest.raises(AuthFailure):
        store.files(stranger, project, SHA)


def test_checkpoint_lease_resume_and_old_run_share_capacity(repository_job_fixture):
    store, user, _, project, _ = repository_job_fixture
    job, _ = store.create(
        user,
        project,
        RepositoryJobInput(commit=SHA, idempotency_key="storage-checkpoint"),
        SHA,
        None,
        URL,
    )
    lease = store.start(user, project, str(job.id))
    assert lease
    assert store.start(user, project, str(job.id)) is None
    store.recover()
    assert store.get(user, project, str(job.id)).status == "reading"
    with pytest.raises(AuthFailure, match="analysis_busy"):
        PostgresWebRunStore(store.engine).claim(
            user,
            project,
            RunCreate(base="b" * 40, target=SHA, idempotency_key="old-run-check"),
            "c" * 64,
        )
    store.save_files(
        user, project, SHA, [("a.py", "d" * 40, {"source": "x = 1", "facts": None, "reason": None})]
    )
    with pytest.raises(AuthFailure, match="snapshot_conflict"):
        store.save_files(
            user,
            project,
            SHA,
            [("a.py", "e" * 40, {"source": "x = 2", "facts": None, "reason": None})],
        )
    store.progress(user, project, str(job.id), lease, 1, 2, "Dừng thử nghiệm", "interrupted")
    restored = store.resume(user, project, str(job.id))
    assert restored.processed == 1 and restored.status == "queued"
    assert store.files(user, project, SHA)["a.py"]["source"] == "x = 1"
    with pytest.raises(AuthFailure, match="analysis_lease_lost"):
        store.progress(user, project, str(job.id), lease, 2, 2, "Không được ghi đè", "completed")


def test_expired_worker_lease_becomes_resumable_on_read(repository_job_fixture):
    from sqlalchemy import text

    store, user, _, project, owner = repository_job_fixture
    job, _ = store.create(
        user,
        project,
        RepositoryJobInput(
            commit=SHA,
            idempotency_key="expired-worker-test",
        ),
        SHA,
        None,
        URL,
    )
    store.start(user, project, str(job.id))
    with owner.begin() as connection:
        connection.execute(
            text(
                "UPDATE smartregression.web_repository_jobs SET "
                "lease_until=CURRENT_TIMESTAMP-interval '1 second' WHERE id=:id"
            ),
            {"id": str(job.id)},
        )
    assert store.get(user, project, str(job.id)).status == "interrupted"
    assert store.resume(user, project, str(job.id)).status == "queued"


def test_concurrent_first_requests_produce_one_job(repository_job_fixture):
    store, user, _, project, _ = repository_job_fixture

    def create(_):
        return store.create(
            user,
            project,
            RepositoryJobInput(commit=SHA, idempotency_key="race-request"),
            SHA,
            None,
            URL,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(create, range(2)))
    assert len({r[0].id for r in results}) == 1 and sum(r[1] for r in results) == 1


def test_architecture_is_versioned_immutable_and_owned(repository_job_fixture):
    store, user, stranger, project, _ = repository_job_fixture
    preview = preview_sources(SHA, {"README.md": {"source": "This is a library for examples."}})
    artifact = artifact_for(URL, preview, static_meaning(preview), lambda d, q: d)
    store.save_architecture(user, project, artifact)
    assert store.architecture(user, project) == artifact
    with pytest.raises(AuthFailure) as error:
        store.architecture(stranger, project)
    assert error.value.status == 404


def test_verified_blob_reuse_and_job_pagination_are_owned(repository_job_fixture):
    store, user, stranger, project, _ = repository_job_fixture
    value = {"source": "x=1", "facts": None, "reason": None}
    store.save_files(user, project, SHA, [("a.py", "d" * 40, value)])
    wanted = [SimpleNamespace(path="a.py", blob_id="d" * 40)]
    assert store.reusable_files(user, project, wanted) == [("a.py", "d" * 40, value)]
    assert not store.reusable_files(user, project, [SimpleNamespace(path="b.py", blob_id="d" * 40)])
    with pytest.raises(AuthFailure):
        store.reusable_files(stranger, project, wanted)
    ids = []
    for index in range(3):
        job, _ = store.create(
            user,
            project,
            RepositoryJobInput(
                commit=str(index) * 40,
                idempotency_key=f"page-{index}-request",
            ),
            str(index) * 40,
            None,
            URL,
        )
        lease = store.start(user, project, str(job.id))
        store.progress(user, project, str(job.id), lease, 0, 0, "Done", "completed")
        ids.append(job.id)
    first = store.listing(user, project, limit=2)
    last = store.listing(user, project, cursor=first.next_cursor, limit=2)
    assert len(first.items) == 2 and first.next_cursor
    assert len(last.items) == 1 and last.next_cursor is None
    assert {j.id for j in first.items + last.items} == set(ids)
    with pytest.raises(AuthFailure):
        store.listing(stranger, project)
