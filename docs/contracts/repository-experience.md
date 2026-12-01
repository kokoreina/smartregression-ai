# Repository experience v2

Additive to the canonical research report and legacy module diagrams. Migration
`20261201_20` follows `20261130_19`. Apply with the migration account; runtime needs
SELECT/INSERT/UPDATE on web_repository_jobs and SELECT/INSERT on
web_repository_files and web_architectures. No credential belongs in this document.

All routes below start `/api/v1/projects/{project_id}`. Verified session and owner
checks precede cache access; cross-owner and missing objects both return404.
Writes require the existing Origin/CSRF boundary. Archived projects remain readable
but cannot index, resume or generate. No repo source or skill is executed.

| Route | Consumer / behaviour |
| --- | --- |
| GET repository | Up to10 recent default-branch commits, full SHA and parents |
| GET repository/commits/{commit} | Resolve actual Git parents for pinned commits |
| POST analysis-jobs |202; operation index or changes; target, optional base, idempotency key |
| GET analysis-jobs | Stable created_at/UUID pagination; default25, max100 |
| GET analysis-jobs/{id} | Measured file progress, phase, error/retry_at and result |
| POST analysis-jobs/{id}/resume |202; retains verified per-file checkpoint, respects Retry-After |
| GET analysis-jobs/{id}/impact | Typed immutable CommitImpact,409 before completion |
| GET architecture | Saved artifact, default-branch freshness and current job |
| GET architecture/source | Owned cached range; SHA/path/start/end, max200 lines/20KB |
| POST architecture/context-preview | Exact excerpts/ranges and context digest |
| POST architecture/generations |202; both consents + matching digest; shared quota/idempotency |
| GET architecture/generations/{id} | Existing AiJob accounting; architecture action only |

For changes, omitted base resolves the selected commit's first parent. Root commit
uses an empty tree; merge commits disclose first-parent comparison. Equal endpoints
are rejected. Tree blob/mode identity detects equal-size changes. Deleted source
uses base evidence. Direct/indirect candidates exclude changed files and each other.
Metrics describe observed file scope, never bug probability or a test result.

## Acquisition, leases and provenance

Separate metadata tree (5000 entries), architecture evidence and supported source.
Selected web profile:2000 Python/literal-JS files,16MB code,1MB per file; up to40
documentation/config files,512KB total. Batches<=250 files/4MB and four downloads.
Symlinks/submodules remain in the tree and are never dereferenced. Excluded files,
binary and packaged skills are not source. Every selective read verifies Git blob
SHA. Small regular-only repos retain the20MB ZIP fast path. Research limits stay
unchanged. Parser/profile revisions must change cache identity when facts change.

Facts are checkpointed per16 completed files and at batch boundaries. A shared
PostgreSQL advisory lock enforces one heavy job/account and two/backend, including
existing runs/AI.180-second leases renew on measured progress. Startup/read recovery
marks expired leases interrupted; starting a second worker preserves live leases.
After a crash, recovery may therefore take up to180seconds. Resume is explicit.
Successful records survive a failed batch; retry timestamps prevent premature resume.
Identical path/blob/profile facts may be reused only within the same owned project.

Large scopes (>250 parsed code files) retain file-import relations and disclose that
symbol calls were not indexed. If graph resolution exceeds its bound, verified
source/tree survive with partial coverage and an explicit unresolved reason. No
empty edge set is a completeness claim. Snapshots referenced by jobs or semantic
architecture are excluded from cache retention. Files/artifacts remain immutable.

## Semantic architecture and egress

ArchitectureArtifact2.0.0 / semantic_architecture is separate from DiagramDocument1
and research reports. Components carry role/type/basis/evidence IDs; relationships
have verbs and evidence. Walkthrough follows supplied semantic connection IDs.
Static overview is conservative: toolkit/library/CLI/docs are not assumed to have
a web stack. Its disconnected evidence cards are not a generated runtime topology.

Preview chooses<=5 files/20KiB; provider independently enforces8192 input and2048
output/thinking tokens. Two consents are mandatory. A changed preview digest returns
409. Workers reconstruct exactly the approved ranges, even if more files arrived.
The evidence snapshot has its own context-derived config. Claims must reference
the submitted evidence and correct basis. Repository instructions are untrusted
data; no tools, continuation, arbitrary URLs, shell, HTML or model coordinates.
Schema/evidence/content validation follows output; React/SVG text is escaped.
These controls reduce prompt-injection exposure; they do not prove perfect immunity.

One generation attempt/request, existing model/price bounds/ledger/quota. Unknown
usage stays reserved. Saved artifacts reopen without generation. AI503/timeout/quota
retains static results and saved architecture. Never equate fake-provider tests with
live provider acceptance. No automatic retries or model/budget escalation.

## UI compatibility and verification

Architecture opens the default branch without a commit picker; updating a saved
diagram is explicit. Structure and Changes share the10-commit select. Legacy
`legacy=module` links preserve historical module artifacts; old SHA is not silently
relabelled as a new semantic result. Research graphs and A/B remain unchanged.
JSON exports wrap the semantic versioned artifact; SVG/PNG/print carry SHA/source.

Setup: use the existing private web.env, migrate with scripts/auth/migrate_local.py,
run product FastAPI on8000 and frontend Vite on5173. Node22 is required for the
pinned Archify renderer; Dockerfile.backend includes it for Linux as well.
Checkpoints/evidence: docs/development/ux-upgrade-20261201.md and ignored
var/ux-upgrade. Disposable end-to-end harness is scripts/auth/e2e_server.py plus
frontend/scripts/e2e-upgrade.mjs; its SMTP/GitHub/fake-provider fixtures must never
be mounted in product composition.
