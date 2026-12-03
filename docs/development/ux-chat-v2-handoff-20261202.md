# UX, directory and project chat v2 — 2026-12-02

## Scope and baseline

Checkout: `D:\smart-regression-ai\var\main-latest-20261121`.
Branch: `codex/local-product-upgrade-20261201`.
Baseline: `3c0ff0e1ef7744e3be22fa447c800192c50798f6`, initially clean.
PR 72 was already merged before this local task. This change is not committed,
pushed, merged or deployed. It does not declare all of Sprint 3 accepted.

The approved scope is simpler Vietnamese across main product flows, a usable
folder browser, and a wide, project-grounded assistant. React/FastAPI/PostgreSQL,
Gemini configuration, canonical reports and native Archify are retained. No new
provider, framework, source execution or ledger reset was introduced.

## Product decisions and actual changes

- Main actions describe user outcomes. Technical provenance/error IDs remain in
  expandable detail where useful. Provider identity appears in the data-permission
  disclosure, not as a requirement to understand the normal workflow.
- Structure opens folder/file cards, with breadcrumb, search, hidden groups and
  48-item pages. A list and the existing branch diagram remain available. Scope,
  view, search and offset survive URL reload. This is not a full-graph claim.
- Desktop chat defaults to half the screen (optional width 40–65%). Narrow screens
  and fullscreen use a modal with background inert/focus handling. Normal controls
  are project selection, conversation, input and Send. History, new conversation
  and privacy are secondary menu actions.
- The two separate project-question/change buttons are removed from the main
  project flow. Code scenarios, A/B and change tracking remain in advanced tools.
- Answers separate observed features, changes, additions and unknowns. They can
  describe proposed flow and practical checks. Filenames/citations are collapsed;
  unsupported claims are not made true merely by JSON/schema validation.
- Each conversation stays attached to its read version. A newer version is offered
  explicitly; stale requests are guarded against overwriting another project.
- Permission is reusable only for the same policy/version/safe manifest. Metadata
  and source are separate. New permission supersedes old permission; revocation
  does not revive an older, broader grant. Pending dispatch checks again.
- Reader/retrieval works on safe architecture sources rather than requiring the
  legacy Python/JavaScript Explorer to parse the whole repository. An already
  available supported graph can supplement a named-file question with static
  relationships, without executing code or pretending unsupported syntax works.

Display copy changes span auth-facing errors, project/version status, architecture,
Explorer, analysis/history, scenarios, reports, dashboard and assistant. The local
copy inventory is `var/ux-chat-v2/copy-inventory.json`; it records display literals,
not renamed backend enums, routes, user content or source identifiers.

## Contracts and persistence

See [project chat and directory API](../contracts/project-chat.md).

Migration `20261202_25_project_chat` adds four owned chat tables and a distinct
ledger chat-context foreign key/check-constraint domain. Existing report/run and
snapshot records keep their meaning. Runtime grants, integration schema expectations
and backup inventory include these tables.

The local database was backed up and upgraded to revision 25. The migration helper
now streams a compressed dump to `.partial`, waits for completion, then renames it;
it does not count a timed-out dump as a valid backup. Storage verification uses
separate fresh/upgraded/restored databases and does not overwrite the user's data.

Important code entrypoints:

- `backend/src/smartregression/application/project_chat.py`
- `backend/src/smartregression/core/project_chat.py`
- `backend/src/smartregression/adapters/storage/project_chat_store.py`
- `backend/src/smartregression/api/routes/project_chat.py`
- `frontend/src/features/assistant/ProjectChat.tsx`
- `frontend/src/features/explorer/diagrams/DirectoryBrowser.tsx`
- `frontend/src/content/presentation.ts`

## Verification record

All logs below are local artifacts under `var/ux-chat-v2`, excluded from Git.
Final counts are recorded after completion; intermediate failures remain available.

| Check | Observed result |
| --- | --- |
| PostgreSQL full harness | 227 passed / 4 skipped; fresh/upgraded/restart/backup/restore harness `passed=true` |
| Backend unit final | 1,116 passed in 113.70s; `unit-final-2.log` |
| Ruff check/format | Passed; 674 files formatted consistently |
| Contract exporter `--check` | Passed |
| Frontend contracts | 88 report validation + 11 report SSR + 60 repository consumer SSR + 20 auth checks passed; `contracts-final-4.log` |
| Frontend lint/build | Full lint passed; final copy files lint passed; typecheck/build passed (`frontend-build-final-4.log`) |
| Browser regression | 104 passed in 6.3m with a confirmed single worker; `browser-regression-single.log`; final copy subset 15 passed (`browser-copy-final.log`) |
| Two actual DB/SMTP browser rehearsals | Both passed; owner isolation passed; `e2e-final.log` and `browser/result.json`; synthetic GitHub/provider clearly labelled |
| Live Gemini | 1 new request; provider unavailable (HTTP 503); quality gate pending |

Intermediate issues fixed include the legacy snapshot-only AI foreign key,
application error codes incorrectly routed through the provider enum, stale schema
inventory assertions, consent supersession, and ambiguous history-button selectors.
An early browser run had obsolete expectations for removed assistant controls;
compatibility tests now cover the shared widget and preserved advanced tools.
No failing assertion was disabled to obtain a green result.

The first final unit run had 1,115 passes and one subprocess import timeout under
load. That case passed in isolation; the subsequent complete run passed 1,116.
The initial final browser run had 102 passes and two Chrome resource failures;
traces recorded `ERR_INSUFFICIENT_RESOURCES`. The npm wrapper did not forward the
worker argument, so the next run was stopped after this was confirmed. Direct
Playwright invocation confirmed one worker and passed all 104. No browser timeout
or backend assertion was relaxed. Build retains the existing >500 KiB bundle
warning; it is not an error and no bundle/performance claim is made.

Final end-to-end artifacts are in `var/ux-chat-v2/browser/`. The current
`result.json` records `passed=true`, both rehearsals and the owner-isolation check.
`failure.json` is intentionally retained from the earlier ambiguous-selector run;
it is not the result of the final run. There were no page errors or unexpected
console/HTTP errors. The eight expected console/HTTP 401 records were anonymous
`/auth/me` checks before login, retained rather than hidden.

Manual image inspection covered `directory-2.png`, `chat-light-1440.png` and
`chat-dark-390.png`: folder cards/breadcrumb/source reader, desktop half-screen chat,
and readable narrow-screen reply sections. Full-page images can include underlying
page content below the physical viewport; the modal is fixed to the viewport.
These are synthetic test accounts/replies and are not live-provider evidence.

Representative commands (PowerShell, this checkout):

```powershell
$env:PYTHONPATH='.;backend/src'
$env:SMARTREGRESSION_WEB_ENV_FILE="$PWD\var\auth\web.env"
$env:TEMP="$PWD\var\architecture-v2\tmp"
$env:TMP=$env:TEMP
$taskGit=(where.exe git | Select-Object -Last 1)
$env:PATH=(Split-Path -Parent $taskGit)+';E:\nodejs;'+$env:PATH
& D:\smart-regression-ai\.venv\Scripts\python.exe -m pytest backend/tests/unit -q -p no:cacheprovider --tb=short --basetemp var/ux-chat-v2/unit-final-2-temp
& D:\smart-regression-ai\.venv\Scripts\python.exe scripts/storage/run_checks.py
& D:\smart-regression-ai\.venv\Scripts\ruff.exe check .
& D:\smart-regression-ai\.venv\Scripts\ruff.exe format --check .
& D:\smart-regression-ai\.venv\Scripts\python.exe scripts/export_contracts.py --check
npm --prefix frontend run contracts:check
npm --prefix frontend run lint
npm --prefix frontend run build
$env:SMARTREGRESSION_TEST_CHROMIUM='C:\Program Files\Google\Chrome\Application\chrome.exe'
$env:TEMP="$PWD\var\architecture-v2\tmp"
$env:TMP=$env:TEMP
& E:\nodejs\node.exe frontend/node_modules/@playwright/test/cli.js test --config frontend/playwright.config.mjs --workers 1
```

Test-only server and browser runner:

```powershell
$env:SMARTREGRESSION_E2E_SYSTEM_ARCHITECTURE='1'
& D:\smart-regression-ai\.venv\Scripts\python.exe scripts/auth/e2e_server.py
# Separate shell with same project-local browser/temp settings:
node frontend/scripts/e2e-project-chat.mjs
# Stop only the disposable test server and let its fixture clean up its own DB:
Invoke-RestMethod -Method Post http://127.0.0.1:8150/__test__/stop -Headers @{'X-Test-Inbox'='synthetic-e2e-only'}
```

The browser runner covers two new accounts via actual SMTP verification/session,
reader preparation, consent, two replies/follow-up, source-link SPA navigation,
fullscreen/Escape, provider failure with draft retention, history/reload without
generation, independent owners, 390/768/1440 layouts and light/dark. The 200% case
uses CDP device metrics (720 CSS pixels / DPR 2 at a 1440-pixel target), not native
Chrome toolbar zoom. Synthetic answers verify plumbing/UI, not live AI quality.

## Live evidence, limits and remaining gate

`scripts/assistant/acceptance_project_chat.py` is read-only unless `--generate` is
explicitly supplied. One authorized new generation was attempted against the public
MathVisionKid project, commit `51cd5870ea7743c7b2f68abc5c4283edd2828842`.
Request ID: `1122f62e-6214-452d-af30-2c1a3695fdad`.
Result: `provider_unavailable` / HTTP 503. The script stopped immediately; no model
switch, ledger reset, grant or automatic retry was performed. Unknown usage remains
reserved. Do not call a mocked reply live acceptance.

The safe reader had 1,523 source files, partial coverage. Retrieval selected actual
student-account/game/UI/controller/auth sources for the VIP/payment question.
Measured under current load: knowledge cold read 16.016s, warm 0.404s, retrieval
6.640s. These are local DB/cache measurements, not a GitHub cold-fetch SLA.
`live-chat.json` and `retrieval-final-2.json` retain filtered evidence locally.

Remaining limitations:

- Live answer quality cannot be accepted until the provider successfully answers.
- Lexical retrieval has bounded excerpts and can miss relevant code; partial reader
  coverage must not be interpreted as complete understanding of every repository.
- Static impact retains the existing Python/JavaScript support boundary. Java/TSX
  can be read for explanations without claiming a proven static dependency graph.
- Prompt filtering, schema/evidence validation and lack of tools are defenses, not
  a guarantee against every prompt-injection or unsupported free-text claim.
- Revocation cannot retract a previously dispatched provider request.
- Source reader may show file metadata while source content is unavailable.
- Public deployment, independent review and unrelated Sprint 3 gates are outside
  this local UX upgrade.

## Local operation and AI assistance

Intended local endpoints are frontend `http://127.0.0.1:5173` and backend
`http://127.0.0.1:8000`. Use the existing project env file; do not print or copy its
values. PostgreSQL remains persistent. Test server 8150 must be stopped after final
acceptance; it is not the product server.

Final service check: frontend and backend both returned HTTP 200; product
capabilities reported `local_demo=false`. Backend was restarted with current code.
The disposable server 8150 shut down cleanly (exit 0), including its fixture-owned
database/role cleanup, and no listener remained on that port. Product FE/BE and
the existing PostgreSQL service were left running.

To start a stopped product backend in this checkout:

```powershell
$env:SMARTREGRESSION_WEB_MODE='product'
$env:SMARTREGRESSION_WEB_ENV_FILE="$PWD\var\auth\web.env"
$env:PYTHONPATH='.;backend/src'
$env:PATH='E:\nodejs;'+$env:PATH
& D:\smart-regression-ai\.venv\Scripts\python.exe -m uvicorn smartregression.api.main:create_app --factory --app-dir backend/src --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
# Frontend in another shell:
npm --prefix frontend run dev -- --port 5173 --strictPort
```

Stop only the corresponding project process (Ctrl+C in its terminal); do not run
global Docker/process cleanup. Starting/stopping local servers is not deployment.

Codex assisted design, implementation, debugging, test execution and this handoff.
Checks and diff inspection in the same session are self-review, not independent
member/mentor acceptance. No approval or authorship percentage is asserted.
