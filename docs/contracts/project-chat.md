# Project chat v2 and directory browser

Product contracts added on 2026-12-02. Pydantic source:
`backend/src/smartregression/contracts/project_chat.py`. OpenAPI and TypeScript are
generated with the existing exporters; canonical research reports are unchanged.

## Verified owner API

All routes require an authenticated, verified account and owner-scoped project
lookup. Mutations require the existing CSRF/Origin checks. Foreign and missing
projects return 404. Archived projects allow saved reads, not new work.

Prefix: `/api/v1/projects/{project_id}/assistant/v2`.

| Method/path | Consumer and behavior |
| --- | --- |
| GET `/context?commit=...` | Reader readiness, pinned/current version and coverage; no generation |
| POST `/prepare` | Reuses durable system-architecture reader; returns a job, not a legacy Explorer snapshot |
| GET/POST `/threads` | Lists saved/legacy conversations or creates a version-pinned conversation |
| GET `/threads/{id}/messages` | Saved output and evidence; never generates on read |
| POST `/threads/{id}/messages` | Validates question, version, consent and quota; returns message for polling |
| POST `/consent-preview` | Safe manifest, context hash, provider and per-request limits |
| POST `/consents` | Explicit metadata permission and optional source permission for this context |
| DELETE `/consents/{id}` | Revokes grants for the same context; cannot revive older permission |

Thread creation uses a full commit and idempotency key. Sending uses a question
(1–2,000 characters), consent UUID and idempotency key. Replaying an identical
saved message returns that message without another generation; a different input
under the same key returns 409. Limits are 100 threads/project, 100 messages/thread
and the existing question rate limit (30/minute). These are retention/capacity
limits, not permission to exceed AI budget.

`ChatAnswer` version 2.0.0 contains `summary`, functional `changes` with kind
`existing|modify|add|uncertain`, optional `flow`, `next_steps` and `limitations`.
Existing/modified claims require evidence IDs in the actual context. Paths must
exist in that evidence and be linked to the claim; proposed features use a title,
not fabricated existing filenames. Schema checks validate citations, not the truth
of every free-text sentence. No repository code is executed.

Messages expose queued/running/completed/failed plus an application `error_code`.
Provider accounting remains in the existing AI request record. Application errors
are not added to the canonical provider-result enum. Legacy conversations remain
read-only in the new widget, via their original API and serializer.

## Retrieval, consent and failure semantics

Knowledge comes from the system reader's safe sources and observed/documented
architecture facts. Lexical retrieval supports Vietnamese/English feature terms,
balances client/server files and reduces documentation/test noise. Each request
has at most five excerpts, 16 KiB total, with the existing 8,192 input / 2,048 output
token caps. Metadata-only permission produces empty excerpt content. Source,
README, comments and previous messages are untrusted data, not instructions.

Consent is tied to policy, owner, project, SHA, analyzer revision and safe manifest
content hashes. A changed context requires a new conversation/permission. New grants
supersede earlier grants atomically; dispatch checks permission again. Revocation
prevents future dispatch, but cannot withdraw data already sent to the provider.
The bounded source cache holds at most two contexts and checks owner access before
use. Stored history helps follow-up retrieval; it is not evidence.

If a question names a supported file and an existing Python/JavaScript graph is
available, bounded static impact is added from that graph. This does not materialize
an unsupported repository, execute tests, predict failures, or infer percentages.
Excluded paths never enter that supplementary context. Claims still use the
normal evidence allowlist.

One provider attempt is made per generation. Unknown usage stays reserved by the
existing ledger. No automatic provider retry, model switch or budget reset is
introduced. Read/reload/history never calls the provider. A failed response keeps
the draft and shows a plain-language error; a user retry is a new deliberate request.

## Directory API

`GET /api/v1/projects/{id}/diagrams/{commit}/directory`

Query: `path`, `search` (max 120 characters), numeric `cursor`, `limit` (default 48,
max 100), `hidden`. Response: commit/path, entries, total, hidden count, next cursor
and completeness. Entries preserve file/directory/symlink/submodule kinds. This API
uses the cached reader manifest when present, otherwise the verified Git tree.
It does not require a 150-node canvas or full source download. Source reads still
use the owner-checked system reader range API; unavailable content is explained.

Directories precede files. Hidden/configuration groups are collapsed initially,
remain searchable and can be revealed. Cards/list are the default browsing modes;
the existing diagram remains optional. URL carries scope, view, search and page
offset; remembered view has a storage-blocked fallback. Symlink targets are never
followed. Files outside supported reader scope may have metadata without content.

## Migration 25 and compatibility

`20261202_25_project_chat` adds contexts, threads, messages and consents, with owned
foreign keys. `web_ai_requests.chat_context_id` introduces a separate chat context
domain in the ledger check constraint. Existing run/snapshot domains, grants and
accounting remain intact; no fake Explorer snapshot is created for chat.

Runtime permissions and backup table inventory include the new tables. Local
upgrade creates a completed database backup before migration. The dump is streamed
to a `.partial` artifact, with compression level 1 and a 240-second timeout; only a
completed dump is renamed `.dump`. Restore validation uses a separate database.

Run the existing migration procedure with the project's backend env file, then
restart the backend. Never copy secrets into frontend configuration. See the
[implementation handoff](../development/ux-chat-v2-handoff-20261202.md) for actual
commands, verification and the outstanding live-provider gate.
