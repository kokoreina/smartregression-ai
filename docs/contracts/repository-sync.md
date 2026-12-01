# Repository metadata synchronization

Public product APIs are session, verified-account and project-owner protected.
Authorization happens before the shared public cache is read. Missing and foreign
projects return the same `404`. Archived projects can read saved results but cannot
request a metadata check or source job.

## Three independent actions

1. **Check version**: fetch the repository's actual default branch and at most ten
   recent commits, including real parent SHAs. This never acquires source, creates
   analysis jobs, or invokes AI.
2. **Read latest version**: explicitly create/resume an existing owner-scoped source
   job, pinned to the SHA shown to the user. The original project indexing flow is
   retained; subsequent head changes only notify.
3. **Update AI architecture**: retain the separate context preview, metadata/excerpt
   consent, quota and immutable artifact flow. Checking metadata grants no consent.

Only the default branch is followed. A push to another branch does not update the
default-branch list until it is merged, or that branch becomes the default. Local
unpublished commits are not visible to GitHub synchronization.

## API

Prefix: `/api/v1/projects/{project_id}`. Pydantic models in
`contracts/repository_sync.py` are exported through the normal OpenAPI/TS generator.

| Method/path | Behavior |
| --- | --- |
| `GET /repository-sync` | Cache, timestamps, latest check, coarse credential/rate/worker health, and the requesting owner's source-read status. No upstream HTTP. |
| `POST /repository-sync/check` | Requires valid Origin and CSRF. Coalesces checks by public repository; `202` when queued/running, `200` for a recent terminal check. API background execution supports manual checks without a polling worker. |
| `GET /repository` | Cached `RepositoryOverview`, including default branch and up to ten commits. Cold cache: `409 repository_metadata_pending`. |
| `GET /architecture?commit={full_sha}` | Read a saved historical artifact, `404` if absent. Without the parameter, show the last saved artifact and current metadata separately. |

`cache_status` is `empty`, `fresh` (last successful check under five minutes old),
or `stale`. `last_checked_at` includes failures; `last_success_at` changes only on a
successful check. `prepared_commit` and `read_job` are owner/project scoped and
never stored in the shared cache. Job status remains independent of cache freshness.

The frontend polls this local status endpoint every 60 seconds, every three seconds
while a check/source job runs, and on focus. Hidden tabs pause interval reads. It
shares the same metadata state across project tabs. An explicitly selected source
SHA is not silently replaced after a metadata refresh.

## Persistence and concurrency

Migrations `20261201_21` and `20261201_22` add three tables and an explicit FK update
restriction. They do not modify canonical research reports, snapshots or the AI ledger.

| Table | Stored data |
| --- | --- |
| `web_repository_metadata` | Normalized public repository URL, allowlisted conditional metadata, SHA-256 payload digest, freshness/schedule/error. |
| `web_repository_sync_checks` | Durable UUID queue, manual/automatic flag, 90-second renewable worker lease, status and bounded errors. |
| `web_github_rate_limits` | Hashed internal credential bucket, observed quota/reset/backoff, credential health and worker heartbeat. No credential values. |

PostgreSQL advisory locks serialize admissions and budget reservations across
processes: one active metadata check per repository, at most two running checks.
Expired leases are fenced; late workers cannot publish. Queued automatic work for
repositories with no active verified owner is retired. Automatic scheduling picks
oldest-due repositories and excludes queued/running ones. No SQL transaction is held
open across an HTTP call.

Automatic checks are due after 600 seconds plus deterministic 0–60 second jitter.
Manual requests reuse an active/recent check for 60 seconds. These are separate from
the five-minute freshness label. Checks have a 60-second total acquisition deadline,
bounded responses and no automatic HTTP retries. Worker heartbeat expires after 120
seconds. Queue delay, downtime and GitHub failures can extend update latency.

## GitHub budget and error semantics

Requests use conditional ETags; unchanged resources use `304`. Default-branch changes
invalidate the previous commit-list validator. Headers and budget reservations are
shared by all product acquisition services using the same credential bucket. Late
responses cannot increase remaining quota in the same window or shorten cooldown.
Automatic polling stops at ten remaining requests. Anonymous mode supports manual
checks but does not enable periodic polling.

`401` from GitHub becomes `github_authentication_failed` / product `503`, **never a
browser-session `401`**. The same credential stays disabled until configuration is
changed. Permission `403` differs from primary/secondary rate-limit `403` or `429`.
Rate responses honor Retry-After/reset and persist backoff; the client receives a
bounded `Retry-After`. Errors never echo upstream bodies, tokens, SQL or stack traces.
Failures preserve last-good metadata and all saved artifacts.

## Security and retention

The backend credential is loaded only from private runtime configuration and sent
only to `api.github.com`. Source/codeload hosts do not receive Authorization. Inputs
remain public-GitHub-only, redirects are rejected, and source acquisition separately
verifies public visibility. No token is written to the browser, project records,
generated contracts or shared logs.

The operator cache-retention command prunes terminal metadata-check history after
30 days and unreferenced metadata after 90 days; active projects and business
reports/notes/architectures remain. Its legacy result fields are unchanged; they do
not enumerate metadata rows deleted. Runtime DB roles have no schema/DDL privilege.

The existing signed, delivery-deduplicated webhook can mark matching default-branch
metadata due. It does not directly index source or invoke AI. Public webhook delivery
requires HTTPS deployment and GitHub configuration and is not claimed as tested by
local polling acceptance. The optional legacy source-analysis watcher is separate.
