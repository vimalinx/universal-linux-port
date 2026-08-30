# GUI Fidelity and Surface Isolation

A port, rewrite, recovery, or performance modernization does **not** authorize a product redesign. For an existing application, the human GUI is a sealed product surface: preserve it and place Agent controls, review tooling, approvals, diagnostics, and documentation outside it.

## Default rule: the original GUI stays the original GUI

The strongest default is not “similar” or “inspired by.” It is:

> Reproduce the original application content surface and human workflow without adding Agent-specific UI.

The implementation language, toolkit, renderer, process model, storage, and internal architecture may change. The ordinary user should not need to learn a new layout or encounter AI controls merely because the application gained Agent access.

```text
Original human GUI ───────────────────────────────> same human GUI
        │                                                │
        └── implementation may be replaced underneath ──┘

CLI / MCP / review / approval / audit ───────────> outside the GUI
```

Reimplementation is not redesign. AI-native is not AI-themed. Adding MCP, CLI, semantic resources, receipts, screenshots, accessibility exports, or Agent documentation does not justify adding a chat panel, prompt box, Agent menu, review button, status badge, floating assistant, notification stream, or new dashboard to the human application.

## Preserve by default

Where present in the original application, preserve:

- visual identity, colors, typography, icons, spacing, density, and hierarchy;
- information architecture and the location of major tools, panels, menus, and status areas;
- spatial layout, control geometry, grouping, ordering, and relative prominence;
- window model, dialogs, tabs, panels, multi-window behavior, focus behavior, and resizing behavior;
- workflow order and interaction patterns;
- terminology, labels, command names, defaults, units, and data presentation;
- keyboard shortcuts, accelerators, context menus, drag-and-drop, and pointer gestures;
- feature discoverability and established entry points;
- selection, hover, disabled, loading, progress, error, and confirmation states;
- accessibility semantics, keyboard traversal, screen-reader names, and high-DPI behavior;
- intentional professional density;
- the **absence of Agent-specific chrome** in the original GUI.

Native operating-system chrome may differ where the compositor or desktop owns it. Compare the application-controlled content surface separately from desktop-owned decoration.

## Interface continuity modes

Every GUI declares one `interfaceContinuity.mode`:

- `preserve` — the default for an existing GUI. Keep the application-controlled human interface unchanged except for documented unavoidable substitutions.
- `platform-adapted` — retain the product while making only the smallest Linux, accessibility, security, or unavailable-primitive substitution.
- `approved-redesign` — allowed only when the user explicitly requested and authorized a redesign. The authorization reference and scope are recorded.
- `new-application` — no pre-existing GUI exists.
- `not-applicable` — only for software without a GUI.

Do not select `platform-adapted` because another arrangement appears cleaner. Do not select `approved-redesign` based on the Agent's taste. “Rewrite in Rust,” “make it faster,” “make it Linux-native,” and “add MCP” are not redesign requests.

## Agent surface isolation

For an existing GUI, `surfaceSeparation.mode` defaults to `out-of-band`:

```text
Human path
Original GUI ── native adapter ──> Domain Core

Agent path
Agent host ── MCP / CLI / local service ──> Domain Core

Review path
Agent host / CLI / artifacts ──> semantic snapshots, screenshots,
                                  accessibility trees, receipts, traces
```

In `out-of-band` mode:

- `humanGuiAdditions` is empty;
- control, review, and approval locations do not include `human-gui`;
- Agent adapters start on demand or are host-managed;
- idle behavior is dormant or minimal;
- network exposure is absent or local-only unless the user explicitly authorizes remote access;
- a separate companion inspector may exist, but it is a different executable/window, never auto-opened, and never required for ordinary human use.

The human GUI may naturally reflect domain-state changes caused by an Agent, exactly as it reflects changes caused by another process or synchronized state. That does not require AI-specific labels. Existing undo/history may contain the ordinary operation name if the original product already has such a surface; detailed actor identity and receipts remain in external review records.

If the user explicitly asks for visible Agent integration, use `surfaceSeparation.mode: approved-integrated`, enumerate every visible addition, and record authorization and scope. For an existing GUI this also constitutes an approved interface redesign.

## Permitted deviations without a redesign request

A human-interface deviation may be necessary because of:

- a Linux platform requirement or unavailable proprietary UI primitive;
- demonstrated technical impossibility;
- an accessibility defect that must be corrected;
- a security or legal requirement;
- a clear bug in the original interface.

Use the smallest change that resolves the constraint. Record:

1. affected area;
2. original behavior or appearance;
3. replacement;
4. permitted reason;
5. why a less invasive solution was not viable;
6. screenshots, traces, accessibility data, or other evidence.

Performance improvement alone is not permission to alter the GUI. Optimize startup, memory, rendering, state management, data movement, concurrency, and algorithms behind the established surface first.

## Baseline before implementation

When the original GUI can be run lawfully and safely, capture representative baselines before changing implementation:

- initial window and major workspaces;
- menus, dialogs, sidebars, panels, settings, context menus, and shortcuts;
- empty, normal, loading, error, disabled, and destructive-confirmation states;
- common workflows at stable window size, scale, theme, locale, and fixture data;
- accessibility tree or semantic role snapshot when available;
- important responsive and multi-window states;
- a surface inventory proving that no Agent-specific controls were added.

If the original cannot be run, use manuals, screenshots, videos, help files, assets, accessibility descriptions, or user-provided references. Missing evidence requires conservative reconstruction, not creative freedom.

## Comparison and acceptance

For each critical human workflow, compare the original and rewritten GUI using appropriate evidence:

- side-by-side screenshots and content-area visual diffs;
- widget/menu/action inventory;
- interaction traces and workflow step counts;
- accessibility-tree comparisons;
- shortcut maps;
- manual review for animation, timing, focus, and spatial behavior.

A comparison result is one of:

- `pass` — the human-interface contract is preserved;
- `accepted-deviation` — a narrowly justified and recorded deviation exists;
- `fail` — fidelity is inadequate;
- `pending` — review is incomplete.

Strict completion rejects `fail` and `pending`. It also rejects missing `surfaceSeparation`, Agent-specific GUI additions in `out-of-band` mode, or use of the human GUI as an Agent control/review/approval surface.

## What the Agent may improve freely

Without changing the original GUI, the Agent may improve:

- startup time, idle memory, package size, responsiveness, and throughput;
- rendering correctness, high-DPI support, Wayland behavior, accessibility, and keyboard reliability;
- crashes, data loss, race conditions, and error handling;
- internal architecture, language, toolkit, storage, concurrency, and plugin boundaries;
- local CLI/MCP adapters, semantic snapshots, receipts, screenshot/accessibility exporters, and audit tooling;
- portals, XDG paths, packaging, update mechanisms, and other invisible platform integration.

The correct mental model is: **seal the cockpit, replace and improve the machinery, and put the Agent console in another room.**
