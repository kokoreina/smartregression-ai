# Project management ? 23 November 2026

Workspace: `D:/smart-regression-ai/var/main-latest-20261121`, branch
`feat/chatbot-support-20261121`, HEAD `a0acdcd`. Existing chatbot changes remain
local and preserved. No commit/push or changes to other checkouts.

## Behavior and decisions

- Project cards expose Open, Edit and Delete. Settings separates saving information,
  archiving and trash. Saving shows a dismissible accessible success status; failed
  requests preserve edits and never display success. Unchanged forms cannot submit.
- Archive means temporarily inactive, with history still readable/exportable;
  restore observes the three-active-project limit. Separate status tabs explain it.
- Delete moves the project to recoverable Trash, not physical database deletion.
  Standard project/nested reads return 404 while trashed. Trash retains original
  archive state and does not count towards the active-project limit. Recovery checks
  ownership, version and active quota. There is no purge or automatic expiry.
- Deletion refuses active run/AI/watch leases, disables automatic watching and
  invalidates the owner's cached dashboard views. Polling must be explicitly
  re-enabled after recovery. Reports, evidence and AI accounting remain intact.
- Repository URL can change only before any project-bound run, snapshot, note,
  view state, scenario, assistant thread or watch exists. Public GitHub identity is
  validated and registered before accepting the new URL. Once data exists, create
  a different project, preserving the old provenance. Metadata edits remain allowed.
- Dashboard run rows exclude trashed projects; AI usage/cost retains accounting
  history, including trashed projects. Deleting never refunds/reset provider quota.

## Contract and storage

Backend Pydantic is authoritative; OpenAPI and TypeScript were regenerated.
`ProjectUpdate.repository_url` is optional and normalized by RepositoryLookup.
`Project.deleted` and `Project.repository_locked` have false defaults for older
consumers/fixtures. `GET /api/v1/projects?deleted=true` lists trash;
`DELETE /api/v1/projects/{id}` accepts `{version}` and returns 204;
`POST /api/v1/projects/{id}/recover` accepts `{version}` and returns Project.
All mutations retain verified-session, Origin/CSRF and optimistic concurrency.
Migration `20261123_17` adds a non-null false-default deleted column, after
`20261119_16`; it is forward-only, restore from backup for rollback.

## Verification

- Focused backend: 76 passed (projects, schema, stage/API contract).
- Real isolated PostgreSQL harness: 33 passed initial foundation/projects slice;
  37 passed expanded project/run/AI/explorer/notes/assistant/reporting slice;
  2 additional tests passed for report preservation, dashboard invalidation and
  watch suspension/recovery. These counts overlap, not a full backend suite.
- Storage harness verifies fresh schema, populated upgrade, restart and restore;
  final additional-test evidence:
  `var/storage-verification-07dcfe02f4f94751a07058e7101e294d/evidence.json`.
- Playwright full existing/new browser suite: 75 passed. API responses are fixtures
  for these UI tests; actual DB isolation is verified separately by PostgreSQL tests.
- Ruff check and format, exporter --check, frontend contracts:check, lint and build
  passed. Existing bundle-size warning remains (approximately 813 kB uncompressed).
- Final focused browser pass: 8 passed, including light/dark screenshots at 390/768/1440px;
  artifacts under `var/chatbot-browser-final/project-management-*`.

## Local application

Owned local DB was backed up via `scripts/auth/migrate_local.py` before upgrade.
Backend restarted at 127.0.0.1:8000 and Vite remains on 127.0.0.1:5173.
A runtime-role read confirmed all three original active projects remain present.
No real user project was edited, archived or deleted for acceptance. No AI calls,
quota changes, credential changes or dependency additions were needed.

Open/reload http://127.0.0.1:5173/app/projects to use the new actions.
Full backend suite and independent review were not performed in this task.
