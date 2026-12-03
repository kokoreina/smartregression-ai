"""Owned chat records and revocable consent; all SQL values bound."""

import json
import logging
from uuid import uuid4

from sqlalchemy.exc import SQLAlchemyError

from smartregression.adapters.storage.connection import database_transaction
from smartregression.adapters.storage.project_store import BoundProjectStore
from smartregression.application.auth import AuthFailure
from smartregression.contracts.project_chat import ChatMessage, ChatThread


class ProjectChatStore:
    def __init__(self, engine, ai):
        self.engine, self.ai = engine, ai

    def check_actor(self, owner, project):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.lock_owner(owner)
            tx.get(owner, project)

    def admit_question(self, owner, project):
        from smartregression.adapters.storage.assistant_store import PostgresAssistantStore

        PostgresAssistantStore(self.engine).admit_question(owner, project)

    def rows(self, owner, project, sql, **params):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            try:
                return list(tx.execute(sql, owner=owner, project=project, **params).mappings())
            except SQLAlchemyError as error:
                logging.getLogger(__name__).warning(
                    "Chat storage rejected operation=%s sqlstate=%s",
                    sql.split()[0],
                    getattr(error.orig, "sqlstate", None),
                )
                raise

    def context(self, owner, project, commit, signature, manifest):
        self.rows(
            owner,
            project,
            (
                "INSERT INTO smartregression.web_chat_contexts(id,owner_"
                "id,project_id,commit,context_hash,manifest) VALUES(:id,"
                ":owner,:project,:sha,:hash,CAST(:manifest AS jsonb)) ON"
                " CONFLICT DO NOTHING RETURNING id"
            ),
            id=str(uuid4()),
            sha=commit,
            hash=signature,
            manifest=json.dumps(manifest),
        )
        return str(
            self.rows(
                owner,
                project,
                "SELECT id FROM smartregression.web_chat_contexts WHERE owner_id=:owner "
                "AND project_id=:project AND commit=:sha AND context_hash=:hash",
                sha=commit,
                hash=signature,
            )[0]["id"]
        )

    def consent(self, owner, project, commit, signature, identity=None):
        rows = self.rows(
            owner,
            project,
            (
                "SELECT * FROM smartregression.web_chat_consents WHERE o"
                "wner_id=:owner AND project_id=:project AND commit=:sha "
                "AND context_hash=:hash AND revoked_at IS NULL "
            )
            + ("AND id=:id " if identity else "")
            + "ORDER BY created_at DESC LIMIT 1",
            sha=commit,
            hash=signature,
            **({"id": identity} if identity else {}),
        )
        return rows[0] if rows else None

    def grant(self, owner, project, body):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.lock_owner(owner)
            current = tx.get(owner, project, lock=True)
            if current.archived:
                raise AuthFailure("project_archived", 409)
            tx.execute(
                "UPDATE smartregression.web_chat_consents SET revoked_at=now() "
                "WHERE owner_id=:owner AND project_id=:project AND context_hash=:hash "
                "AND revoked_at IS NULL",
                owner=owner,
                project=project,
                hash=body.context_hash,
            )
            identity = str(uuid4())
            tx.execute(
                "INSERT INTO smartregression.web_chat_consents "
                "(id,owner_id,project_id,commit,context_hash,allow_source) "
                "VALUES(:id,:owner,:project,:sha,:hash,:source)",
                id=identity,
                owner=owner,
                project=project,
                sha=body.commit,
                hash=body.context_hash,
                source=body.allow_source,
            )
            return identity

    def revoke(self, owner, project, identity):
        self.rows(
            owner,
            project,
            "UPDATE smartregression.web_chat_consents SET revoked_at=now() WHERE owner_id=:owner "
            "AND project_id=:project AND context_hash=(SELECT context_hash FROM "
            "smartregression.web_chat_consents WHERE owner_id=:owner "
            "AND project_id=:project AND id=:id) RETURNING id",
            id=identity,
        )

    def thread(self, owner, project, identity):
        rows = self.rows(
            owner,
            project,
            (
                "SELECT * FROM smartregression.web_chat_threads WHERE ow"
                "ner_id=:owner AND project_id=:project AND id=:id"
            ),
            id=identity,
        )
        if not rows:
            raise AuthFailure("thread_not_found", 404)
        return rows[0]

    @staticmethod
    def thread_view(row):
        return ChatThread(
            id=row["id"],
            commit=row["commit"],
            title=row["title"],
            created_at=row["created_at"].isoformat(),
        )

    def threads(self, owner, project):
        return [
            self.thread_view(r)
            for r in self.rows(
                owner,
                project,
                (
                    "SELECT * FROM smartregression.web_chat_threads WHERE ow"
                    "ner_id=:owner AND project_id=:project ORDER BY created_"
                    "at DESC,id DESC LIMIT 100"
                ),
            )
        ]

    def create_thread(self, owner, project, body, signature):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            current = tx.get(owner, project, lock=True)
            if current.archived:
                raise AuthFailure("project_archived", 409)
            existing = tx.execute(
                "SELECT id FROM smartregression.web_chat_threads WHERE owner_id=:owner "
                "AND project_id=:project AND idempotency_key=:key",
                owner=owner,
                project=project,
                key=body.idempotency_key,
            ).first()
            if (
                not existing
                and tx.execute(
                    "SELECT count(*) FROM smartregression.web_chat_threads "
                    "WHERE owner_id=:owner AND project_id=:project",
                    owner=owner,
                    project=project,
                ).scalar_one()
                >= 100
            ):
                raise AuthFailure("thread_limit", 409)
            rows = list(
                tx.execute(
                    (
                        "INSERT INTO smartregression.web_chat_threads(id,owner_i"
                        "d,project_id,commit,context_hash,title,idempotency_key)"
                        " VALUES(:id,:owner,:project,:sha,:hash,'Cuộc trò chuyện"
                        " mới',:key) ON CONFLICT(owner_id,project_id,idempotency"
                        "_key) DO UPDATE SET idempotency_key=EXCLUDED.idempotenc"
                        "y_key RETURNING *"
                    ),
                    owner=owner,
                    project=project,
                    sha=body.commit,
                    hash=signature,
                    key=body.idempotency_key,
                    id=str(uuid4()),
                ).mappings()
            )
            if rows[0]["commit"] != body.commit or rows[0]["context_hash"] != signature:
                raise AuthFailure("idempotency_conflict", 409)
            return self.thread_view(rows[0])

    def raw_messages(self, owner, project, thread):
        self.thread(owner, project, thread)
        return self.rows(
            owner,
            project,
            (
                "SELECT * FROM smartregression.web_chat_messages WHERE o"
                "wner_id=:owner AND project_id=:project AND thread_id=:t"
                "hread ORDER BY created_at,id LIMIT 100"
            ),
            thread=thread,
        )

    def messages(self, owner, project, thread):
        result = []
        for row in self.raw_messages(owner, project, thread):
            job = self.ai.scoped_get(owner, project, str(row["ai_id"]))
            result.append(
                ChatMessage(
                    id=row["id"],
                    question=row["question"],
                    status=job.status,
                    answer=row["answer"] if job.status == "completed" else None,
                    evidence=row["evidence"],
                    error_code=row["error_code"] or (job.result.error_code if job.result else None),
                    created_at=row["created_at"].isoformat(),
                    technical={
                        "request_id": str(job.id),
                        "model": job.result.model if job.result else None,
                    },
                )
            )
        return result

    def save_message(self, owner, project, thread, body, signature, ai_id, proofs):
        rows = self.rows(
            owner,
            project,
            (
                "INSERT INTO smartregression.web_chat_messages (id,owner"
                "_id,project_id,thread_id,question,input_digest,idempote"
                "ncy_key,ai_id,evidence,consent_id) VALUES(:id,:owner,:p"
                "roject,:thread,:question,:hash,:key,:ai,CAST(:proofs AS"
                " jsonb),:consent) ON CONFLICT(owner_id,project_id,threa"
                "d_id,idempotency_key) DO UPDATE SET idempotency_key=EXC"
                "LUDED.idempotency_key RETURNING *"
            ),
            id=str(uuid4()),
            thread=thread,
            question=body.question,
            hash=signature,
            key=body.idempotency_key,
            ai=ai_id,
            proofs=json.dumps(proofs),
            consent=str(body.consent_id),
        )
        if rows[0]["input_digest"] != signature:
            raise AuthFailure("idempotency_conflict", 409)
        self.rows(
            owner,
            project,
            "UPDATE smartregression.web_chat_threads SET title=:title WHERE owner_id=:owner "
            "AND project_id=:project AND id=:thread AND title='Cuộc trò chuyện mới' RETURNING id",
            thread=thread,
            title=body.question[:100],
        )
        return str(rows[0]["id"])

    def answer(self, owner, project, identity, answer):
        self.rows(
            owner,
            project,
            (
                "UPDATE smartregression.web_chat_messages SET answer=CAS"
                "T(:answer AS jsonb) WHERE owner_id=:owner AND project_i"
                "d=:project AND id=:id AND answer IS NULL RETURNING id"
            ),
            id=identity,
            answer=answer.model_dump_json(),
        )

    def fail(self, owner, project, identity, code):
        self.rows(
            owner,
            project,
            "UPDATE smartregression.web_chat_messages SET error_code=:code WHERE owner_id=:owner "
            "AND project_id=:project AND id=:id AND answer IS NULL RETURNING id",
            id=identity,
            code=code,
        )
