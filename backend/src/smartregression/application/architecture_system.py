"""Durable, bounded static discovery and separately consented multi-packet AI."""

import hashlib
import inspect
import json
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from datetime import UTC, datetime
from threading import Event, Thread
from types import SimpleNamespace

from smartregression.application.auth import AuthFailure
from smartregression.application.repository_errors import public_repository_error
from smartregression.contracts.architecture_system import SystemArchitectureView
from smartregression.contracts.repository import NarrativeResult, RepositoryTree
from smartregression.contracts.snapshots import SourceRange
from smartregression.core.architecture_context import (
    architecture_context,
    merge_proposal,
    offered_files,
)
from smartregression.core.architecture_discovery import (
    in_scope,
    package_roots,
    source_priority,
    supporting_source,
)
from smartregression.core.architecture_literals import safe_literals
from smartregression.core.architecture_system import (
    ANALYZER_VERSION,
    PROFILE,
    candidate_path,
    discover_system,
    is_microservice_project,
)
from smartregression.core.git.snapshots import TreeEntry, validate_snapshot_paths
from smartregression.core.retrieval.exclusions import contains_recognized_secret


def signature(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()


class SystemArchitectureService:
    def __init__(
        self,
        store,
        projects,
        source_factory,
        syntax,
        renderer,
        ai=None,
        generator=None,
        evidence_store=None,
    ):
        self.store, self.projects, self.source_factory = store, projects, source_factory
        self.syntax, self.renderer, self.ai, self.generator = syntax, renderer, ai, generator
        self.evidence_store = evidence_store

    def view(self, owner, project, commit=None, scope="", revision=None):
        self.projects.get(owner, project)
        document = self.store.document(owner, project, commit, scope=scope, revision=revision)
        if revision and not document:
            raise AuthFailure("architecture_not_found", 404)
        if not document:
            document = self.store.document(owner, project, commit, scope=scope, historical=True)
        if not document and not scope and hasattr(self.store, "legacy_document"):
            document = self.store.legacy_document(owner, project, commit)
        try:
            overview = self.projects.repository(owner, project)
        except AuthFailure as cause:
            if cause.code != "repository_metadata_pending":
                raise
            overview = None
        head = overview.commits[0].sha if overview and overview.commits else None
        return SystemArchitectureView(
            analyzer_version=ANALYZER_VERSION,
            document=document,
            current_commit=head,
            default_branch=overview.default_branch if overview else "",
            update_available=bool(
                document
                and (
                    (head and document.commit != head)
                    or document.profile != PROFILE
                    or document.analyzer_version != ANALYZER_VERSION
                )
            ),
            job=self.store.get(owner, project, scope=scope),
        )

    def prepare(self, owner, project, body):
        self.projects.get(owner, project)
        sha = body.commit
        if not sha:
            overview = self.projects.repository(owner, project)
            if not overview.commits:
                raise AuthFailure("repository_empty", 422)
            sha = overview.commits[0].sha
        return self.store.create(
            owner,
            project,
            sha,
            body.idempotency_key,
            {
                "kind": "static",
                "scope": body.scope,
                "operation": body.operation,
                "analyzer_version": ANALYZER_VERSION,
            },
        )

    def context(self, owner, project, commit, scope="", *, persist=True):
        self.projects.get(owner, project)
        doc = self.store.document(owner, project, commit, origin="static", scope=scope)
        if not doc or doc.readiness != "analysis":
            raise AuthFailure("snapshot_not_ready", 409)
        sources = {
            p: r["source"]
            for p, r in self.store.sources(owner, project, commit).items()
            if r.get("source")
            and in_scope(p, scope)
            and (not doc.source_paths or p in doc.source_paths)
        }
        preview = architecture_context(doc, sources)
        preview.provider = getattr(self.ai, "provider_label", "AI")
        if getattr(self.ai, "identity", ""):
            preview.context_hash = signature([preview.context_hash, self.ai.identity])
        return self.store.preview(owner, project, preview) if persist else preview

    def generate(self, owner, project, body):
        self.projects.get(owner, project)
        if not body.allow_metadata_egress:
            raise AuthFailure("metadata_egress_consent_required", 422)
        if not body.allow_excerpt_egress:
            raise AuthFailure("excerpt_egress_consent_required", 422)
        preview = self.context(owner, project, body.commit, body.scope, persist=False)
        if preview.context_hash != body.context_hash:
            raise AuthFailure("architecture_context_changed", 409)
        self.store.consent(owner, project, body.preview_id, body.commit, body.context_hash)
        if not preview.packets:
            raise AuthFailure("no_evidence", 422)
        if not self.ai or not self.generator:
            raise AuthFailure("provider_configuration", 503)
        if not self.ai.store.quota(owner).can_request:
            raise AuthFailure("ai_quota_exhausted", 403)
        config = self.ensure_evidence(owner, project, preview)
        return self.store.create(
            owner,
            project,
            body.commit,
            body.idempotency_key,
            {
                "kind": "generate",
                "context_hash": preview.context_hash,
                "snapshot_config": config,
                "allow_metadata_egress": True,
                "allow_excerpt_egress": True,
                "preview_id": body.preview_id,
                "scope": body.scope,
                "analyzer_version": ANALYZER_VERSION,
            },
        )

    def ensure_evidence(self, owner, project, preview):
        from smartregression.contracts.explorer import ExplorerGraph, GraphCoverage
        from smartregression.contracts.repository import RepositoryTree
        from smartregression.contracts.snapshots import ExplorerSnapshot

        if self.evidence_store is None:
            raise AuthFailure("architecture_unavailable", 503)
        config = signature(["system-architecture-evidence/1", preview.context_hash])
        if self.evidence_store.load(owner, project, preview.commit, config):
            return config
        records = self.store.sources(owner, project, preview.commit)
        manifest_key = ".system-manifest" + (
            ":" + signature(preview.scope) if preview.scope else ""
        )
        tree = RepositoryTree.model_validate(records[manifest_key]["tree"])
        selected = {f["path"] for f in preview.files} or {
            e.evidence.path for packet in preview.packets for e in packet
        }
        sources = {p: records[p]["source"] for p in selected}
        graph = ExplorerGraph(
            repository_id="github-" + signature(tree.repository_url),
            commit=preview.commit,
            config_digest=config,
            nodes=[],
            edges=[],
            unresolved=[],
            coverage=GraphCoverage(
                status="partial",
                analyzed_files=[],
                unparsed_files=[],
                unsupported_files=sorted(selected),
            ),
        )
        self.evidence_store.save(
            owner, project, ExplorerSnapshot(graph=graph, tree=tree, excluded_paths=[]), sources
        )
        return config

    @contextmanager
    def lease_guard(self, owner, project, identity, lease):
        stop, lost = Event(), Event()

        def heartbeat():
            while not stop.wait(20):
                try:
                    self.store.heartbeat(owner, project, identity, lease)
                except Exception:
                    lost.set()
                    return

        thread = Thread(target=heartbeat, daemon=True)
        thread.start()
        try:
            yield lost
        finally:
            stop.set()
            thread.join(timeout=5)

    def execute(self, owner, project, identity, *, resume=False):
        claimed = self.store.claim(owner, project, identity, resume=resume)
        if not claimed:
            return
        job, request, lease = claimed
        try:
            with self.lease_guard(owner, project, identity, lease):
                if request["kind"] == "generate":
                    self._generate(owner, project, job, request, lease)
                else:
                    self._read(owner, project, job, lease, request)
        except Exception as error:
            if isinstance(error, AuthFailure) and error.code == "architecture_lease_lost":
                return
            code = (
                error.code
                if isinstance(error, AuthFailure)
                else public_repository_error(error, "architecture_failed")
            )
            logging.getLogger(__name__).warning(
                "System architecture stopped: code=%s type=%s", code, type(error).__name__
            )
            try:
                current = self.store.get(owner, project, identity)
                is_not_ms = code == "not_microservice"
                self.store.progress(
                    owner,
                    project,
                    identity,
                    lease,
                    (
                        "Dự án này không phải là dự án microservice, vui lòng chọn một dự án khác."
                        if is_not_ms
                        else "Chưa hoàn tất; dữ liệu đã lưu vẫn còn"
                    ),
                    current.processed if current else 0,
                    current.total if current else 0,
                    status="failed" if is_not_ms else "interrupted",
                    error=code,
                )
            except AuthFailure as fence:
                if fence.code not in {
                    "architecture_lease_lost",
                    "project_archived",
                    "project_not_found",
                    "invalid_session",
                    "email_verification_required",
                }:
                    raise

    def _read(self, owner, project, job, lease, request=None):
        current = self.projects.get(owner, project)
        scope = (request or {}).get("scope", "")
        manifest_key = ".system-manifest" + (":" + signature(scope) if scope else "")
        records = self.store.sources(owner, project, job.commit)
        manifest = records.get(manifest_key) or (records.get(".system-manifest") if scope else None)
        legacy_sources = {}
        if not manifest and not scope and hasattr(self.store, "records"):
            legacy_sources = self.store.records(
                owner,
                project,
                job.commit,
                "web_architecture_sources",
                profile="system-architecture/1",
            )
            manifest = legacy_sources.get(".system-manifest")
        inventory_complete = manifest.get("complete", True) if manifest else True
        if manifest:
            tree = RepositoryTree.model_validate(manifest["tree"])
            if scope and not any(e.path == scope and e.kind == "directory" for e in tree.entries):
                raise AuthFailure("architecture_scope_invalid", 422)
            if (
                tree.commit != job.commit
                or tree.repository_url.lower() != current.repository_url.lower()
            ):
                raise AuthFailure("snapshot_identity_mismatch", 409)
            entries = [
                TreeEntry(e.path, e.git_mode or "100644", e.blob_sha, e.size)
                for e in tree.entries
                if e.kind == "file"
                and e.blob_sha
                and e.git_mode in {None, "100644", "100755"}
                and e.size is not None
                and 0 <= e.size <= 1_000_000
                and candidate_path(e.path)
                and in_scope(e.path, scope)
            ]
        else:
            with self.source_factory(current.repository_url) as source:
                checkpoints = self.store.records(
                    owner,
                    project,
                    job.commit,
                    "web_architecture_documents",
                    kind="system_inventory_tree",
                )
                source.architecture_cached_trees = {
                    v["cache_key"]: v
                    for v in checkpoints.values()
                    if v.get("artifact_kind") == "system_inventory_tree"
                    and v.get("scope", "") == scope
                }

                def checkpoint(cache_key, value):
                    value = {**value, "cache_key": cache_key}
                    self.store.save(
                        owner,
                        project,
                        str(job.id),
                        lease,
                        job.commit,
                        "web_architecture_documents",
                        {"inventory-" + signature([scope, cache_key]): value},
                    )

                source.architecture_checkpoint = checkpoint
                tree, entries = (
                    source.architecture_manifest(job.commit, scope)
                    if scope
                    else source.architecture_manifest(job.commit)
                )
                inventory_complete = getattr(source, "architecture_complete", True)
        self.store.save(
            owner,
            project,
            str(job.id),
            lease,
            job.commit,
            "web_architecture_sources",
            {
                manifest_key: {
                    "blob_sha": tree.tree_sha,
                    "source": None,
                    "tree": tree.model_dump(mode="json"),
                    "complete": inventory_complete,
                }
            },
        )
        records = self.store.sources(owner, project, job.commit)
        selected, omitted, size = [], {}, 0
        for entry in tree.entries:
            reason = entry.kind if entry.kind in {"symlink", "submodule"} else None
            if entry.kind == "file" and supporting_source(entry.path):
                reason = "supporting_source"
            if entry.kind == "file" and entry.size is not None and entry.size > 1_000_000:
                reason = "file_size_limit"
            if reason:
                omitted[reason] = omitted.get(reason, 0) + 1
        # Configuration is selected before implementation, preserving every app root.
        roots = package_roots({e.path: "" for e in entries})
        entries.sort(key=lambda e: source_priority(e.path, roots))
        # Round-robin source files across declared applications after configuration.
        structural = [e for e in entries if source_priority(e.path, roots)[0] == 0]
        buckets = {}
        for entry in entries:
            if entry in structural:
                continue
            root = max((r for r in roots if in_scope(entry.path, r)), key=len, default="")
            buckets.setdefault(root, []).append(entry)
        entries = structural + [
            items[i]
            for i in range(max(map(len, buckets.values()), default=0))
            for items in buckets.values()
            if i < len(items)
        ]
        for entry in entries:
            if len(selected) >= 2000 or size + entry.size > 16_000_000:
                omitted["profile_limit"] = omitted.get("profile_limit", 0) + 1
                continue
            selected.append(entry)
            size += entry.size
            if entry.path in records and records[entry.path]["blob_sha"] != entry.blob_id:
                raise AuthFailure("snapshot_identity_mismatch", 409)
        total = len(selected)
        if not self.store.document(owner, project, job.commit, scope=scope):
            from smartregression.contracts.architecture_system import (
                SystemCoverage,
                SystemDocument,
                SystemSubsystem,
                SystemView,
            )
            from smartregression.core.architecture_system import identity as system_identity

            inventory_revision = signature(
                [ANALYZER_VERSION, job.commit, scope, tree.tree_sha, "inventory"]
            )
            inventory = SystemDocument(
                schema_version="2.0.0",
                profile=PROFILE,
                analyzer_version=ANALYZER_VERSION,
                repository_url=current.repository_url,
                commit=job.commit,
                scope=scope,
                revision=inventory_revision,
                context_hash=inventory_revision,
                title="Bản đồ dự án",
                introduction=(
                    "Đã đọc bản đồ dự án. Hệ thống đang đọc nội dung "
                    "để xác định vai trò và kết nối; các tên công nghệ "
                    "ở đây mới được nhận diện từ tên manifest."
                ),
                components=[],
                relationships=[],
                groups=[],
                views=[
                    SystemView(
                        id="overview",
                        label="Bản đồ dự án",
                        description="Đang đọc nội dung; chưa kết luận kiến trúc.",
                        component_ids=[],
                        relationship_ids=[],
                    )
                ],
                flows=[],
                evidence=[],
                coverage=SystemCoverage(
                    indexed_files=0,
                    inventory_entries=len(tree.entries),
                    eligible_files=total,
                    partial=True,
                    inventory_complete=inventory_complete,
                ),
                subsystems=[
                    SystemSubsystem(
                        id=system_identity("subsystem", root),
                        path=root,
                        label=root or "Dự án chính",
                        ecosystem=ecosystem,
                    )
                    for root, (ecosystem, _) in roots.items()
                ],
                readiness="inventory",
                created_at=datetime.now(UTC).isoformat(),
            )
            self._save_revision(
                owner,
                project,
                str(job.id),
                lease,
                job.commit,
                "web_architecture_documents",
                {"inventory-document-" + inventory_revision: inventory.model_dump(mode="json")},
            )
        reusable = {
            e.path: legacy_sources[e.path]
            for e in selected
            if e.path not in records
            and e.path in legacy_sources
            and legacy_sources[e.path].get("blob_sha") == e.blob_id
        }
        missing = [e for e in selected if e.path not in records and e.path not in reusable]
        reusable.update(self.store.reusable_sources(owner, project, job.commit, missing))
        for path, record in list(reusable.items()):
            source_text = record.get("source")
            if source_text is not None:
                raw = source_text.encode("utf-8")
                if (
                    hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
                    != record["blob_sha"]
                ):
                    raise AuthFailure("snapshot_integrity_failed", 503)
                if "\0" in source_text or contains_recognized_secret(source_text):
                    reusable[path] = {**record, "source": None, "reason": "excluded_content"}
        if reusable:
            self.store.save(
                owner, project, str(job.id), lease, job.commit, "web_architecture_sources", reusable
            )
            records = self.store.sources(owner, project, job.commit)
        done = sum(e.path in records for e in selected)
        pending = [e for e in selected if e.path not in records]

        # Fast 2-second microservice pre-check on large repositories before downloading
        # or AST-parsing hundreds/thousands of source files (e.g., 600 MB monolith repos).
        if not scope and len(selected) > 40:
            from pathlib import PurePosixPath

            from smartregression.core.microservice_gate import is_microservice_repository

            all_tree_paths = [e.path for e in tree.entries]
            if not is_microservice_repository(all_tree_paths):
                manifest_names = {
                    "docker-compose.yml",
                    "docker-compose.yaml",
                    "compose.yml",
                    "compose.yaml",
                    "package.json",
                    "pom.xml",
                    "build.gradle",
                    "build.gradle.kts",
                    "pyproject.toml",
                    "go.mod",
                    "cargo.toml",
                }
                manifest_entries = [
                    e
                    for e in selected
                    if (
                        PurePosixPath(e.path).name.casefold() in manifest_names
                        or PurePosixPath(e.path)
                        .name.casefold()
                        .startswith(("docker-compose", "compose.", "dockerfile"))
                        or PurePosixPath(e.path).suffix.casefold() == ".csproj"
                    )
                ][:30]
                manifest_sources = {
                    e.path: records[e.path]["source"]
                    for e in manifest_entries
                    if e.path in records and records[e.path].get("source") is not None
                }
                missing_manifests = [e for e in manifest_entries if e.path not in records]
                if missing_manifests:
                    with self.source_factory(current.repository_url) as pre_src:
                        pre_src.verify_public()
                        for entry in missing_manifests:
                            try:
                                raw = pre_src.web_blob(job.commit, entry)
                                text_val = raw.decode("utf-8")
                                if "\0" not in text_val and not contains_recognized_secret(
                                    text_val
                                ):
                                    manifest_sources[entry.path] = text_val
                            except Exception:
                                continue
                if not manifest_sources:
                    raise AuthFailure("not_microservice", 422)
                pre_doc = discover_system(
                    current.repository_url,
                    job.commit,
                    manifest_sources,
                    syntax={},
                    inventory_entries=len(tree.entries),
                )
                if not is_microservice_project(pre_doc):
                    raise AuthFailure("not_microservice", 422)

        if pending:
            with self.source_factory(current.repository_url) as source:
                source.verify_public()
                source.prepare_web_batch(job.commit, tree)
                saved = {}
                failure = None

                def read(entry):
                    raw = source.web_blob(job.commit, entry)
                    try:
                        value = raw.decode("utf-8")
                        reason = (
                            "binary"
                            if "\0" in value
                            else "recognized_secret"
                            if contains_recognized_secret(value)
                            else None
                        )
                    except UnicodeError:
                        value, reason = None, "encoding"
                    return entry.path, {
                        "source": value if not reason else None,
                        "blob_sha": entry.blob_id,
                        "reason": reason,
                    }

                with ThreadPoolExecutor(max_workers=12) as pool:
                    futures = [pool.submit(read, e) for e in pending]
                    for future in as_completed(futures):
                        try:
                            path, value = future.result()
                            saved[path] = value
                        except Exception as error:
                            failure = failure or error
                            for pending_future in futures:
                                pending_future.cancel()
                        if len(saved) >= 100:
                            self.store.save(
                                owner,
                                project,
                                str(job.id),
                                lease,
                                job.commit,
                                "web_architecture_sources",
                                saved,
                            )
                            done += len(saved)
                            saved = {}
                            self.store.progress(
                                owner,
                                project,
                                str(job.id),
                                lease,
                                "Đang đọc mã và cấu hình dự án",
                                done,
                                total,
                            )
                if saved:
                    self.store.save(
                        owner,
                        project,
                        str(job.id),
                        lease,
                        job.commit,
                        "web_architecture_sources",
                        saved,
                    )
                    done += len(saved)
                if failure:
                    raise failure
        self.store.progress(
            owner,
            project,
            str(job.id),
            lease,
            "Đang tìm thành phần, luồng và môi trường",
            done,
            total,
        )
        records = self.store.sources(owner, project, job.commit)
        selected_paths = {e.path for e in selected}
        sources = {
            p: r["source"]
            for p, r in records.items()
            if r.get("source") is not None and p in selected_paths
        }
        for value in records.values():
            if value.get("reason"):
                omitted[value["reason"]] = omitted.get(value["reason"], 0) + 1
        # Persist immutable per-file parser facts as internal document artifacts.
        # Restart/resume reuses completed batches instead of reparsing the repo.
        saved_facts = self.store.records(
            owner, project, job.commit, "web_architecture_documents", kind="system_parser_facts"
        )
        expected_keys = {
            "facts-" + signature([PROFILE, ANALYZER_VERSION, p, records[p]["blob_sha"]])
            for p in sources
            if p.endswith((".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".java"))
        }
        reused_facts = self.store.reusable_facts(
            owner, project, job.commit, expected_keys - saved_facts.keys()
        )
        if reused_facts:
            self.store.save(
                owner,
                project,
                str(job.id),
                lease,
                job.commit,
                "web_architecture_documents",
                reused_facts,
            )
            saved_facts.update(reused_facts)
        syntax, pending = {}, []
        for path, source in sources.items():
            if not path.endswith((".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".java")):
                continue
            key = "facts-" + signature([PROFILE, ANALYZER_VERSION, path, records[path]["blob_sha"]])
            if key in saved_facts:
                syntax[path] = saved_facts[key]["facts"]
            else:
                pending.append((path, source, key))
        syntax_total = len(syntax) + len(pending)
        batch, size = [], 0
        for item in [*pending, None]:
            if batch and (
                item is None or len(batch) >= 250 or size + len(item[1].encode()) > 4_000_000
            ):
                try:
                    captured = self.syntax({p: source for p, source, _ in batch})
                except ValueError, OSError, RecursionError:
                    captured = {}
                    for p, source, _ in batch:
                        try:
                            captured.update(self.syntax({p: source}))
                        except ValueError, OSError, RecursionError:
                            captured[p] = {
                                "calls": [],
                                "syntax_errors": 1,
                                "partial": True,
                                "error_code": "parser_failed",
                            }
                captured = safe_literals(captured)
                for path, _, _ in batch:
                    captured.setdefault(path, {"calls": [], "syntax_errors": 0, "partial": True})
                facts = {
                    key: {"artifact_kind": "system_parser_facts", "path": p, "facts": captured[p]}
                    for p, _, key in batch
                    if p in captured
                }
                self.store.save(
                    owner,
                    project,
                    str(job.id),
                    lease,
                    job.commit,
                    "web_architecture_documents",
                    facts,
                )
                syntax.update(captured)
                batch, size = [], 0
                self.store.progress(
                    owner,
                    project,
                    str(job.id),
                    lease,
                    "Đang đọc cú pháp và giữ kết quả từng lô",
                    len(syntax),
                    syntax_total,
                    stage="parsing",
                )
            if item:
                batch.append(item)
                size += len(item[1].encode())
        doc = discover_system(
            current.repository_url,
            job.commit,
            sources,
            syntax=syntax,
            inventory_entries=len(tree.entries),
            skipped=omitted,
        )
        if not scope and not is_microservice_project(doc):
            raise AuthFailure("not_microservice", 422)
        doc.coverage.eligible_files = total
        doc.coverage.inventory_complete = inventory_complete
        doc.coverage.partial |= not inventory_complete
        doc.scope = scope
        doc.source_paths = sorted(sources)
        doc.context_hash = signature(
            [
                PROFILE,
                ANALYZER_VERSION,
                job.commit,
                scope,
                {p: records[p]["blob_sha"] for p in sources},
            ]
        )
        doc.revision = doc.context_hash
        old = self.store.document(owner, project, job.commit, origin="static", scope=scope)
        if not old or old.context_hash != doc.context_hash:
            self.store.save(
                owner,
                project,
                str(job.id),
                lease,
                job.commit,
                "web_architecture_documents",
                {"static-" + doc.context_hash: doc.model_dump(mode="json")},
            )
        self.store.progress(
            owner,
            project,
            str(job.id),
            lease,
            "Kiến trúc từ mã nguồn và cấu hình đã sẵn sàng",
            done,
            total,
            status="partial" if doc.coverage.partial else "completed",
        )

    def _generate(self, owner, project, job, request, lease):
        preview = self.context(owner, project, job.commit, request.get("scope", ""), persist=False)
        if preview.context_hash != request["context_hash"]:
            raise AuthFailure("architecture_context_changed", 409)
        doc = self.store.document(owner, project, job.commit, origin="static", scope=preview.scope)
        sources = {
            p: r["source"]
            for p, r in self.store.sources(owner, project, job.commit).items()
            if r.get("source")
        }
        files = {f["id"]: f for f in preview.files}
        # Reserve/store each step before any provider call. Unknown attempts are
        # never silently repeated on resume.
        packets = list(preview.packets)
        seen, sent_bytes = set(), 0
        for ordinal in range(9):
            synthesis = not packets or ordinal == 8
            self.store.consent(
                owner, project, request.get("preview_id", ""), job.commit, preview.context_hash
            )
            self.store.progress(
                owner,
                project,
                str(job.id),
                lease,
                "AI đang tổng hợp kiến trúc" if synthesis else "AI đang đọc gói bằng chứng",
                ordinal,
                9,
            )
            previous = self.store.step(owner, project, str(job.id), ordinal)
            excerpts = packets.pop(0) if not synthesis else []
            excerpts = [e for e in excerpts if e.evidence.id not in seen]
            seen.update(e.evidence.id for e in excerpts)
            sent_bytes += sum(len(e.content.encode()) for e in excerpts)
            if sent_bytes > 72000:
                raise AuthFailure("provider_budget", 422)
            if previous and previous["payload"]:
                from smartregression.contracts.architecture_system import SystemProposal

                proposal = SystemProposal.model_validate(previous["payload"]["proposal"])
                receipt = NarrativeResult.model_validate(previous["payload"]["receipt"])
            else:
                if previous:
                    raise AuthFailure("architecture_step_unknown", 409)
                scope = {
                    "key": f"system-architecture:{job.id}:{ordinal}",
                    "hash": preview.context_hash,
                    "provenance": {
                        "job": str(job.id),
                        "packet": ordinal,
                        "generation_limit": preview.generation_limit,
                    },
                    "commit": job.commit,
                    "config": request["snapshot_config"],
                    "architecture_job": str(job.id),
                }
                body = SimpleNamespace(
                    action="architecture", idempotency_key=f"architecture-step-{job.id}-{ordinal}"
                )
                ai_job, _, batch, campaign = self.ai.store.reserve(
                    owner, project, None, body, signature([scope["hash"], ordinal]), scope=scope
                )
                self.store.step(
                    owner, project, str(job.id), ordinal, lease=lease, ai_request=str(ai_job.id)
                )
                if not self.ai.store.start(owner, str(ai_job.id)):
                    raise AuthFailure("architecture_step_unknown", 409)
                paths = {e.evidence.path for e in excerpts}
                proof_ids = {e.id for e in doc.evidence if e.path in paths}
                relevant = {c.id for c in doc.components if set(c.evidence_ids) & proof_ids}
                relevant |= {
                    i
                    for e in doc.relationships
                    if set(e.evidence_ids) & proof_ids
                    for i in (e.source, e.target)
                }
                candidates = [c for c in doc.components if synthesis or c.id in relevant]
                category_buckets = {}
                for c in sorted(candidates, key=lambda c: (c.environment != "application", c.id)):
                    category_buckets.setdefault(c.category, []).append(c)
                balanced = [
                    items[i]
                    for i in range(max(map(len, category_buckets.values()), default=0))
                    for items in category_buckets.values()
                    if i < len(items)
                ]
                catalog = [
                    {
                        "id": c.id,
                        "label": c.label,
                        "technology": c.technology,
                        "category": c.category,
                    }
                    for c in balanced[:20]
                ]
                context = {
                    "catalog": catalog,
                    "relationship_ids": [e.id for e in doc.relationships][:30],
                    "stage": "synthesis" if synthesis else "evidence",
                    "allowed_files": offered_files(preview.files, paths, ordinal)
                    if not synthesis
                    else [],
                }
                if synthesis:
                    context["known_relationships"] = [
                        {"id": e.id, "from": e.source, "to": e.target, "label": e.label}
                        for e in doc.relationships
                    ][:30]
                    context["context_partial"] = (
                        len(doc.components) > 20 or len(doc.relationships) > 30
                    )
                try:
                    proposal, receipt = self.generator(
                        SimpleNamespace(excerpts=excerpts, context=context),
                        str(ai_job.id),
                        batch,
                        campaign,
                        synthesis,
                    )
                except Exception:
                    proposal, receipt = (
                        None,
                        NarrativeResult(status="failed", error_code="provider_configuration"),
                    )
                if proposal is not None:
                    self.store.step(
                        owner,
                        project,
                        str(job.id),
                        ordinal,
                        lease=lease,
                        payload={
                            "proposal": proposal.model_dump(mode="json"),
                            "receipt": receipt.model_dump(mode="json"),
                        },
                    )
                self.ai.store.finish(owner, str(ai_job.id), receipt)
                if proposal is None:
                    raise AuthFailure(receipt.error_code or "provider_invalid_output", 503)
            doc = merge_proposal(doc, proposal, excerpts, ordinal=ordinal, model=receipt.model)
            if synthesis:
                break
            from smartregression.contracts.architecture_system import SystemExcerpt
            from smartregression.contracts.explorer import GraphEvidence
            from smartregression.core.architecture_system import identity as evidence_identity

            extra, extra_size = [], 0
            for needed in proposal.evidence_requests:
                if needed.file_id not in files:
                    raise AuthFailure("architecture_invalid_evidence_request", 422)
                path = files[needed.file_id]["path"]
                lines = sources[path].splitlines()
                start = needed.line_start
                chosen = []
                for line in lines[start - 1 : start + 69]:
                    if len("\n".join([*chosen, line]).encode()) > 4500:
                        break
                    chosen.append(line)
                content = "\n".join(chosen)
                if not content.strip():
                    doc.limitations = list(
                        dict.fromkeys(
                            [
                                *doc.limitations,
                                "Có khoảng dòng không tạo được trích đoạn trong giới hạn; "
                                "nội dung đó không được gửi AI.",
                            ]
                        )
                    )
                    continue
                end = start + len(chosen) - 1
                proof = GraphEvidence(
                    id=evidence_identity(job.commit, path, str(start), str(end)),
                    commit=job.commit,
                    path=path,
                    line_start=start,
                    line_end=end,
                )
                if content and proof.id not in seen and extra_size + len(content.encode()) <= 9000:
                    extra.append(SystemExcerpt(evidence=proof, content=content))
                    extra_size += len(content.encode())
            if extra:
                packets.insert(0, extra)
            # Publish validated partial revisions so provider failure cannot erase them.
            doc.revision = signature([preview.context_hash, ordinal, "partial"])
            doc.ai_complete = False
            doc.created_at = datetime.now(UTC).isoformat()
            partial_key = doc.origin + "-partial-" + doc.revision
            self._save_revision(
                owner,
                project,
                str(job.id),
                lease,
                job.commit,
                "web_architecture_documents",
                {partial_key: doc.model_dump(mode="json")},
            )
        doc.context_hash = preview.context_hash
        doc.ai_complete = True
        doc.revision = signature([preview.context_hash, "final"])
        doc.created_at = datetime.now(UTC).isoformat()
        self._save_revision(
            owner,
            project,
            str(job.id),
            lease,
            job.commit,
            "web_architecture_documents",
            {doc.origin + "-" + preview.context_hash: doc.model_dump(mode="json")},
        )
        self.store.progress(
            owner,
            project,
            str(job.id),
            lease,
            "Đã lưu kiến trúc AI có bằng chứng",
            ordinal + 1,
            ordinal + 1,
            status="completed",
        )

    def _save_revision(self, owner, project, identity, lease, commit, table, entries):
        key = next(iter(entries))
        if not self.store.records(owner, project, commit, table, key=key):
            self.store.save(owner, project, identity, lease, commit, table, entries)

    def inventory(self, owner, project, commit, scope="", cursor=0, limit=25):
        from smartregression.contracts.architecture_system import SystemInventory

        self.projects.get(owner, project)
        key = ".system-manifest" + (":" + signature(scope) if scope else "")
        record = self.store.sources(owner, project, commit).get(key)
        if not record:
            raise AuthFailure("snapshot_not_ready", 409)
        entries = sorted(record["tree"]["entries"], key=lambda e: e["path"])
        entries = [e for e in entries if in_scope(e["path"], scope)]
        return SystemInventory(
            commit=commit,
            scope=scope,
            entries=entries[cursor : cursor + limit],
            next_cursor=str(cursor + limit) if cursor + limit < len(entries) else None,
            complete=record.get("complete", True),
        )

    def render(self, owner, project, commit, view, group, scope="", revision=None, *, nonce=None):
        self.projects.get(owner, project)
        doc = self.store.document(
            owner, project, commit, scope=scope, revision=revision, historical=True
        )
        if not doc and not scope and not revision:
            doc = self.store.legacy_document(owner, project, commit)
        if not doc:
            raise AuthFailure("architecture_not_found", 404)
        if view not in {v.id for v in doc.views}:
            raise AuthFailure("architecture_view_not_found", 404)
        if group and group not in {g.id for g in doc.groups}:
            raise AuthFailure("architecture_group_not_found", 404)
        try:
            sig = inspect.signature(self.renderer)
            if nonce is not None and (
                "nonce" in sig.parameters
                or any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
            ):
                return self.renderer(doc, view, group, nonce=nonce)
            return self.renderer(doc, view, group)
        except Exception as cause:
            code = (
                "architecture_render_busy"
                if isinstance(cause, ValueError) and str(cause) == "architecture_render_busy"
                else "architecture_render_failed"
            )
            logging.getLogger(__name__).warning(
                "Native architecture render stopped: type=%s", type(cause).__name__
            )
            raise AuthFailure(code, 503) from None

    def source(self, owner, project, commit, path, start, end):
        self.projects.get(owner, project)
        validate_snapshot_paths([path])
        if end < start or end - start >= 200:
            raise AuthFailure("source_range_invalid", 422)
        record = self.store.records(
            owner, project, commit, "web_architecture_sources", key=path
        ).get(path)
        if not record:
            record = self.store.records(
                owner,
                project,
                commit,
                "web_architecture_sources",
                key=path,
                profile="system-architecture/1",
            ).get(path)
        if not record or record.get("source") is None:
            raise AuthFailure("source_not_found", 404)
        lines = record["source"].splitlines()
        if start > len(lines):
            raise AuthFailure("source_range_invalid", 422)
        content = "\n".join(lines[start - 1 : end])
        if len(content.encode()) > 20000:
            raise AuthFailure("source_range_invalid", 422)
        return SourceRange(
            commit=commit,
            path=path,
            line_start=start,
            line_end=min(end, len(lines)),
            content=content,
        )
