# SmartRegression local adaptations — 2026-12-01

Upstream Archify is pinned to `fe63737a0e06dc59db4d4e0f11e44bd4c0ff6ffd`.
All original licenses/notices are retained. This integration does not claim to be
an unmodified upstream release or an endorsement by upstream authors.

- `archify/renderers/shared/cli.mjs`: explicit `--html-stdout` embedding after native
  validation, and host semantic-group CSS inside SVG for native exports. Normal
  file publishing retains its original atomic implementation. Reproducible patch:
  `scripts/diagrams/archify-embedding.patch`; provenance records upstream/local hashes.
- `analysis/typescript.cjs`: unmodified bundled TypeScript 5.9.3 from
  `archify/modules/code-analysis/vendor/typescript.cjs`; accompanying module MIT
  license and full third-party license bundle retained in `analysis/`.
- Host adapters add data acquisition, AST captures, validated semantic contracts,
  owner/consent/quota checks, deterministic large-group packing, Vietnamese common
  controls, semantic palette, restrictive CSP and an opaque-iframe message bridge.
- The host permits only pinned viewer programs plus a specific print serializer
  hook and nonce bridge. The hook calls native `serializeSvg` for a light print
  image; it exposes no filesystem/network/tool interface.
- Local-Git source verification is not enabled for web snapshots. Evidence is
  checked against owned, SHA-bound blob records and opened in the host source panel.

Run `python scripts/diagrams/vendor_archify.py --check` to verify recorded hashes.
The adapter is independent of Archify's maintenance CLI and does not execute repo skills.
