# Repository experience upgrade — implementation checkpoint

User approved all eight implementation packages on 2026-12-01. Worktree:
`var/main-latest-20261121`, branch `feat/chatbot-support-20261121`, HEAD
`a0acdcd4eded3f19cb7fc796fbebd23092192325`. Pre-existing local work was copied
to ignored `var/ux-upgrade/baseline/files`; hashes and binary tracked diff are
beside that backup. No reset, publication or public deployment is authorized.

## Baseline and design decisions

- ABC is `tradermonty/claude-trading-skills` at
  `7dbb808417af25a379027cb43231418effe8f4cd`: 3,203 tree entries, 2,666 files,
  40,318,464 bytes; 1,175 Python files plus a symlink and oversized binaries.
  Reproduced `unsupported_snapshot_entry`; archive reading also exceeded20MB.
- Keep Git metadata separate from selected source acquisition. Links are not
  dereferenced; input skills are data and must never become agent instructions.
- Approved blue action `#2563EB`, dark sidebar `#0F172A`, light background
  `#F8FAFC`, system fonts, 16px body,44px main controls, reduced-motion support.
- UI/UX Pro Max MIT source cloned under project `external`, pinned to
  `8dcc92c1970fa40d204dcdcce42bda9862371501`; only its ui-ux-pro-max skill installed
  in this checkout's `.agents/skills`. Existing skills preserved. Search suggested
  useful dashboard/color principles but an unsuitable Enterprise Gateway landing
  pattern; marketing/navigation recommendations are explicitly rejected.
- Architecture is a source-backed role/interaction overview, independent of the
  visible commit picker. Changes default to the selected commit's actual first
  parent. Source analysis supports Python and literal JavaScript, not TS/JSX.

## Wireframes and vocabulary

Desktop: dark navigation | project header + project navigation | mode content.
Architecture: introduction + version/update status → readable role diagram →
selected role/evidence panel → separate AI data preview and consent.
Structure: recent-version dropdown + search → folders/tree + file details.
Changes: recent-version dropdown + compare-to-parent → changed file list + impact
diagram + explanation. Advanced comparison is collapsed. Mobile uses content tabs
and a non-graph list alternative. Queued/read/parse/summarize states use measured
file counts; failure retains valid previous data and offers a concrete next step.

Snapshot→dữ liệu phiên bản; base/target→phiên bản trước/cần kiểm tra;
imports→file này sử dụng; dependents→file sử dụng nó; focus→chỉ xem phần đã chọn;
depth→số bước liên quan; graph→sơ đồ quan hệ; partial→chưa phân tích hết dự án.
Technical identifiers and source text are not translated or modified.

## Checkpoints for the eight packages

1. **Baseline/design**: preserved pre-existing tracked/untracked files; pinned MIT
   skill, project-only installation, approved tokens/system fonts, product wireframes
   and vocabulary. Source/design: `.agents/skills/ui-ux-pro-max` and
   `design-system/smartregression/MASTER.md`.
2. **Acquisition/jobs**: metadata tree independent of selected source; verified Git
   blobs, bounded ZIP/selective fallback, batch/file checkpoints, shared PostgreSQL
   admission and leases, explicit resume/Retry-After. Migration20 applied only after
   local backup; runtime grants updated. ABC selected1179 files, analyzed1087 code
   files,0 syntax failures,477 excluded paths; result explicitly partial. Large
   scopes retain file-import relations and disclose omitted symbol-call analysis.
3. **Commit/impact**: shared native select for up to10 commits; actual parent, root
   and merge handling, mode/blob comparison, deleted-base proofs, disjoint candidate
   sets. Real ABC comparison to4575d44819bd9420b2f9462c23e268c233d031c4 found4
   changes and persisted a partial result. Prior transient attempts preserved cache;
   the successful result has no error_code.
4. **Semantic architecture**: separate version2 artifact, conservative classification,
   source/documented basis, bounded preview/two consents, exact approved-range
   reconstruction, schema/citation/content validation and existing quota/ledger.
   Static overview can be published from early checkpoints. A context-derived
   evidence snapshot avoids requiring the entire code graph for proof reads.
5. **Diagrams**: Archify role adapter, interaction labels, source panel, walkthrough,
   keyboard relation list and direct/indirect line styles. Structure remains a file
   explorer; changes start from changed files. JSON2/SVG/PNG/print preserve provenance.
   Legacy module artifacts stay explicit; advanced code/calls/notes remain accessible.
6. **Application UX**: five project sections, assistant header action, activity from
   Settings; new project opens Architecture. Blue/light/dark tokens across auth,
   account, projects, history, dashboard/reports, scenarios and assistant. Saved
   position preserves mode; advanced comparison clears obsolete pair/job on exit.
   Reduced motion disables unnecessary transitions. Native Chrome zoom200 verified
   (DPR2, outer1440/inner709, no document overflow), not CSS zoom.
7. **Integration/security**: generated OpenAPI/TypeScript, owner-first nested reads,
   production-mode legacy isolation, immutable artifacts and retained evidence.
   No source execution, arbitrary URL/tool access, model HTML or automatic retry.
   Secret scan of933 tracked/nonignored files found no credential-pattern matches;
   this is a pattern scan, not a guarantee against every secret or prompt injection.
8. **Acceptance/handoff**: actual checks below. Gmail remains supported by the user's
   earlier successful confirmation; this upgrade uses a separate SMTP test inbox.
   Live Gemini architecture is still pending503. No full-Sprint3 completion claim.

## Recorded verification

- Full backend unit suite:1052 passed, portable Git required on PATH. Three later
  classification cases plus provider/jobs regression:20 focused checks passed.
- Remaining backend integration:168 passed,1 POSIX FIFO case skipped on Windows.
- Full PostgreSQL harness:202 passed,4 inventory/CLI persistence gates skipped and
  explicitly reported; migration fresh/populated upgrade, backup/restore and artifact
  integrity checks passed. Evidence:
  `var/storage-verification-8e37e8b5717344edbdd484996d9ae123/evidence.json`.
- Additional real-PG lease/retention checks:8 passed,199 deselected, including live
  second-worker lease preservation and expired-worker recovery. Full recovery harness
  also passed: `var/storage-verification-06cec39e49a04298829f7b12842b5a67/evidence.json`.
  Fixed Docker Desktop's delayed port binding in the harness; ownership stays exact.
- Browser regression covered96 original cases. Failures led to a real saved-mode
  fix, updated approved theme assertions and isolated Chrome teardown repair. Follow-up
  suites passed the affected cases; the repository upgrade suite has12 passing cases,
  including native zoom, interrupted resume, archived protection, AI failure, consent,
  SHA mismatch, responsive layouts and keyboard relationship evidence. One subsequent
  advanced-comparison reload case is recorded separately. See final command logs.
- Two fresh browser rehearsals used real FastAPI/PostgreSQL/session/CSRF/SMTP, project
  creation through UI, fake GitHub and an explicitly synthetic architecture provider.
  Both passed with no page errors; JSON/SVG/PNG/PDF, cache replay, parent comparison
  and cross-owner404 were checked. `var/ux-upgrade/integrated/results.json`.
- Ruff lint/format, exporter check, frontend contracts/consumer checks, ESLint,
  TypeScript and production build run locally. Main bundle is about894KB before
  gzip (~260KB gzip); Vite's chunk-size advisory remains disclosed.
- Docker backend build and Linux Archify rendering succeeded (no network inside smoke).
- Synthetic150-file/149-import chain:150 canvas nodes,149 edges,0.374s parser with
  tracemalloc,4.499s layout;2,955,627 Python traced peak bytes. Node/OS/browser memory
  is excluded. Windows AMD64/Python3.14.3. `var/ux-upgrade/benchmark.json`.
- Existing actual public Python smoke: sqlparse at
  be3b7a68d07af5a22b49765e26d2541be640999f,106 tree entries/36 code files,
 6.957s acquisition+parse; `var/diagrams-live/result.json`. This is static, no AI.

## External gate and limits

Two distinct architecture contexts received provider_unavailable; the latest upstream
response was ServerError HTTP503. Model metadata lookup succeeded, so this is not
recorded as an authentication failure. No automatic retry/model switch, budget reset
or release of unknown-cost reservations. `var/ux-upgrade/live-architecture.json`.
No live success is claimed. Saved architecture/static evidence remain usable.

Only Python/literal JavaScript dependencies are supported. TS/JSX/dynamic dispatch
remain outside code-impact coverage. Evidence supports source/documentation claims;
static fallback cards do not pretend to prove a runtime workflow. Graph bounds may
produce partial results. Recovery after process death waits up to180seconds for
lease expiry, preserving other workers' live tasks. No public staging/deployment,
commit/push/merge or independent acceptance review was performed.

## Running and review

Worktree/branch/HEAD above remain unchanged. Product backend on127.0.0.1:8000,
Vite on127.0.0.1:5173, owned PostgreSQL persistent. Private configuration stays in
ignored `var/auth/web.env`; do not copy its contents into issues or logs. Product
mode is SMARTREGRESSION_WEB_MODE=product. Never run the SMTP/test grant fixture as
production. Stop test server with its protected loopback stop endpoint; it removes
only its own disposable DB/role. Normal services use separate configuration.

Review groups: backend/contracts/storage (migration20, acquisition, semantic AI,
leases and safety); frontend/tests/docs (three product modes, tokens, copy, exports,
acceptance fixtures). Do not treat pre-existing chatbot/project changes as newly
written by this upgrade. Baseline manifest is the source for that distinction.
API/setup details: `docs/contracts/repository-experience.md`.

Next live step when the existing provider is available: explicit fresh preview and
consent, one bounded architecture generation, validate toolkit/workflow explanation
and reopen the saved artifact without another call. No human action is required for
the completed local tests; the upstream503 gate remains pending.

Final verification addendum: all12 repository-upgrade browser cases passed; the
additional advanced-comparison/reload case passed separately. The remaining dark
Explorer case passed after reduced-motion transitions were fully disabled. Final
frontend lint/typecheck/build and exporter/contracts checks passed. Full unit suite
1052 plus20 final semantic/provider/job checks,168 integration and202 full-PG
checks remain the recorded evidence; do not count deselected/skipped cases as passes.

Final runtime limitation: the automatic approval layer rejected the combined test
fixture cleanup/final backend restart command, reporting only `blocked by policy`.
The command did not execute. Existing product backend8000 and Vite5173 remain up;
the separate synthetic test server8150 remains loopback-only. The last static
classification-priority adjustment is on disk, tested and included in the rebuilt
Docker image, but requires the normal backend to be restarted to load it. No further
process termination was attempted after rejection. The Codex browser open request
for5173 was queued by the desktop app.
