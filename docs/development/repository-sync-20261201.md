# GitHub synchronization — local implementation checkpoint

Worktree: `D:\smart-regression-ai\var\main-latest-20261121`.
Baseline: branch `feat/chatbot-support-20261121`, HEAD
`a0acdcd4eded3f19cb7fc796fbebd23092192325`. Existing UX, diagrams and chatbot edits
were preserved. The ignored baseline under `var/repo-sync-20261201/baseline` records
932 tracked/nonignored files, hashes and the starting tracked diff. No Git publish
action belongs to this change.

## Delivered behavior

Automatic metadata checks notify about the default branch's latest commit. The
user separately selects **Đọc phiên bản mới** to read code and separately consents
before AI generation. Cached metadata is shared for public repositories; saved
source, reports, source progress and architecture remain owner scoped and SHA pinned.
Historical architecture links use `artifact_commit` in the UI and `commit` in the
architecture API. Existing canonical report versions remain intact.

See the [API/storage contract](../contracts/repository-sync.md) for precise TTL,
cooldown, worker leases, rate limits, privacy and retention semantics.

## Configuration and operation

Set these only in the ignored backend environment file used by your checkout:

```dotenv
SMARTREGRESSION_GITHUB_TOKEN=<backend-only credential>
SMARTREGRESSION_REPOSITORY_SYNC_ENABLED=1
```

Never paste the credential into chat, frontend configuration or Git. Prefer a
dedicated expiring credential with the least public-read permissions available.
This machine reused an existing authorized GitHub CLI credential, validated it and
privately added the missing backend setting. Its underlying scopes were not changed
or asserted to be restricted. Changing a credential requires restarting the backend
and metadata worker so both use the same new rate bucket.

Apply migrations as an operator, with backup, using the existing owned-local helper:

```powershell
$env:PYTHONPATH = '.;backend/src'
$env:SMARTREGRESSION_WEB_ENV_FILE = (Resolve-Path 'var/auth/web.env').Path
.\.venv\Scripts\python.exe scripts/auth/migrate_local.py
```

This workspace uses the shared Python executable at
`D:\smart-regression-ai\.venv\Scripts\python.exe`; adjust the executable when your
checkout does not have its own virtual environment. Migrations 21 and 22 were applied
to the labelled development database with private backup and runtime grants. Migration
21 was retained after application; 22 adds the repository-wide explicit FK invariant.
The runtime role is not used for migrations or retention.

Keep this **metadata-only worker** running beside the existing backend:

```powershell
$env:PYTHONPATH = '.;backend/src'
$env:SMARTREGRESSION_WEB_ENV_FILE = (Resolve-Path 'var/auth/web.env').Path
.\.venv\Scripts\python.exe -m smartregression.workers.repository_sync
```

`--once` runs one scheduling/processing iteration for an operator check. Ctrl+C stops
the worker. It does not start or replace `scripts/assistant/worker.py`, which performs
the older optional source-analysis watch. Starting both enables two different
behaviors; this feature requires only the metadata worker. Docker Compose has a
separate `repository-sync` service using the runtime environment and least-privilege
runtime role, with no published port. Backend/migration/worker images must be rebuilt
together when changing this code.

Credential diagnostics print only health/quota data:

```powershell
.\.venv\Scripts\python.exe -m smartregression.workers.github_diagnostics
```

Look for the heartbeat warning in the project banner if automatic checking stalls.
A stopped worker does not prevent manual checks or reading saved data. Polling is
eventual: the machine, database and worker must remain available; no promise of
immediate updates or guaranteed availability is made. Localhost is not a public
webhook destination. A non-default-branch push appears after merging into the
tracked default branch.

## Verification and evidence

Evidence lives under ignored `var/repo-sync-20261201` and is summarized below; test
fixtures are labelled, and no real AI call is needed for metadata acceptance.

- Full backend unit suite after hardening: **1,076 passed** (`unit-hardened.log`).
- Final PostgreSQL harness through migration 22: **213 passed, 4 skipped**, plus populated
  migration and backup/restore checks, in
  `var/storage-verification-fdf5490f9c554547b343e5a3ff578461/evidence.json`.
  Skips are the separate real inventory/CLI persistence gates, not sync tests.
- Sync + upgraded Explorer browser suites: **19 passed** (`browser-rerun.log`).
- Existing workspace, project management, assistant, chatbot, themes and diagram
  browser regression: **66 passed** (`browser-regression.log`). Together, 85 browser
  cases passed against explicit HTTP fixtures; they are separate from live GitHub.
- Two integrated rehearsals: **passed**, zero page errors
  (`integrated/result.json`, `integrated/rehearsal-1.png`, `rehearsal-2.png`). These
  use actual browser/session/PostgreSQL/SMTP with synthetic GitHub. They verify
  background metadata updates, no automatic source/AI, explicit source read,
  saved/historical SHA identity, duplicate manual checks, CSRF and owner isolation.
- Live public GitHub acceptance (`live-github.json`): `andialbrecht/sqlparse`, actual
  default branch `master`, ten commits, initial responses `[200,200]`, conditional
  refresh `[304,304]`, five cached reads and duplicate request with **zero HTTP**, and
  **zero source jobs/AI requests**. Observed SHA:
  `7d5bbe37a381913c2e86c135833ce4329c642cd0`.
- Frontend production build passed (`build-final.log`), with the existing large
  bundle warning. No dependency or lockfile change was needed.
- Ruff check/format for `backend scripts migrations deploy`, exporter `--check`,
  frontend contracts checks, lint, typecheck and `git diff --check` passed. The
  frontend contract command also passed its 88 report, 11 report-rendering, 60
  repository-consumer and 20 auth checks. These rendering tests are not counted as
  browser acceptance. An exploratory Ruff command over `.` also included the
  pinned third-party skill sources and reported their upstream style differences;
  those sources were preserved rather than reformatted.
- Docker backend image build and a network-disabled, read-only Linux smoke passed
  (`docker-build.log`, `docker-linux-smoke.log`): worker/schema imports and actual
  OpenAPI sync routes are available. This does not claim a full HTTPS Compose
  deployment was exercised during this task. An initial smoke assertion inspected
  lazy router objects instead of OpenAPI paths; the corrected check passed.
- Final local scan covered **954** tracked/nonignored files plus built frontend JS:
  **zero matches** for configured secrets and **zero missing baseline files**
  (`final-audit.json`). It is a bounded configured-value scan and self-review, not an
  independent security audit or proof that every possible secret can be detected.

Two disposable PostgreSQL startup attempts failed readiness; no tests ran in those
attempts and their owned fixtures were removed. Their cause was not established;
Docker load coincided with the first failure. Evidence remains in
`var/storage-verification-22f5d80935a3423c97a66e439d99968d/evidence.json` and
`var/storage-verification-62ee141495ca4a809566edbcf26dc95d/evidence.json`. Bounded
readiness categories were added to the harness. The subsequent focused run passed
all ten sync tests with migration/restart/restore checks, and the final full run
above also passed. No readiness requirement was weakened.

## Runtime left running

Frontend: `http://127.0.0.1:5173`; backend: `http://127.0.0.1:8000`; existing labelled
PostgreSQL and the dedicated metadata worker remain running. `services.json` under
the evidence directory records this checkout's launcher PIDs. Final runtime probe
(`runtime-status.json`) found a configured token, automatic checks enabled, live
worker heartbeat, fresh metadata, the actual `master` branch and ten commits.
`/health` returned `ok`; capabilities reported `local_demo=false`. The isolated
E2E server was stopped and its own database/role disposed; the development DB was
preserved. The backend and worker were reloaded after verifying their exact process
identity and no active source/run/AI work. A combined restart command was rejected
by automatic review; separately verified stop/start operations succeeded.

## Scope and handoff

Primary changes: GitHub metadata/error adapter, repository-sync contract/service/store,
migrations 21/22, sync routes and worker, composition/project cache integration,
retention and grants, shared React sync state/banner, historical architecture links,
test harnesses and generated OpenAPI/TypeScript.

Public HTTPS webhook delivery remains pending; polling works locally. This change
does not prove the earlier entire Sprint 3 backlog complete or provide independent
review/sign-off. No AI quota was reset, no live generation was initiated, and no
repository input was executed. Codex assisted implementation, tests and this handoff;
the project team remains responsible for understanding and reviewing the changes.
