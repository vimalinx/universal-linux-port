# Changelog

## Unreleased

- Detect the optional MCP v2 SDK by its required API surface so an installed, incompatible v1 package is reported as unavailable instead of failing the reference suite.
- Install the reference wheel's declared build requirements as part of validation, including on clean Python 3.12 and 3.13 runners.

## 0.1.2 — 2026-08-30

- Upgraded the original human GUI from a fidelity preference to a sealed surface: the normal migration target contains no Agent-specific menus, buttons, panels, badges, status indicators, dialogs, notifications, or review controls.
- Added `surfaceSeparation` to HAI-App with out-of-band Agent surface IDs, external control/review/approval locations, activation, idle policy, network exposure, and explicit authorization for any visible integration.
- Added strict validation that rejects missing surface separation, Agent chrome in `out-of-band` mode, use of `human-gui` for Agent control/review/approval, incomplete Agent-surface coverage, and unauthorized integrated Agent UI.
- Added `agent-ui-absence` as a protected `interfaceContinuity` dimension.
- Changed review guidance so semantic snapshots, screenshots, accessibility exports, receipts, traces, and audit bundles are generated through CLI, Agent host, test harness, compositor capture, or optional separate companion software.
- Removed the Review Snapshot button and transaction/receipt identifiers from the bundled reference GUI; review remains fully available through external CLI/MCP tooling.
- Added a reference test proving the GUI source contains no Agent/review control surface.
- Defined on-demand or host-managed Agent adapters, dormant/minimal idle policy, and no default network exposure as the preferred performance boundary.

## 0.1.1 — 2026-08-30

- Made preservation of the original GUI and interaction contract a hard default rather than an optional design preference.
- Added `interfaceContinuity` to HAI-App for original-interface baselines, protected GUI dimensions, explicit redesign authorization, justified deviations, and parity comparisons.
- Added strict validation that rejects migrated GUI projects with missing continuity declarations, unauthorized redesigns, or `pending`/`fail` parity results.
- Added `references/gui-fidelity.md` and a reusable GUI fidelity manifest template.
- Updated the review bundle to collect original/candidate GUI evidence and parity reports automatically.
- Clarified that changing language or toolkit, improving performance, or adding MCP/CLI does not authorize visible AI chrome or workflow/layout changes.

## 0.1.0 — 2026-08-30

- Shipped the first complete Agent Skills-compatible package without a hard-coded migration decision engine.
- Added HAI-App 0.1 as a transport-independent Human/AI semantic application contract with composable profiles.
- Added JSON Schema and semantic validation for capabilities, resources, contexts, events, tasks, transactions, streams, extensions, surfaces, review paths and data-plane handles.
- Added deterministic artifact inspection, external toolbox inventory, MCP binding parity checks, benchmark comparison, window capture, review-bundle generation and project scaffolding.
- Added a runnable HAI Notes reference application whose GUI, CLI and MCP adapters share one revisioned domain core.
- Added stale-write rejection, structured receipts, conflict-safe undo, semantic snapshots, deterministic visual snapshots, native GUI screenshot capture, tests and performance evidence.
- Added wheel build and clean-virtual-environment installation to the closed-loop verifier so the release proves installed behavior rather than source-tree-only execution.
- Completed a 20-step release validation with every mandatory step passing; the optional live MCP SDK test is explicitly skipped when `mcp>=2,<3` is unavailable.
