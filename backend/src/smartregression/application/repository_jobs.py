"""Checkpointed read-only acquisition; no DB transactions held across network/parsing."""

import hashlib
import json
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from smartregression.application.auth import AuthFailure
from smartregression.application.repository_errors import public_repository_error
from smartregression.contracts.diagrams import DiagramQuery
from smartregression.contracts.explorer import (
    ExplorerGraph,
    ExplorerNode,
    GraphCoverage,
    GraphEvidence,
    UnresolvedRelation,
)
from smartregression.contracts.repository_jobs import (
    ArchitectureExcerpt,
    ArchitecturePreview,
    ArchitectureView,
    CommitChange,
    CommitImpact,
)
from smartregression.contracts.snapshots import ExplorerSnapshot, SourceRange
from smartregression.core.diagrams import dependency_document
from smartregression.core.explorer.architecture import artifact_for, preview_sources, static_meaning
from smartregression.core.explorer.change_details import (
    collect_unresolved_clues,
    dependents_for_file,
    reverse_import_map,
    summarize_file_change,
)
from smartregression.core.explorer.coverage import update_diagnostics
from smartregression.core.explorer.graph import (
    PARSER_CONFIG,
    build_graph,
    impact,
    python_source_roots,
)
from smartregression.core.explorer.web_index import parse_record, selected_manifest, unpack_facts
from smartregression.core.retrieval.exclusions import contains_recognized_secret


class RepositoryJobService:
    def __init__(
        self,
        store,
        projects,
        explorer,
        source_factory,
        parse_javascript,
        layout,
        ai=None,
        generator=None,
    ):
        (
            self.store,
            self.projects,
            self.explorer,
            self.source_factory,
            self.parse_javascript,
            self.layout,
            self.ai,
            self.generator,
        ) = store, projects, explorer, source_factory, parse_javascript, layout, ai, generator

    def commit_info(self, owner, project, sha):
        current = self.projects.get(owner, project)
        with self.source_factory(current.repository_url) as source:
            return source.commit_info(sha)

    def create(self, owner, project, body):
        current = self.projects.get(owner, project)
        commit = body.commit
        if commit is None:
            overview = self.projects.repository(owner, project)
            if not overview.commits:
                raise AuthFailure("repository_empty", 422)
            commit = overview.commits[0].sha
        base = body.base
        if body.operation == "changes" and base is None:
            item = self.commit_info(owner, project, commit)
            base = item.parents[0] if item.parents else None
        if base == commit:
            raise AuthFailure("invalid_comparison", 422)
        return self.store.create(owner, project, body, commit, base, current.repository_url)

    def execute(self, owner, project, identity):
        lease = self.store.start(owner, project, identity)
        if not lease:
            return
        job = self.store.get(owner, project, identity)
        progress = [0, 0]

        def report(processed, total, phase, status="reading", result=None, error=None):
            progress[:] = [processed, total]
            self.store.progress(
                owner, project, identity, lease, processed, total, phase, status, result, error
            )

        try:
            target = self.index(owner, project, job.commit, report)
            partial = target.graph.coverage.status == "partial"
            if job.operation == "changes":

                def previous_report(processed, total, phase, status="reading", **kwargs):
                    report(processed, total, "Phiên bản trước: " + phase, status, **kwargs)

                old = self.index(owner, project, job.base, previous_report) if job.base else None
                partial = partial or bool(old and old.graph.coverage.status == "partial")
                result = self.compare(owner, project, job, target, old).model_dump(mode="json")
            else:
                records = self.store.files(owner, project, job.commit)
                preview = preview_sources(job.commit, records)
                artifact = artifact_for(
                    target.tree.repository_url, preview, static_meaning(preview), self.layout
                )
                self.store.save_architecture(owner, project, artifact)
                result = {
                    "commit": job.commit,
                    "analyzed_files": len(target.graph.coverage.analyzed_files),
                    "unparsed_files": len(target.graph.coverage.unparsed_files),
                    "excluded_files": len(target.excluded_paths),
                    "coverage": target.graph.coverage.status,
                }
            report(
                progress[1],
                progress[1],
                "Đã đọc dữ liệu; kết quả sẵn sàng",
                "partial" if partial else "completed",
                result,
            )
        except Exception as cause:
            if isinstance(cause, AuthFailure) and cause.code == "analysis_lease_lost":
                return
            code = (
                cause.code
                if isinstance(cause, AuthFailure)
                else public_repository_error(cause, "repository_analysis_failed")
            )
            logging.getLogger(__name__).warning(
                "Repository job stopped: type=%s code=%s", type(cause).__name__, code
            )
            retry_after = getattr(cause, "retry_after", None)
            report(
                progress[0],
                progress[1],
                "Tác vụ dừng; dữ liệu đã đọc vẫn được giữ",
                "interrupted"
                if code in {"github_rate_limit", "github_timeout", "github_unavailable"}
                else "failed",
                error=code,
                result={
                    "retry_at": (datetime.now(UTC) + timedelta(seconds=retry_after)).isoformat(),
                    "retry_after_seconds": retry_after,
                }
                if retry_after
                else None,
            )

    def index(self, owner, project, commit, report):
        current = self.projects.get(owner, project)
        if current.archived:
            raise AuthFailure("project_archived", 409)
        cached = self.explorer.store.load(owner, project, commit, PARSER_CONFIG)
        if cached:
            report(len(cached[1]), len(cached[1]), "Đang mở các file đã lưu")
            return cached[0]
        with self.source_factory(current.repository_url) as source:
            tree, entries = source.web_manifest(commit)
        chosen, skipped = selected_manifest(entries)
        records = self.store.files(owner, project, commit)
        reuse = self.store.reusable_files(
            owner, project, [e for e in chosen if e.path not in records]
        )
        if reuse:
            self.store.save_files(owner, project, commit, reuse)
            records = self.store.files(owner, project, commit)
        for entry in chosen:
            if entry.path in records and records[entry.path]["blob_sha"] != entry.blob_id:
                raise AuthFailure("snapshot_integrity_failed", 503)
        complete = sum(e.path in records for e in chosen)
        overview_published = self.store.architecture(owner, project, commit=commit) is not None
        report(complete, len(chosen), "Đang đọc file của dự án")
        missing = [e for e in chosen if e.path not in records]
        batches = []
        batch = []
        size = 0
        for entry in missing:
            if batch and (len(batch) == 250 or size + entry.size > 4_000_000):
                batches.append(batch)
                batch = []
                size = 0
            batch.append(entry)
            size += entry.size
        if batch:
            batches.append(batch)
        for batch in batches:
            saved = []
            failure = None
            with self.source_factory(current.repository_url) as source:
                source.verify_public()
                source.prepare_web_batch(commit, tree)

                def read(entry):
                    return entry, parse_record(
                        entry.path, source.web_blob(commit, entry), self.parse_javascript
                    )

                with ThreadPoolExecutor(max_workers=4) as pool:
                    pending = {pool.submit(read, e): e for e in batch}
                    for future in as_completed(pending):
                        if future.cancelled():
                            continue
                        try:
                            entry, value = future.result()
                            saved.append((entry.path, entry.blob_id, value))
                        except Exception as error:
                            if failure is None:
                                failure = error
                            for remaining in pending:
                                remaining.cancel()
                        if len(saved) >= 16:
                            self.store.save_files(owner, project, commit, saved)
                            complete += len(saved)
                            saved = []
                            report(complete, len(chosen), "Đang đọc và phân tích file", "parsing")
                            if not overview_published:
                                self.publish_overview(owner, project, commit, tree)
                                overview_published = True
            # Successful records survive a rate-limit/network failure in the same batch.
            self.store.save_files(owner, project, commit, saved)
            complete += len(saved)
            report(complete, len(chosen), "Đang phân tích các file đã đọc", "parsing")
            if failure:
                raise failure
        records = self.store.files(owner, project, commit)
        selected_paths = {entry.path for entry in chosen}
        records = {path: value for path, value in records.items() if path in selected_paths}
        sources = {p: v["source"] for p, v in records.items() if v.get("source") is not None}
        facts = {
            p: unpack_facts(v["facts"]) for p, v in records.items() if v.get("facts") is not None
        }
        report(len(chosen), len(chosen), "Đang nối quan hệ giữa các phần của dự án", "summarizing")
        repo = (
            "github-"
            + hashlib.sha256(
                current.repository_url.removeprefix("https://github.com/").lower().encode()
            ).hexdigest()
        )
        large = len(facts) > 250
        try:
            graph = build_graph(
                repo,
                commit,
                sources,
                self.parse_javascript,
                known_paths=[e.path for e in tree.entries],
                parsed_files=facts,
                file_relations_only=large,
            )
        except ValueError as error:
            if str(error) not in {"graph_timeout", "graph_size_limit"}:
                raise
            # Keep verified sources. Empty edges must not imply no dependency.
            graph = ExplorerGraph(
                repository_id=repo,
                commit=commit,
                config_digest=PARSER_CONFIG,
                nodes=[
                    ExplorerNode(
                        id=hashlib.sha256((repo + commit + path).encode()).hexdigest(),
                        path=path,
                        kind="file",
                        label=path.rsplit("/", 1)[-1],
                    )
                    for path in sorted(facts)
                ],
                edges=[],
                unresolved=[
                    UnresolvedRelation(
                        path=next(iter(facts), ""),
                        reference="",
                        reason=str(error),
                    )
                ],
                coverage=GraphCoverage(
                    status="partial",
                    analyzed_files=[],
                    unparsed_files=sorted(facts),
                    unsupported_files=[],
                ),
            )
        excluded = [p for p, v in records.items() if v.get("reason")]
        code_paths = {
            e.path for e in tree.entries if e.kind == "file" and e.path.endswith((".py", ".js"))
        }
        omitted = code_paths - set(facts)
        graph.coverage.unsupported_files = sorted(set(graph.coverage.unsupported_files) | omitted)
        if omitted or excluded or skipped or large:
            graph.coverage.status = "partial"
        if large:
            graph.unresolved.append(
                UnresolvedRelation(
                    path=next(iter(facts), ""),
                    reference="",
                    reason="symbol_calls_not_indexed_large_scope",
                )
            )
        update_diagnostics(graph, excluded + skipped)
        snapshot = ExplorerSnapshot(
            graph=graph, tree=tree, excluded_paths=sorted(set(excluded + skipped))
        )
        self.explorer.store.save(owner, project, snapshot, sources)
        return snapshot

    def compare(self, owner, project, job, target, old):
        current = self.projects.get(owner, project)
        info = self.commit_info(owner, project, job.commit)
        before = (
            {
                e.path: (e.kind, e.blob_sha, e.git_mode)
                for e in old.tree.entries
                if e.kind != "directory"
            }
            if old
            else {}
        )
        after = {
            e.path: (e.kind, e.blob_sha, e.git_mode)
            for e in target.tree.entries
            if e.kind != "directory"
        }
        raw_changes = [
            (
                p,
                "added" if p not in before else "deleted" if p not in after else "modified",
            )
            for p in sorted(before.keys() | after.keys())
            if p not in before or p not in after or before[p] != after[p]
        ]
        explorer_store = getattr(self.explorer, "store", None)
        target_loaded = (
            explorer_store.load(owner, project, target.graph.commit, PARSER_CONFIG)
            if explorer_store is not None
            else None
        )
        target_sources = target_loaded[1] if target_loaded else {}
        old_loaded = (
            explorer_store.load(owner, project, old.graph.commit, PARSER_CONFIG)
            if old and explorer_store is not None
            else None
        )
        old_sources = old_loaded[1] if old_loaded else {}
        target_rev = reverse_import_map(target.graph)
        old_rev = reverse_import_map(old.graph if old else None)
        include_diff_budget = len(raw_changes) <= 450
        changes = []
        for p, kind in raw_changes:
            details = summarize_file_change(
                p,
                kind,
                old_sources.get(p) if kind != "added" else None,
                target_sources.get(p) if kind != "deleted" else None,
                self.parse_javascript,
                include_diff=include_diff_budget,
            )
            rev = old_rev if kind == "deleted" else target_rev
            direct_deps, indirect_deps, direct_cnt, indirect_cnt = dependents_for_file(rev, p)
            changes.append(
                CommitChange(
                    path=p,
                    change=kind,
                    **details,
                    direct_dependents=direct_deps,
                    indirect_dependents=indirect_deps,
                    direct_impact_count=direct_cnt,
                    indirect_impact_count=indirect_cnt,
                )
            )
        changed = {c.path for c in changes}
        target_known = {n.path for n in target.graph.nodes if n.kind == "file"}
        newer = impact(target.graph, changed & target_known)
        direct = set(newer.direct)
        indirect = set(newer.indirect)
        paths = dict(newer.paths)
        proofs = []
        if old:
            old_known = {n.path for n in old.graph.nodes if n.kind == "file"}
            deleted = changed - target_known
            older = impact(old.graph, deleted & old_known)
            direct.update(older.direct)
            indirect.update(older.indirect)
            paths.update(older.paths)
            proofs.extend(
                e.evidence
                for e in old.graph.edges
                if e.kind == "imports" and e.target_path in deleted
            )
        direct -= changed
        indirect -= changed | direct
        union = set(target.graph.coverage.analyzed_files) | (
            set(old.graph.coverage.analyzed_files) if old else set()
        )
        counts = {
            "changed": len(changed & union),
            "direct": len(direct & union),
            "indirect": len(indirect & union),
            "potential": len((changed | direct | indirect) & union),
        }
        summary = newer.model_copy(
            update={
                "changed": sorted(changed),
                "direct": sorted(direct),
                "indirect": sorted(indirect),
                "paths": paths,
                "denominator": len(union) or None,
                "counts": counts,
                "percentages": {
                    k: round(v * 100 / len(union), 2) if union else None for k, v in counts.items()
                },
                "unknown_changed_count": len(changed - union),
            }
        )
        if old and old.graph.coverage.status == "partial":
            summary = summary.model_copy(
                update={"coverage": summary.coverage.model_copy(update={"status": "partial"})}
            )
        proofs.extend(
            e.evidence
            for e in target.graph.edges
            if e.kind == "imports" and e.target_path in changed | direct | indirect
        )
        focus = next(iter(sorted(changed & target_known)), "")
        diagram = dependency_document(
            target.graph,
            current.repository_url,
            DiagramQuery(mode="dependencies", focus=focus, direction="dependents", depth=10),
        )
        try:
            diagram = self.layout(diagram, DiagramQuery(mode="dependencies"))
        except Exception:
            from smartregression.application.diagrams import DiagramService

            diagram = DiagramService.simple(diagram)
        detected_roots = [
            r for r in python_source_roots([e.path for e in target.tree.entries]) if r
        ]
        clues = collect_unresolved_clues(changed, target.graph.unresolved)
        return CommitImpact(
            repository_url=current.repository_url,
            target=job.commit,
            base=job.base,
            first_parent=bool(info.parents and job.base == info.parents[0]),
            merge_commit=len(info.parents) > 1,
            changes=changes,
            impact=summary,
            evidence=list({p.id: p for p in proofs}.values()),
            diagram=diagram,
            source_roots=detected_roots[:32],
            unresolved_clues=clues,
            limitations=[
                "Ảnh hưởng tiềm năng từ quan hệ sử dụng file; chưa chạy kiểm thử.",
                "Mẫu số dùng tập file phân tích được ở hai phiên bản; file ngoài phạm v"
                "i được đếm riêng.",
            ]
            + (
                ["Chưa đủ dữ liệu để kết luận toàn bộ ảnh hưởng."]
                if summary.coverage.status == "partial"
                else []
            ),
        )

    def architecture(self, owner, project, commit=None):
        self.projects.get(owner, project)
        artifact = self.store.architecture(owner, project, commit=commit)
        if commit:
            if artifact is None:
                raise AuthFailure("architecture_not_found", 404)
            return ArchitectureView(
                artifact=artifact, notice="Đang xem kiến trúc của phiên bản đã lưu."
            )
        try:
            overview = self.projects.repository(owner, project)
        except AuthFailure as cause:
            if artifact is None:
                if cause.code == "repository_metadata_pending":
                    return ArchitectureView(notice="Chưa có thông tin phiên bản từ GitHub.")
                raise
            return ArchitectureView(
                artifact=artifact,
                notice="Chưa kiểm tra được phiên bản mới trên GitHub. Đang mở kiến trúc đã lưu.",
            )
        sha = overview.commits[0].sha if overview.commits else None
        return ArchitectureView(
            artifact=artifact,
            current_commit=sha,
            default_branch=overview.default_branch,
            update_available=bool(artifact and sha != artifact.commit),
            active_job=self.store.latest_job(owner, project, sha),
        )

    def preview(self, owner, project, commit):
        self.projects.get(owner, project)
        records = self.store.files(owner, project, commit)
        if not records:
            raise AuthFailure("snapshot_not_ready", 409)
        preview = preview_sources(commit, records)
        preview.provider = getattr(self.ai, "provider_label", "AI")
        if getattr(self.ai, "identity", ""):
            preview.context_hash = hashlib.sha256(
                (preview.context_hash + ":" + self.ai.identity).encode()
            ).hexdigest()
        return preview

    def generate(self, owner, project, body):
        if not body.allow_metadata_egress:
            raise AuthFailure("metadata_egress_consent_required", 422)
        if not body.allow_excerpt_egress:
            raise AuthFailure("excerpt_egress_consent_required", 422)
        preview = self.preview(owner, project, body.commit)
        if preview.context_hash != body.context_hash:
            raise AuthFailure("architecture_context_changed", 409)
        if not preview.excerpts:
            raise AuthFailure("no_evidence", 422)
        current = self.projects.get(owner, project)
        with self.source_factory(current.repository_url) as source:
            tree = source.tree(body.commit)
        doc_config = self.ensure_architecture_sources(owner, project, preview, tree)
        request = SimpleNamespace(action="architecture", idempotency_key=body.idempotency_key)
        scope = {
            "key": "architecture:" + body.commit,
            "hash": preview.context_hash,
            "commit": body.commit,
            "config": doc_config,
            "provenance": {
                "commit": body.commit,
                "context_hash": preview.context_hash,
                "excerpt_ranges": [e.evidence.model_dump(mode="json") for e in preview.excerpts],
                "provider_identity": getattr(self.ai, "identity", ""),
            },
        }
        return self.ai.store.reserve(
            owner,
            project,
            None,
            request,
            hashlib.sha256(json.dumps([preview.context_hash, body.commit]).encode()).hexdigest(),
            scope=scope,
        )

    def execute_architecture(self, owner, project, identity, batch, campaign, commit):
        from smartregression.contracts.repository import NarrativeResult

        if not self.ai.store.start(owner, identity):
            return
        try:
            current = self.projects.get(owner, project)
            job = self.ai.store.scoped_get(owner, project, identity)
            records = self.store.files(owner, project, commit)
            excerpts = []
            for value in job.provenance.get("excerpt_ranges", []):
                proof = GraphEvidence.model_validate(value)
                raw = records[proof.path]["source"]
                text = "\n".join(raw.splitlines()[proof.line_start - 1 : proof.line_end])
                excerpts.append(ArchitectureExcerpt(evidence=proof, content=text))
            digest = hashlib.sha256(
                json.dumps(
                    [e.model_dump(mode="json") for e in excerpts],
                    sort_keys=True,
                    ensure_ascii=False,
                ).encode()
            ).hexdigest()
            provider_identity = getattr(self.ai, "identity", "")
            if job.provenance.get("provider_identity", "") != provider_identity:
                raise ValueError("provider_changed")
            if provider_identity:
                digest = hashlib.sha256((digest + ":" + provider_identity).encode()).hexdigest()
            preview = ArchitecturePreview(
                commit=commit,
                context_hash=digest,
                excerpts=excerpts,
                bytes=sum(len(e.content.encode()) for e in excerpts),
                limitations=[],
            )
            if job.context_hash != preview.context_hash:
                raise ValueError("context_changed")
            meaning, receipt = self.generator(preview, identity, batch, campaign)
            if meaning is not None:
                artifact = artifact_for(
                    current.repository_url,
                    preview,
                    meaning,
                    self.layout,
                    model=receipt.model,
                    usage=receipt.usage.model_dump(mode="json") if receipt.usage else None,
                )
                self.store.save_architecture(owner, project, artifact)
        except Exception:
            receipt = NarrativeResult(status="failed", error_code="provider_invalid_output")
        self.ai.store.finish(owner, identity, receipt)

    def ensure_architecture_sources(self, owner, project, preview, tree):
        config = hashlib.sha256(
            ("architecture-evidence/1:" + preview.context_hash).encode()
        ).hexdigest()
        if self.explorer.store.load(owner, project, preview.commit, config):
            return config
        records = self.store.files(owner, project, preview.commit)
        sources = {e.evidence.path: records[e.evidence.path]["source"] for e in preview.excerpts}
        graph = build_graph(
            "github-"
            + hashlib.sha256(
                tree.repository_url.removeprefix("https://github.com/").lower().encode()
            ).hexdigest(),
            preview.commit,
            sources,
            self.parse_javascript,
            file_relations_only=True,
        )
        graph = graph.model_copy(update={"config_digest": config})
        self.explorer.store.save(
            owner, project, ExplorerSnapshot(tree=tree, graph=graph, excluded_paths=[]), sources
        )
        return config

    def publish_overview(self, owner, project, commit, tree):
        records = self.store.files(owner, project, commit)
        preview = preview_sources(commit, records)
        if not preview.excerpts:
            return
        self.ensure_architecture_sources(owner, project, preview, tree)
        artifact = artifact_for(tree.repository_url, preview, static_meaning(preview), self.layout)
        self.store.save_architecture(owner, project, artifact)

    def source(self, owner, project, commit, path, start, end):
        self.projects.get(owner, project)
        from smartregression.core.git.snapshots import validate_snapshot_paths

        try:
            validate_snapshot_paths([path])
        except ValueError:
            raise AuthFailure("invalid_source_path", 422) from None
        if not 1 <= start <= end or end - start >= 200:
            raise AuthFailure("source_range_limit", 422)
        record = self.store.files(owner, project, commit).get(path)
        if not record or record.get("source") is None:
            raise AuthFailure("source_not_available", 404)
        lines = record["source"].splitlines()
        if start > len(lines):
            raise AuthFailure("source_range_invalid", 422)
        content = "\n".join(lines[start - 1 : end])
        if len(content.encode()) > 20000 or contains_recognized_secret(content):
            raise AuthFailure("source_not_available", 403)
        return SourceRange(
            commit=commit,
            path=path,
            line_start=start,
            line_end=min(end, len(lines)),
            content=content,
        )
