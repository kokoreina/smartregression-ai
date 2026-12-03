# Product update publication — 2026-12-03

## Scope and baseline

Publication was explicitly requested by the project owner. The previous branch
`codex/local-product-upgrade-20261201` had already been merged through PR 72.
This update starts from `origin/main` at
`df0ce63c6cadd47281e23cc97169076120fc20f2`, on
`codex/product-update-20261203`. Existing local product work and revised Capstone
documents are retained. Private environment files, credentials, databases, dumps,
cache, downloaded tools and browser artifacts remain outside Git.

The change combines project chat v2, a paginated folder browser, simpler Vietnamese
presentation, NVIDIA product-provider selection, migration `20261202_25`, generated
contracts, tests and the revised Capstone document set. See
[UX/chat handoff](ux-chat-v2-handoff-20261202.md) and
[provider handoff](nvidia-provider-20261202.md) for implementation and earlier live
evidence. Historical statements in those handoffs describe their own checkpoints.

## Fresh local checks

Run from `D:/smart-regression-ai/var/main-latest-20261121`. Python used the
checkout's `.venv`; Node was 22.x. Git integration checks used the existing isolated
Git 2.56 installation. Temporary files and evidence stayed under the project.

| Check | Observed result |
| --- | --- |
| `uv sync --locked`; `uv lock --check --offline` | Passed. Installed the declared tokenizer dependencies missing from this checkout's older environment; no lockfile hand edits. |
| Full `pytest backend/tests` | **1,300 passed, 232 skipped** in 544.86 seconds. The skips comprise 231 dedicated PostgreSQL cases and one Windows-inapplicable POSIX FIFO case. |
| `python scripts/storage/run_checks.py --pytest-timeout-seconds 1200` | **227 passed, 4 skipped**. Fresh schema at `20261202_25`, restart, real lexical readback, backup/restore, row identity and artifact hashes passed. The four candidate-acquisition/persistence cases require separate candidate inputs and remain unexecuted in this campaign. The harness removed only its own labelled container. |
| Full Playwright regression, one worker | **104 passed** in 4.2 minutes, using the dedicated project-local Chromium. Includes native browser zoom. These cases use synthetic API fixtures, not live-provider acceptance. |
| Ruff lint and format check | Passed; 681 Python files checked for formatting. |
| Contract exporter `--check` | Passed. |
| Frontend contracts/consumers | Passed: 88 report validation, 11 report SSR, 60 repository consumer and 20 auth checks. SSR is distinct from browser verification. |
| Frontend lint, typecheck and production build | Passed. Existing bundle warning above 500 KiB remains. |
| Canonical demo report CLI validation | Passed; explicitly labelled DEMO. |
| Revised Office packages | Nine DOCX/XLSX ZIP packages passed integrity checks. This check does not independently approve their academic content. |
| Secret scan | No configured credential matched candidate source or unpacked Office XML. Gitleaks reported only the public pinned tokenizer SHA-256; a path-and-value-specific local checksum allowlist was applied and the scan passed. |
| Staged diff whitespace | Passed. |

Evidence is local and ignored under `var/publish-20261203-132456` and
`var/storage-verification-ba1615e703f34649a32309d7ed10e1be`.

## Issues found during preparation

Full pytest initially could not collect two identically named project-chat test
modules. The unit file was renamed to `test_project_chat_logic.py`; no assertions
or cases were removed. A subsequent run passed 1,299 cases but found the missing
local `tokenizers` dependency. Locked environment synchronization resolved that
environment issue, and the final complete run passed all 1,300 executable cases.
The first database harness attempt stopped because Docker was not running; after
starting Docker Desktop, the complete owned-database campaign passed.

## Review and operating limits

- Run the additive migration with the operator account after a backup. Runtime
  startup does not apply migrations automatically.
- NVIDIA credentials and optional pinned tokenizer configuration must be supplied
  privately by each installation. No live AI request, new grant, ledger reset or
  automatic provider retry was performed for this publication.
- Saved Gemini outputs retain their provenance. Provider changes invalidate
  applicable consent contexts before new source egress.
- Repository acquisition limits and unsupported parser behavior remain explicit;
  this update does not establish universal repository support.
- Public staging, off-host backup and independent acceptance are separate gates.
  Local checks and Codex self-check do not establish those gates or all-Sprint
  completion. Team review and understanding of AI-assisted code/documents remain
  the authors' responsibility. Merge is a separate maintainer action.
