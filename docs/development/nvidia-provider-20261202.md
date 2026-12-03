# NVIDIA provider migration — 2026-12-02

The product now defaults to `nvidia/nemotron-3.5-lightning-30b-a3b` on NVIDIA NIM.
The owner explicitly requested replacing Gemini for all application AI functions.
Baseline: branch `codex/local-product-upgrade-20261201`, HEAD
`3c0ff0e1ef7744e3be22fa447c800192c50798f6`, with existing tracked and untracked work.
Existing local work and the original database were retained. No commit or push.

## Runtime and credentials

Set these in the private backend configuration selected by
`SMARTREGRESSION_WEB_ENV_FILE`:

```dotenv
SMARTREGRESSION_AI_PROVIDER=nvidia
SMARTREGRESSION_AI_MODEL=nvidia/nemotron-3.5-lightning-30b-a3b
SMARTREGRESSION_NVIDIA_ENV_FILE=D:/smart-regression-ai/var/main-latest-20261121/var/auth/nvidia.env
SMARTREGRESSION_NVIDIA_TOKENIZER_FILE=D:/smart-regression-ai/var/main-latest-20261121/var/ai/nvidia/tokenizer.json
```

The separately selected secret file contains `NVIDIA_API_KEY`, never a `VITE_` key.
Both private files and the tokenizer are Git-ignored. The credential is never
returned through an API, logged, placed in source, or stored in PostgreSQL.
Missing NVIDIA configuration fails explicitly; there is no automatic Gemini fallback.

All product composition paths use `ai_provider()`: commit explanations,
snapshot reading/search/file/folder assistance, both architecture generations,
the previous repository assistant and project chat. The public chatbot guide and
consent previews identify the selected provider/model. The historical explicit
Gemini research transport/smoke remains available for reproducible old experiments;
it is not used by the NVIDIA-selected product. Old class imports are compatibility
aliases for the provider-neutral narrator/generator.

## Boundaries and accounting

- Fixed HTTPS endpoint: `https://integrate.api.nvidia.com/v1/chat/completions`.
- One generation attempt, no redirects, no tool calls, no automatic model change.
- JSON schema on the wire, followed by the existing evidence/path/snapshot and
  answer validators. Invalid answers fail without replacing static results.
- Repository material remains untrusted data. NVIDIA key patterns were added to
  the shared secret exclusion checks; this is not a claim of perfect detection.
- Existing per-account and campaign quotas/reservations remain in force. No grant,
  ledger reset, or database identity change was made by this task.
- NVIDIA prices are not inferred from Gemini prices. A generation retains the
  existing 20,000 micro-USD authorization hold as unknown; it is not actual cost.
  Observed token usage is recorded; unknown usage/cost remains null.
- Existing output limits remain 2,048 tokens, or 4,096 for architecture synthesis.
  Input admission remains 8,192, or 6,144 with 4,096 output tokens.

NIM does not supply the Gemini `countTokens` operation. Run:

```powershell
$env:PYTHONPATH='.;backend/src'
python scripts/llm/setup_nvidia_tokenizer.py
```

This downloads tokenizer data only from the NVIDIA model at Hugging Face revision
`a9904d24bcc1d289a1950fa9d2b978c47cf903b9`. SHA-256 is pinned and checked before
loading. No model weights or remote code are executed. Local admission counts
messages and schema plus a framing allowance; it is a conservative estimate,
separate from provider-reported actual usage. Without the tokenizer the adapter
uses a stricter byte bound. No runtime download occurs during a user request.

## Persistence and consent

The architecture origin contracts add `nvidia` while retaining `static` and
`gemini`. NVIDIA artifacts are recognized as saved AI results by the UI and
storage priority rules. Saved Gemini reports remain readable with their original
provenance. There is no schema/table migration: origins are text or versioned JSON.
OpenAPI and TypeScript are regenerated from the Python models.

Provider/model identity is included in project-chat and architecture consent
context hashes. Previously approved Gemini contexts cannot silently authorize
NVIDIA source egress. Saved history can still be read. Users approve the new
preview and start a new conversation when the previous context has changed.

## Verification checkpoint

Live connection and four application boundaries used synthetic fixture data, with
no private repository content. Outputs and persistent reservations are under
`var/nvidia-smoke/20261202T111930Z` and
`var/nvidia-smoke/semantic-fix-20261202T112150Z`.

- Model list and JSON-schema connection call: HTTP 200.
- Commit explanation, project chat and system architecture: completed with the
  exact selected NVIDIA model and validated output.
- One initial legacy semantic architecture result failed validation. The prompt
  now explicitly requires matching component/connection IDs and a walkthrough
  containing connection IDs only. A subsequent single-attempt check passed.
  The failed result and its unknown reservation were retained, not retried silently.
- Initial related backend run: 199 passed, one failed on an optional `model=None`
  in architecture merging. The null guard was fixed; the final focused run passed
  all 37 cases, including provider-change consent invalidation.
- Frontend contracts/consumer checks, lint and production build passed. The build
  retains the existing large-bundle warning.
- Initial dedicated PostgreSQL selection: 38 passed. The later recovery phase
  of that invocation failed because the default Git 2.44 lacks `--no-lazy-fetch`.
  A rerun uses the documented isolated Git 2.56, without changing application
  guards or the user's Git configuration. Final results are recorded below.
- Initial browser launch found no installed Playwright binary. A dedicated
  Chromium headless shell was installed under this checkout's `var`; no personal
  Chrome profile is used. Final browser results are recorded below.

Runtime smoke confirmed backend `/health`, frontend, and proxied chatbot guide
return HTTP 200; the guide reports the NVIDIA model. PostgreSQL was started with
the existing ownership-checked helper. Local addresses: frontend
`http://127.0.0.1:5173`, backend `http://127.0.0.1:8000`.

The separate `repository_limit` acquisition issue is unchanged by this provider
migration. AI cannot analyze repository material that has not been acquired.
No full Sprint acceptance or independent review is claimed.

### Final checks

- Dedicated PostgreSQL rerun: **38 passed / 193 deselected**; fresh migration,
  restart, backup/restore and artifact identity checks all passed. Evidence:
  `var/storage-verification-589b5150377b4257bab2b4a682584aa8/evidence.json`.
- Browser: **23 passed** with the dedicated headless shell; the native browser
  zoom case requires the full Chrome settings UI and initially failed on the
  shell. After installing full Playwright Chromium under `var`, that case passed
  separately (**1 passed**). No test was skipped or changed to bypass the failure.
  Artifacts: `var/nvidia-browser` and `var/nvidia-browser-zoom`. These browser
  cases use synthetic API responses; live NVIDIA is verified separately above.
- Ruff lint, format checks, exporter `--check`, frontend contracts/consumer
  checks, frontend lint/build, `uv lock --check --offline`, and `git diff --check`
  passed. Git reported pre-existing/mixed line-ending normalization notices.
- Exact-key scan found no credential in tracked/unignored source or the built
  frontend. Only the intentionally selected ignored backend secret file contains it.
- No queued/running architecture or AI request existed before the final restart.

To reproduce the relevant checks from this checkout, set `PYTHONPATH=.;backend/src`
and use the project's Python environment. PostgreSQL harness needs the documented
Git 2.56 directory on PATH, not the machine's Git 2.44. Browser checks need
`PLAYWRIGHT_BROWSERS_PATH` set to this checkout's `var/playwright-browsers`; the
native zoom test additionally uses `SMARTREGRESSION_TEST_CHROMIUM` pointing to
`var/playwright-browsers/chromium-1255/chrome-win64/chrome.exe`.
