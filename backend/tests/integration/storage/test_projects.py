"""Real PostgreSQL project isolation, concurrency, and activity invariants."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import text

from smartregression.adapters.storage.project_store import PostgresProjectStore
from smartregression.application.auth import AuthFailure
from smartregression.application.projects import ProjectService
from smartregression.contracts.projects import ProjectCreate, ProjectUpdate


@pytest.fixture
def projects(migrated):
    owner, runtime, _ = migrated
    identities = [str(uuid4()), str(uuid4())]
    with owner.begin() as conn:
        for identity in identities:
            conn.execute(
                text(
                    "INSERT INTO smartregression.web_users "
                    "(id,email,display_name,password_hash,verified) "
                    "VALUES(:id,:email,'Test','unused',true)"
                ),
                dict(id=identity, email=identity + "@example.com"),
            )
    service = ProjectService(PostgresProjectStore(runtime), lambda url: None)
    return service, *identities, owner


def create(service, user, title="Example"):
    return service.create(user, ProjectCreate(title=title, repository_url="https://github.com/a/b"))


def test_project_owner_isolation_and_version_conflicts(projects):
    service, user, stranger, _ = projects
    project = create(service, user)
    assert service.list(stranger).items == []
    for action in (
        lambda: service.get(stranger, str(project.id)),
        lambda: service.update(stranger, str(project.id), ProjectUpdate(title="Other", version=1)),
        lambda: service.archive(stranger, str(project.id), 1, True),
        lambda: service.activity(stranger, str(project.id)),
    ):
        with pytest.raises(AuthFailure) as error:
            action()
        assert error.value.status == 404
    updated = service.update(user, str(project.id), ProjectUpdate(title="Changed", version=1))
    assert updated.version == 2 and updated.title == "Changed"
    with pytest.raises(AuthFailure, match="version_conflict"):
        service.update(user, str(project.id), ProjectUpdate(title="Overwrite", version=1))
    assert service.get(user, str(project.id)).title == "Changed"


def test_archive_restore_and_active_limit(projects):
    from smartregression.application.projects import MAX_ACTIVE_PROJECTS

    service, user, *_ = projects
    items = [create(service, user) for _ in range(MAX_ACTIVE_PROJECTS)]
    with pytest.raises(AuthFailure, match="active_project_limit"):
        create(service, user)
    archived = service.archive(user, str(items[0].id), 1, True)
    assert archived.archived and archived.version == 2
    create(service, user)
    with pytest.raises(AuthFailure, match="active_project_limit"):
        service.archive(user, str(archived.id), 2, False)
    assert len(service.list(user).items) == MAX_ACTIVE_PROJECTS
    assert len(service.list(user, archived=True).items) == 1


def test_concurrent_create_never_exceeds_three(projects):
    from smartregression.application.projects import MAX_ACTIVE_PROJECTS

    service, user, *_ = projects
    for _ in range(MAX_ACTIVE_PROJECTS - 3):
        create(service, user)
    barrier = Barrier(5)

    def attempt(_):
        barrier.wait(timeout=10)
        try:
            create(service, user)
            return "created"
        except AuthFailure as failure:
            return failure.code

    with ThreadPoolExecutor(max_workers=5) as executor:
        outcomes = list(executor.map(attempt, range(5)))
    assert outcomes.count("created") == 3
    assert outcomes.count("active_project_limit") == 2


def test_pagination_search_and_activity_are_stable(projects):
    service, user, *_ = projects
    first = create(service, user, "Payments")
    create(service, user, "Invoices")
    create(service, user, "Users")
    one = service.list(user, limit=1)
    two = service.list(user, limit=1, cursor=one.next_cursor)
    three = service.list(user, limit=1, cursor=two.next_cursor)
    assert len({one.items[0].id, two.items[0].id, three.items[0].id}) == 3
    assert three.next_cursor is None
    assert service.list(user, search="PAY").items[0].id == first.id
    with pytest.raises(AuthFailure, match="invalid_cursor"):
        service.list(user, cursor="not-a-cursor")
    assert service.activity(user, str(first.id)).items[0].action == "project_created"


def test_transaction_rollback_leaves_no_project_or_activity(projects):
    service, user, _, owner = projects
    identity = str(uuid4())
    with pytest.raises(RuntimeError):
        with service.store.transaction() as tx:
            tx.create(
                user,
                identity,
                ProjectCreate(title="Rollback", repository_url="https://github.com/a/b"),
            )
            tx.activity(user, identity, "project_created", identity)
            raise RuntimeError("rollback")
    with owner.connect() as conn:
        assert (
            conn.scalar(
                text("SELECT count(*) FROM smartregression.web_activity WHERE project_id=:id"),
                dict(id=identity),
            )
            == 0
        )
    with pytest.raises(AuthFailure) as error:
        service.get(user, identity)
    assert error.value.status == 404


def test_project_trash_is_owner_scoped_reversible_and_releases_active_slot(projects):
    service, user, stranger, _ = projects
    item = create(service, user)
    with pytest.raises(AuthFailure) as error:
        service.delete(stranger, str(item.id), item.version)
    assert error.value.status == 404
    with pytest.raises(AuthFailure, match="version_conflict"):
        service.delete(user, str(item.id), 99)
    service.delete(user, str(item.id), item.version)
    assert service.list(user).items == []
    assert service.list(user, archived=True).items == []
    trashed = service.list(user, deleted=True).items[0]
    assert trashed.deleted and trashed.version == 2
    with pytest.raises(AuthFailure) as error:
        service.get(user, str(item.id))
    assert error.value.status == 404
    with pytest.raises(AuthFailure):
        service.activity(user, str(item.id))
    restored = service.recover(user, str(item.id), trashed.version)
    assert not restored.deleted and restored.version == 3
    assert service.activity(user, str(item.id)).items[0].action == "project_recovered"


def test_recover_respects_active_limit_and_archived_state(projects):
    from smartregression.application.projects import MAX_ACTIVE_PROJECTS

    service, user, *_ = projects
    item = create(service, user)
    service.delete(user, str(item.id), 1)
    for _ in range(MAX_ACTIVE_PROJECTS):
        create(service, user)
    with pytest.raises(AuthFailure, match="active_project_limit"):
        service.recover(user, str(item.id), 2)
    assert len(service.list(user, deleted=True).items) == 1


def test_change_repository_before_history_registers_identity_and_preserves_old_on_failure(projects):
    service, user, stranger, owner = projects
    item = create(service, user)
    changed = service.update(
        user,
        str(item.id),
        ProjectUpdate(title="New repo", version=1, repository_url="https://github.com/c/d.git"),
    )
    assert changed.repository_url == "https://github.com/c/d" and changed.version == 2
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO smartregression.web_notes"
                "(id,owner_id,project_id,kind,commit,path,title,body) "
                "VALUES(:id,:owner,:project,'note',:commit,'main.py','Note','Saved')"
            ),
            dict(id=str(uuid4()), owner=user, project=str(item.id), commit="a" * 40),
        )
    assert service.get(user, str(item.id)).repository_locked
    with pytest.raises(AuthFailure, match="repository_locked"):
        service.update(
            user,
            str(item.id),
            ProjectUpdate(title="Other", version=2, repository_url="https://github.com/e/f"),
        )
    assert service.get(user, str(item.id)).repository_url == changed.repository_url
    with pytest.raises(AuthFailure) as error:
        service.update(
            stranger,
            str(item.id),
            ProjectUpdate(title="Other", version=2, repository_url="https://github.com/e/f"),
        )
    assert error.value.status == 404


def test_deleted_history_is_preserved_but_unreadable_until_recovery(projects):
    service, user, _, owner = projects
    project = create(service, user)
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO smartregression.web_notes"
                "(id,owner_id,project_id,kind,commit,path,title,body) "
                "VALUES(:id,:owner,:project,'note',:commit,'main.py','Keep','Evidence')"
            ),
            dict(id=str(uuid4()), owner=user, project=str(project.id), commit="a" * 40),
        )
    archived = service.archive(user, str(project.id), 1, True)
    service.delete(user, str(project.id), archived.version)
    restored = service.recover(user, str(project.id), 3)
    assert restored.archived and restored.repository_locked
    assert len(service.list(user, archived=True).items) == 1
    with owner.connect() as conn:
        assert (
            conn.scalar(
                text("SELECT count(*) FROM smartregression.web_notes WHERE project_id=:id"),
                dict(id=str(project.id)),
            )
            == 1
        )


def test_project_delete_refuses_queued_run_and_keeps_project_visible(projects):
    service, user, _, owner = projects
    item = create(service, user)
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO smartregression.web_runs(id,owner_id,project_id,repository_url,"
                "base,target,config_digest,idempotency_key,request_digest,status) "
                "VALUES(:id,:owner,:project,:url,:sha,:sha,:digest,'delete-busy',:digest,'queued')"
            ),
            dict(
                id=str(uuid4()),
                owner=user,
                project=str(item.id),
                url=item.repository_url,
                sha="a" * 40,
                digest="b" * 64,
            ),
        )
    with pytest.raises(AuthFailure, match="project_busy"):
        service.delete(user, str(item.id), 1)
    assert service.get(user, str(item.id)).version == 1
    assert service.list(user, deleted=True).items == []


def test_invalid_new_repo_preserves_title_url_and_version(projects):
    service, user, *_ = projects
    item = create(service, user)

    def unavailable(url):
        raise ValueError("github_repository_or_commit_not_found")

    service.inspect = unavailable
    with pytest.raises(AuthFailure, match="github_repository_or_commit_not_found"):
        service.update(
            user,
            str(item.id),
            ProjectUpdate(
                title="Must not save", version=1, repository_url="https://github.com/missing/repo"
            ),
        )
    saved = service.get(user, str(item.id))
    assert (
        saved.title == item.title
        and saved.repository_url == item.repository_url
        and saved.version == 1
    )
