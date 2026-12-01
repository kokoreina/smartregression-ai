# SmartRegression product design system

Approved 2026-12-01. UI/UX Pro Max source pinned to
`8dcc92c1970fa40d204dcdcce42bda9862371501` (MIT).
The product search identified an Analytics Dashboard. Marketing landing-page
patterns, remote font imports and generated amber CTA suggestions were rejected
in favour of the user's approved product requirements below.

| Semantic token | Light | Dark |
| --- | --- | --- |
| Page | #F8FAFC | #0B1220 |
| Surface | #FFFFFF | #111827 |
| Main text | #0F172A | #F8FAFC |
| Secondary text | #475569 | #B6C2D3 |
| Action | #2563EB | #93C5FD |
| Sidebar | #0F172A | #080F1E |
| Focus | #2563EB | #93C5FD |
| Error | #B91C1C | #FCA5A5 |

System fonts supporting Vietnamese; source code uses monospace. Body 16px,
secondary text at least 12px. Spacing 4/8/12/16/24/32px. Main controls at least
44px. Focus rings visible. Status always has text, not colour alone. Motion uses
opacity/transform for150–200ms and honours prefers-reduced-motion. No new UI or
animation framework. CSS source: frontend/src/app/experience-upgrade.css.

## Information architecture

Project navigation: Architecture / Structure / Changes & impact / History /
Settings. Assistant is a header action; activity opens from Settings.

Architecture: current default branch; introduction, role diagram, evidence,
walkthrough. No commit picker. Saved results persist while checking for updates.
AI has a visible data preview and two distinct consent controls. New source
requires a new preview. A provider failure retains static evidence and saved AI.

Structure: recent10-commit dropdown, parent-preserving search, collapsible tree,
file inspector. Symlinks/submodules are metadata only. Keyboard list is equivalent
to canvas navigation.

Changes: one commit, actual first parent by default; advanced baseline collapsed.
Changed files first, then direct/indirect candidates and proof. Partial analysis
is disclosed prominently; counts never imply testing or a bug probability.

## Responsive wireframes

Desktop: dark sidebar | header/navigation | content + evidence inspector.
Tablet: wrapped navigation, diagram above inspector when space is insufficient.
390px: single column, scrollable code blocks, list alternative,44px actions.
Dialogs return focus. Long repo paths wrap. Print omits navigation and preserves
repo/SHA, time and limitations. Canvas cap150; total scope is shown separately.

## Copy rules

Use clear Vietnamese verbs: Read project / View changes / Files using this file /
Source evidence / Not all files analysed. Keep SHA, parser and error codes inside
technical details. Never translate user content or source identifiers. Explain
what failed, which results remain and the next action. Success means a confirmed
backend write. No toast claiming delivery when SMTP failed.
