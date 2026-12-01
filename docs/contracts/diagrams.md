# Snapshot-bound repository diagrams

This additive product API powers the three-mode Explorer. Canonical analysis and
research report contracts remain unchanged. Source models are
`backend/src/smartregression/contracts/diagrams.py`; regenerate OpenAPI and
TypeScript through the existing exporter, never by editing generated files.

## Routes and access

All routes start with `/api/v1/projects/{project_id}/diagrams` and require a
verified server session and project ownership. Authorization precedes cache reads,
GitHub acquisition and layout. A different owner's project returns `404`.

| Method and suffix | Behavior |
| --- | --- |
| POST `/{commit}` | Build or retrieve a diagram for a full lowercase 40-character SHA |
| GET `/{commit}/state/{mode}` | Read independent per-SHA/per-mode view state, or null |
| PUT `/{commit}/state/{mode}` | Save state with optimistic `version`; stale writers receive `409` |

POST/PUT enforce the existing CSRF and Origin policy. State path/body mode mismatch
is rejected. These endpoints do not invoke Gemini, modify repository files or run
repository code. Assistance remains a separate explicit, consent-controlled action.

## Query, facts and presentation

`DiagramQuery` includes mode, scope, focus, expanded paths, search, direction,
depth, relation and orientation. The returned document includes the complete
`view_query`, repository URL, SHA, configuration digest, coverage, counts,
limitations, layout engine/version and schema version `1.0.0`.

- **Structure** uses Git tree metadata independently of source materialization.
  Search retains matching ancestors; expansion is explicit. Symlinks/submodules
  remain metadata and are not followed by the source inspector.
- **Architecture** aggregates analyzed files by the next branch in the current
  scope, before display limits. Drill-down changes scope. This is a module map;
  service, database, protocol or deployment roles are not inferred from imports.
- **Dependencies** displays observed file imports or resolved symbol-level calls.
  Edge direction is consumer to dependency. Reverse traversal finds dependents.
  The inspector reads impact from the canonical engine, not canvas geometry.

Walkthrough highlights up to 20 observed relationships with evidence. It does not
establish a runtime sequence or request trace. Evidence retains commit/path/range
and symbol where available. Aggregated edges retain the full relationship count
and preview at most five distinct evidence records.

Canvas bounds are 150 nodes and 1,000 edges. Full counts, partial coverage and
truncation are explicit. Structure rejects overly expanded scopes rather than
silently dropping branches. Existing acquisition limits remain unchanged.

## Layout, persistence and lifecycle

Trusted layout code is pinned to Archify
`fe63737a0e06dc59db4d4e0f11e44bd4c0ff6ffd`, with its provenance manifest and notices
under `backend/src/smartregression/vendor/archify`. Only metadata JSON enters the
renderer, without source, brand URLs, credentials or shell interpolation.
Node 22 is required. Two process slots, a 20-second deadline, a 256-MiB V8 heap and
a 2-MB output bound apply. Failure produces a labelled simple layout while
preserving graph meaning; fallback layouts are not cached as Archify results.

Migration `20261130_19` adds `web_diagrams` and `web_diagram_states` after
`20261128_18`. Cache identity includes repository, SHA, query, projection, parser,
renderer and typography versions, and is owner/project scoped. Full Git trees use
a separate domain-separated key so expansion can reuse metadata without GitHub.
Payload digests are verified; conflicting immutable writes fail with `409`.

View state stores query, selection and camera with optimistic concurrency. Explicit
URL scope/path overrides saved values. Each mode restores independently. Existing
notes, snapshots and historical reports keep their contracts. The existing 90-day
retention policy also covers unused diagram cache/state; recent state protects
referenced snapshot/cache data.

## Exports and errors

SVG, PNG, JSON and print use the currently loaded document. Labels are escaped text;
exports contain no executable HTML/source. JSON wraps the document with
`exported_at`; SVG description includes filters/provenance. Diagram JSON is a
separate export format, not an importable canonical analysis report.

Public error codes include `diagram_scope_limit`, `unknown_focus_path`,
`diagram_build_failed`, `diagram_identity_mismatch`, `diagram_integrity_failed`,
`diagram_cache_conflict`, `diagram_state_unavailable` and `version_conflict`.
Renderer failures are disclosed through the document's engine and limitations.

Actual test commands, browser artifacts and operational limits are recorded in
[the implementation handoff](../development/diagrams-20261130.md).
