# Review and Evidence

AI-native software must be inspectable without forcing an Agent to infer everything from pixels. Review outlets stay outside the ordinary human GUI: CLI, Agent host, test harness, compositor capture, generated artifacts, or an optional separate inspector. Visual evidence complements semantic state.

## Required review outputs

A `reviewable` application provides:

1. **Capability catalog** — what the program can do and through which bindings.
2. **Semantic snapshot** — current resources, context, revisions, tasks, recent receipts and relevant health information.
3. **Visual capture** — screenshot or deterministic render when the application has a GUI and capture is practical.
4. **GUI continuity evidence** — original-interface baselines, rewritten captures, workflow/shortcut/accessibility comparisons, and documented deviations for migrated GUIs.
5. **Receipts and events** — append-only or exportable records of meaningful activity.
6. **Test evidence** — conformance, behavior, integration and packaging results.
7. **Performance evidence** — baseline, current measurements and comparison report.
8. **Audit bundle** — one directory or archive containing the above with hashes and generation metadata.

## Semantic snapshot

A semantic snapshot should be safe to share with the intended reviewer. Redact secrets and large content by policy. It typically includes:

- application/version/build;
- active context;
- resource inventory and revisions;
- summaries of open or selected objects;
- active tasks and progress;
- recent transaction receipts;
- warnings, degraded adapters and compatibility-backed components;
- data-plane and process health.

The bundled HAI Notes example renders this state to JSON and a deterministic SVG. The SVG can be reviewed visually even in a headless environment.

## Visual snapshots, screenshots, and accessibility

A **visual snapshot** is a deterministic render derived from semantic application state and should work headlessly. A **native screenshot** captures the unchanged real GUI and catches layout, toolkit, rendering, focus, and desktop-integration defects. An **accessibility snapshot** exposes roles, names, states, relationships, and actions without relying on pixels. None requires a visible review control in the application.

Record the scenario, state revision, window dimensions, scale factor, theme, locale, build ID, and capture backend where possible. The semantic snapshot remains mandatory because screenshots may be unavailable in CI or insufficient for precise state inspection. Treat a native screenshot as additional evidence, not the canonical state model.

`scripts/capture_window.py` supports common Linux utilities and Hyprland when available. Run `--probe` first. Projects may replace it with toolkit-native capture, compositor APIs, Playwright, an accessibility-tree exporter, or a test harness.

Avoid making screenshot coordinates or accessibility node IDs part of the canonical application contract. Store them as review/test evidence only.


## GUI continuity evidence

For a migrated GUI, capture the original interface before implementation whenever possible. The review set should cover representative workspaces, dialogs, menus, panels, shortcuts, empty/loading/error states, and critical workflows using stable fixtures and a recorded environment.

Compare the original and Linux implementation at the human-interface level. Use side-by-side screenshots, visual diffs, interaction traces, accessibility trees, shortcut maps, and manual review as appropriate. Do not judge fidelity from one attractive hero screenshot.

`interfaceContinuity` is part of the manifest and the review bundle automatically collects its declared baseline, deviation, comparison, and report paths. Strict completion rejects GUI comparisons marked `pending` or `fail`.

A toolkit change, higher performance, or an Agent API does not excuse GUI drift or Agent chrome. Record a deviation only when it is minimal and supported by a permitted constraint or explicit user authorization. `surfaceSeparation` keeps control, review, and approval outside the GUI. Refer to `gui-fidelity.md`.

## Scenario evidence

A scenario should specify:

- fixture state;
- user or Agent intent;
- actions/capabilities invoked;
- expected resource and output changes;
- expected receipts/events;
- visual checkpoints when important;
- performance bounds when important.

Run the same scenario through GUI and Agent surfaces for critical capabilities, then compare resulting resource state.

## Audit bundle

The bundled builder reads the manifest, optionally runs declared review commands, collects declared paths, hashes every file, and writes a report plus ZIP archive.

```bash
python scripts/build_review_bundle.py /path/to/project \
  --manifest hai-app.yaml --run-declared --output review-bundle
```

Review commands are executable project code. They are not run unless `--run-declared` is supplied. Non-headless generators are still skipped unless `--run-interactive` is explicitly added, so audit generation does not unexpectedly open GUI windows.

## Review security

- redact tokens, credentials, private user data and unneeded document content;
- distinguish missing evidence from a successful empty result;
- record command failures and stale evidence;
- never silently fabricate screenshots or benchmark values;
- preserve hashes and generation timestamps;
- ensure original proprietary binaries are not copied into public review bundles unless authorized.
