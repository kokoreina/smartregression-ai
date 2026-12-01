"""Immutable diagram cache and independently versioned per-snapshot/per-mode UI state."""

import hashlib
import json

from smartregression.adapters.storage.connection import database_transaction
from smartregression.adapters.storage.project_store import BoundProjectStore
from smartregression.application.auth import AuthFailure
from smartregression.contracts.diagrams import DiagramDocument, DiagramState
from smartregression.contracts.repository import RepositoryTree


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class PostgresDiagramStore:
    def __init__(self, engine):
        self.engine = engine

    def load(self, owner, project, key):
        value = self._load(owner, project, key)
        return DiagramDocument.model_validate(value) if value is not None else None

    def save(self, owner, project, key, document):
        self._save(owner, project, key, document.model_dump(mode="json"))

    def load_tree(self, owner, project, key):
        value = self._load(owner, project, key)
        return (
            RepositoryTree.model_validate(value["repository_tree"]) if value is not None else None
        )

    def save_tree(self, owner, project, key, tree):
        self._save(owner, project, key, {"repository_tree": tree.model_dump(mode="json")})

    def _load(self, owner, project, key):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            row = (
                tx.execute(
                    "SELECT payload,payload_digest FROM smartregression.web_diagrams WHERE "
                    "owner_id=:owner AND project_id=:project AND cache_key=:key",
                    owner=owner,
                    project=project,
                    key=key,
                )
                .mappings()
                .first()
            )
            if row is None:
                return None
            if (
                hashlib.sha256(encoded(row["payload"]).encode()).hexdigest()
                != row["payload_digest"]
            ):
                raise AuthFailure("diagram_integrity_failed", 503)
            return row["payload"]

    def _save(self, owner, project, key, value):
        payload = encoded(value)
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            inserted = tx.execute(
                "INSERT INTO smartregression.web_diagrams"
                "(owner_id,project_id,cache_key,payload,payload_digest) "
                "VALUES(:owner,:project,:key,CAST(:payload AS jsonb),:digest) "
                "ON CONFLICT DO NOTHING RETURNING cache_key",
                owner=owner,
                project=project,
                key=key,
                payload=payload,
                digest=hashlib.sha256(payload.encode()).hexdigest(),
            ).first()
            if inserted is None:
                previous = tx.execute(
                    "SELECT payload_digest FROM smartregression.web_diagrams "
                    "WHERE owner_id=:owner AND project_id=:project AND cache_key=:key",
                    owner=owner,
                    project=project,
                    key=key,
                ).scalar_one()
                if previous != hashlib.sha256(payload.encode()).hexdigest():
                    raise AuthFailure("diagram_cache_conflict", 409)

    def state(self, owner, project, commit, mode):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            row = (
                tx.execute(
                    "SELECT payload,version FROM smartregression.web_diagram_states WHERE "
                    "owner_id=:owner AND project_id=:project AND commit=:commit AND mode=:mode",
                    owner=owner,
                    project=project,
                    commit=commit,
                    mode=mode,
                )
                .mappings()
                .first()
            )
            return (
                DiagramState.model_validate(row["payload"] | {"version": row["version"]})
                if row
                else None
            )

    def save_state(self, owner, project, commit, body):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.lock_owner(owner)
            tx.get(owner, project, lock=True)
            params = dict(owner=owner, project=project, commit=commit, mode=body.query.mode)
            row = tx.execute(
                "SELECT version FROM smartregression.web_diagram_states WHERE "
                "owner_id=:owner AND project_id=:project AND commit=:commit "
                "AND mode=:mode FOR UPDATE",
                **params,
            ).first()
            if (row.version if row else 0) != body.version:
                raise AuthFailure("version_conflict", 409)
            value = DiagramState.model_validate(body.model_dump() | {"version": body.version + 1})
            tx.execute(
                "INSERT INTO smartregression.web_diagram_states"
                "(owner_id,project_id,commit,mode,version,payload) "
                "VALUES(:owner,:project,:commit,:mode,:version,CAST(:payload AS jsonb)) "
                "ON CONFLICT(owner_id,project_id,commit,mode) DO UPDATE "
                "SET version=EXCLUDED.version,payload=EXCLUDED.payload,"
                "updated_at=CURRENT_TIMESTAMP",
                **params,
                version=value.version,
                payload=encoded(value.model_dump(mode="json")),
            )
            return value
