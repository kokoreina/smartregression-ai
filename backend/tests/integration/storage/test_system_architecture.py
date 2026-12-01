"""Actual PostgreSQL architecture isolation, leases, immutable artifacts and budgets."""

from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest
from backend.tests.integration.storage.test_projects import projects as projects
from sqlalchemy import text

from smartregression.adapters.storage.architecture_store import PostgresArchitectureStore
from smartregression.adapters.storage.explorer_store import PostgresExplorerStore
from smartregression.adapters.storage.web_ai_store import PostgresAiStore
from smartregression.application.architecture_system import SystemArchitectureService
from smartregression.application.auth import AuthFailure
from smartregression.contracts.architecture_system import (
    SystemGenerate,
    SystemJobInput,
    SystemProposal,
)
from smartregression.contracts.projects import ProjectCreate
from smartregression.contracts.repository import NarrativeResult, RepositoryExplanation


@pytest.fixture
def system_fixture(projects, monkeypatch, tmp_path):
    from backend.tests.unit import test_repository_web as fixture

    service, user, stranger, operator = projects
    project = service.create(
        user, ProjectCreate(title="System fixture", repository_url="https://github.com/owner/repo")
    )
    monkeypatch.setattr(
        fixture,
        "FILES",
        {
            **fixture.FILES,
            "package.json": b'{"dependencies":{"react":"1"}}',
            "main.jsx": b"createRoot(document.body).render(<App/>);",
            "README.md": b"# Synthetic full-stack fixture\n",
        },
    )

    @contextmanager
    def factory(url):
        assert url == project.repository_url

        def directories(tree):
            tree["tree"].append(dict(path="src", type="tree", mode="040000", sha="c" * 40))

        yield fixture.remote(tmp_path, tree_mutation=directories)

    store = PostgresArchitectureStore(service.store.engine)
    calls = []

    def generator(*_):
        calls.append("generation")
        return SystemProposal(
            introduction="Kiến trúc fixture được tổng hợp; không gọi AI thật."
        ), NarrativeResult(
            status="completed",
            model="synthetic-system-fixture",
            data=RepositoryExplanation(summary="Fixture", findings=[], limitations=[]),
        )

    system = SystemArchitectureService(
        store,
        service,
        factory,
        lambda _: {},
        lambda *_: {},
        SimpleNamespace(store=PostgresAiStore(service.store.engine)),
        generator,
        PostgresExplorerStore(service.store.engine),
    )
    return system, service, project, user, stranger, operator, calls


def test_static_read_is_checkpointed_and_foreign_owner_is_rejected(system_fixture):
    system, _, project, user, stranger, operator, calls = system_fixture
    body = SystemJobInput(commit="b" * 40, idempotency_key="system-first-static")
    job, created = system.prepare(user, str(project.id), body)
    assert created
    system.execute(user, str(project.id), str(job.id))
    result = system.store.get(user, str(project.id), str(job.id))
    assert result.status in {"completed", "partial"}, result.error_code
    assert system.store.document(user, str(project.id), "b" * 40).components
    assert "main.jsx" in system.store.sources(user, str(project.id), "b" * 40)
    same, created = system.prepare(user, str(project.id), body)
    assert not created and same.id == job.id
    facts = system.store.records(user, str(project.id), "b" * 40, "web_architecture_documents")
    assert any(
        v.get("artifact_kind") == "system_parser_facts" and v["path"] == "main.jsx"
        for v in facts.values()
    )
    with operator.begin() as conn:
        conn.execute(
            text(
                "UPDATE smartregression.web_architecture_jobs SET status='interrupted' WHERE id=:id"
            ),
            {"id": job.id},
        )

    def no_reparse(_):
        raise AssertionError("A verified parser checkpoint must be reused")

    def no_remote(_):
        raise AssertionError("Completed source checkpoints must resume offline")

    system.syntax = no_reparse
    system.source_factory = no_remote
    system.execute(user, str(project.id), str(job.id), resume=True)
    assert system.store.get(user, str(project.id), str(job.id)).status in {"completed", "partial"}
    with pytest.raises(AuthFailure) as error:
        system.store.get(stranger, str(project.id), str(job.id))
    assert error.value.status == 404 and calls == []


def test_architecture_lease_recovery_rejects_stale_publisher(system_fixture):
    system, _, project, user, _, operator, _ = system_fixture
    job, _ = system.prepare(
        user, str(project.id), SystemJobInput(commit="b" * 40, idempotency_key="lease-test-first")
    )
    _, _, lease = system.store.claim(user, str(project.id), str(job.id))
    with operator.begin() as conn:
        conn.execute(
            text(
                "UPDATE smartregression.web_architecture_jobs SET"
                " lease_until=now()-interval '1 second' WHERE id="
                ":id"
            ),
            {"id": job.id},
        )
    assert system.store.get(user, str(project.id), str(job.id)).status == "interrupted"
    with operator.connect() as conn:
        assert (
            conn.execute(
                text("SELECT status FROM smartregression.web_architecture_jobs WHERE id=:id"),
                {"id": job.id},
            ).scalar_one()
            == "running"
        )
    with pytest.raises(AuthFailure, match="architecture_lease_lost"):
        system.store.save(
            user,
            str(project.id),
            str(job.id),
            lease,
            "b" * 40,
            "web_architecture_sources",
            {"wrong.js": {"source": "bad"}},
        )
    with pytest.raises(AuthFailure, match="architecture_lease_lost"):
        system.store.step(
            user, str(project.id), str(job.id), 0, lease=lease, payload={"stale": "not published"}
        )
    system.execute(user, str(project.id), str(job.id), resume=True)
    assert system.store.get(user, str(project.id), str(job.id)).status in {"completed", "partial"}


def test_multi_packet_ai_requires_consent_and_replay_never_generates_again(system_fixture):
    system, _, project, user, _, operator, calls = system_fixture
    project_id = str(project.id)
    job, _ = system.prepare(
        user, project_id, SystemJobInput(commit="b" * 40, idempotency_key="ai-static-first")
    )
    system.execute(user, project_id, str(job.id))
    preview = system.context(user, project_id, "b" * 40)
    body = SystemGenerate(
        commit="b" * 40,
        context_hash=preview.context_hash,
        preview_id=preview.preview_id,
        idempotency_key="system-generation-first",
    )
    with pytest.raises(AuthFailure, match="metadata_egress_consent_required"):
        system.generate(user, project_id, body)
    campaign = "synthetic-system-" + uuid4().hex
    with operator.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO smartregression.web_ai_campaigns(id,"
                "max_calls,cap_micro_usd) VALUES(:id,10,200000)"
            ),
            {"id": campaign},
        )
        conn.execute(
            text(
                "INSERT INTO smartregression.web_ai_grants(campai"
                "gn_id,owner_id,max_calls,cap_micro_usd) VALUES(:"
                "id,:owner,10,200000)"
            ),
            {"id": campaign, "owner": user},
        )
    body.allow_metadata_egress = body.allow_excerpt_egress = True
    generated, created = system.generate(user, project_id, body)
    assert created
    system.execute(user, project_id, str(generated.id))
    final = system.store.get(user, project_id, str(generated.id))
    assert final.status == "completed", final.error_code
    assert system.store.document(user, project_id, "b" * 40).origin == "gemini"
    assert len(calls) == len(preview.packets) + 1
    same, created = system.generate(user, project_id, body)
    assert not created and same.id == generated.id
    system.execute(user, project_id, str(same.id))
    assert len(calls) == len(preview.packets) + 1
    assert system.ai.store.quota(user).used_calls == len(calls)
    # A crash after dispatch may lose the response payload. Even a requested
    # resume cannot turn an ambiguous step into a second provider generation.
    with operator.begin() as conn:
        conn.execute(
            text(
                "UPDATE smartregression.web_architecture_job_steps SET payload=NULL,"
                "payload_digest=NULL WHERE job_id=:id AND ordinal=0"
            ),
            {"id": generated.id},
        )
        conn.execute(
            text(
                "UPDATE smartregression.web_architecture_jobs SET status='interrupted' WHERE id=:id"
            ),
            {"id": generated.id},
        )
    system.execute(user, project_id, str(generated.id), resume=True)
    assert (
        system.store.get(user, project_id, str(generated.id)).error_code
        == "architecture_step_unknown"
    )
    assert len(calls) == len(preview.packets) + 1


def test_architecture_blocks_other_heavy_work_and_archive(system_fixture):
    system, projects, project, user, _, _, _ = system_fixture
    job, _ = system.prepare(
        user, str(project.id), SystemJobInput(commit="b" * 40, idempotency_key="admission-first")
    )
    with pytest.raises(AuthFailure, match="analysis_busy"):
        system.prepare(
            user,
            str(project.id),
            SystemJobInput(commit="a" * 40, idempotency_key="admission-second"),
        )

    archived = projects.archive(user, str(project.id), project.version, True)
    assert archived.archived
    with pytest.raises(AuthFailure, match="project_archived"):
        system.execute(user, str(project.id), str(job.id))
    assert not system.store.sources(user, str(project.id), "b" * 40)
    with pytest.raises(AuthFailure, match="project_archived"):
        system.prepare(
            user, str(project.id), SystemJobInput(commit="a" * 40, idempotency_key="archived-third")
        )


def test_startup_interrupts_jobs_and_disabled_accounts_lose_their_lease(system_fixture):
    system, _, project, user, _, operator, _ = system_fixture
    project_id = str(project.id)
    job, _ = system.prepare(
        user, project_id, SystemJobInput(commit="b" * 40, idempotency_key="startup-test-job")
    )
    _, _, lease = system.store.claim(user, project_id, str(job.id))
    system.store.interrupt_abandoned()
    assert system.store.get(user, project_id, str(job.id)).status == "interrupted"
    with pytest.raises(AuthFailure, match="architecture_lease_lost"):
        system.store.heartbeat(user, project_id, str(job.id), lease)
    _, _, lease = system.store.claim(user, project_id, str(job.id), resume=True)
    with operator.begin() as conn:
        conn.execute(
            text("UPDATE smartregression.web_users SET enabled=FALSE WHERE id=:owner"),
            {"owner": user},
        )
    with pytest.raises(AuthFailure, match="invalid_session"):
        system.store.heartbeat(user, project_id, str(job.id), lease)


def test_nul_literal_round_trips_through_actual_jsonb(system_fixture):
    from smartregression.adapters.architecture_syntax import capture_syntax
    from smartregression.core.architecture_literals import restore_literals

    system, _, project, user, _, _, _ = system_fixture
    project_id = str(project.id)
    job, _ = system.prepare(
        user, project_id, SystemJobInput(commit="b" * 40, idempotency_key="nul-regression-jsonb")
    )
    _, _, lease = system.store.claim(user, project_id, str(job.id))
    facts = capture_syntax({"governance.mjs": "const paths=output.split('\\0');"})
    system.store.save(
        user,
        project_id,
        str(job.id),
        lease,
        "b" * 40,
        "web_architecture_documents",
        {"nul-facts": facts},
    )
    system.store.progress(user, project_id, str(job.id), lease, "Done", status="completed")
    saved = system.store.records(user, project_id, "b" * 40, "web_architecture_documents")
    assert restore_literals(saved["nul-facts"])["governance.mjs"]["calls"][0]["args"] == ["\0"]


def test_preview_is_owned_snapshot_bound_and_expires(system_fixture):
    system, _, project, user, stranger, operator, _ = system_fixture
    project_id = str(project.id)
    job, _ = system.prepare(
        user, project_id, SystemJobInput(commit="b" * 40, idempotency_key="consent-static-read")
    )
    system.execute(user, project_id, str(job.id))
    preview = system.context(user, project_id, "b" * 40)
    assert preview.files and preview.preview_id and preview.expires_at
    with pytest.raises(AuthFailure) as error:
        system.store.consent(
            stranger, project_id, preview.preview_id, preview.commit, preview.context_hash
        )
    assert error.value.status == 404
    with pytest.raises(AuthFailure, match="architecture_consent_expired"):
        system.store.consent(user, project_id, preview.preview_id, "a" * 40, preview.context_hash)
    with operator.begin() as conn:
        conn.execute(
            text(
                "UPDATE smartregression.web_architecture_consents SET "
                "expires_at=now()-interval '1 second' WHERE id=:id"
            ),
            {"id": preview.preview_id},
        )
    with pytest.raises(AuthFailure, match="architecture_consent_expired"):
        system.store.consent(
            user, project_id, preview.preview_id, preview.commit, preview.context_hash
        )


def test_new_commit_reuses_unchanged_blobs_and_parser_facts(system_fixture):
    from backend.tests.unit.test_repository_web import blob

    from smartregression.adapters.architecture_syntax import capture_syntax

    system, _, project, user, _, _, _ = system_fixture
    identity = str(project.id)
    system.syntax = capture_syntax
    first, _ = system.prepare(
        user, identity, SystemJobInput(commit="a" * 40, idempotency_key="cache-base-commit")
    )
    system.execute(user, identity, str(first.id))
    assert system.store.get(user, identity, str(first.id)).status in {"completed", "partial"}
    old_factory = system.source_factory
    reads, parses = [], []

    @contextmanager
    def factory(url):
        with old_factory(url) as source:

            def read(sha, entry):
                reads.append(entry.path)
                assert entry.path == "src/math.py"
                raw = b"def add(a, b):\n    return max(0, a + b)\n"
                assert blob(raw) == entry.blob_id
                return raw

            source.web_blob = read

            def no_archive(*_):
                raise AssertionError("Incremental reads must not download the complete archive")

            source.prepare_web_batch = no_archive
            yield source

    system.source_factory = factory

    def syntax(sources):
        parses.extend(sources)
        return capture_syntax(sources)

    system.syntax = syntax
    second, _ = system.prepare(
        user, identity, SystemJobInput(commit="b" * 40, idempotency_key="cache-target-commit")
    )
    system.execute(user, identity, str(second.id))
    assert system.store.get(user, identity, str(second.id)).status in {"completed", "partial"}
    assert reads == parses == ["src/math.py"]
    document = system.store.document(user, identity, "b" * 40)
    assert all(e.commit == "b" * 40 for e in document.evidence)


def test_adaptive_request_for_oversized_line_does_not_break_generation(system_fixture, monkeypatch):
    from backend.tests.unit import test_repository_web as fixture

    from smartregression.contracts.architecture_system import SystemEvidenceRequest

    system, _, project, user, _, operator, calls = system_fixture
    monkeypatch.setitem(fixture.FILES, "large.json", b'{"value":"' + b"x" * 8000 + b'"}')
    identity = str(project.id)
    first, _ = system.prepare(
        user, identity, SystemJobInput(commit="b" * 40, idempotency_key="long-line-static")
    )
    system.execute(user, identity, str(first.id))
    preview = system.context(user, identity, "b" * 40)
    campaign = "long-line-" + uuid4().hex
    with operator.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO smartregression.web_ai_campaigns(id,max_calls,cap_micro_usd) "
                "VALUES(:id,5,100000)"
            ),
            {"id": campaign},
        )
        conn.execute(
            text(
                "INSERT INTO smartregression.web_ai_grants"
                "(campaign_id,owner_id,max_calls,cap_micro_usd) VALUES(:id,:owner,5,100000)"
            ),
            {"id": campaign, "owner": user},
        )
    original = system.generator

    def generate(packet, *args):
        proposal, receipt = original(packet, *args)
        if len(calls) == 1:
            file = next(f for f in preview.files if f["path"] == "large.json")
            proposal.evidence_requests = [SystemEvidenceRequest(file_id=file["id"], line_start=1)]
        return proposal, receipt

    system.generator = generate
    job, _ = system.generate(
        user,
        identity,
        SystemGenerate(
            commit="b" * 40,
            context_hash=preview.context_hash,
            preview_id=preview.preview_id,
            allow_metadata_egress=True,
            allow_excerpt_egress=True,
            idempotency_key="long-line-generation",
        ),
    )
    system.execute(user, identity, str(job.id))
    state = system.store.get(user, identity, str(job.id))
    assert state.status == "completed", state.error_code
    assert any(
        "khoảng dòng" in line
        for line in system.store.document(user, identity, "b" * 40).limitations
    )


def test_analyzer_upgrade_retains_owned_historical_diagram(system_fixture, monkeypatch):
    from smartregression.adapters.storage import architecture_store
    from smartregression.application import architecture_system

    system, _, project, user, stranger, _, _ = system_fixture
    identity = str(project.id)
    job, _ = system.prepare(
        user, identity, SystemJobInput(commit="b" * 40, idempotency_key="historical-static")
    )
    system.execute(user, identity, str(job.id))
    saved = system.store.document(user, identity, "b" * 40)
    assert saved is not None
    monkeypatch.setattr(architecture_store, "ANALYZER_VERSION", "next-fixture-analyzer")
    monkeypatch.setattr(architecture_system, "ANALYZER_VERSION", "next-fixture-analyzer")
    assert system.store.document(user, identity, "b" * 40) is None
    assert system.store.document(user, identity, "b" * 40, historical=True) == saved
    viewed = system.view(user, identity, "b" * 40)
    assert viewed.document == saved and viewed.update_available
    assert system.render(user, identity, "b" * 40, saved.views[0].id, None) == {}
    assert system.store.document(user, identity, "b" * 40, revision=saved.revision) == saved
    with pytest.raises(AuthFailure) as denied:
        system.view(stranger, identity, "b" * 40)
    assert denied.value.status == 404
