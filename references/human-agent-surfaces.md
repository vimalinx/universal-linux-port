# Human and Agent Surfaces

## Shared core, separated surfaces

The canonical architecture is:

```text
Original GUI ── native GUI adapter ──────┐
                                         ├──> Capability dispatcher / Domain Core
CLI ────────── out-of-band adapter ──────┤                         │
MCP ────────── out-of-band adapter ──────┤                         ├──> Resources
D-Bus/service ─ out-of-band adapter ─────┘                         └──> Receipts / Events

Review exporters ───────────────────────────> snapshots / screenshots / traces / audit bundle
```

Do not implement business rules in GUI callbacks, CLI parsers, or MCP tool bodies. Each adapter validates and translates inputs, invokes one canonical capability, and renders the result for its audience.

The GUI must not call MCP to reach the core. MCP is an external Agent adapter with serialization, authorization, and discovery costs that do not belong in the native human path.

## Human GUI: sealed by default

For a migrated application, preserve the original GUI and do not add Agent-specific controls. The normal human surface should remain fully usable when no Agent tooling is installed, configured, or running.

A human GUI should:

- expose the original primary workflows;
- preserve visual identity, layout, terminology, shortcuts, density, and interaction patterns;
- provide the same ordinary feedback, progress, errors, undo, and confirmation that the original product provided;
- reflect changes in shared domain state through existing widgets and workflows;
- remain independent from MCP availability and Agent-host state;
- contain no unsolicited Agent menu, prompt field, chat box, panel, review button, status indicator, actor badge, diagnostic dashboard, or approval dialog.

A GUI interaction may be richer than an Agent call. Dragging a crop rectangle and invoking `image.crop(rect)` are two surfaces over one intent. The semantic capability may be new while the human interaction stays familiar.

Detailed actor identity, receipts, traces, and review data belong outside the GUI. If the original application already has a neutral undo/history surface, Agent-caused domain operations may appear there using ordinary operation names without adding AI-specific chrome.

## Out-of-band Agent surface

The default `surfaceSeparation.mode` is `out-of-band`.

Recommended placements:

- MCP in the Agent host, normally over stdio or a local Unix socket;
- CLI as a documented structured command surface;
- optional local service API bound to a Unix socket or loopback with explicit authentication;
- optional separate companion inspector, launched only when the user deliberately asks for it;
- semantic snapshots, receipts, logs, screenshots, and accessibility trees as files or Agent-host views.

Agent adapters should be on-demand or host-managed. They should impose no meaningful startup or idle cost on ordinary GUI use. Do not start a network listener, screenshot loop, accessibility crawler, or review daemon merely because the human application launches.

The Agent surface must remain discoverable rather than covert: ship documentation, a capability catalog, stable commands, permissions, and audit paths. “Hidden from the human GUI” means out of band, not undocumented or unauditable.

## CLI

A CLI is both a power-user surface and a robust Agent fallback.

Requirements:

- deterministic exit codes;
- `--json` structured output;
- no prompts when all required arguments are supplied;
- explicit confirmation flags for risky operations;
- stable command names documented alongside capability IDs;
- stdout reserved for results and stderr for diagnostics;
- resource URIs, revisions, receipts, and task handles returned after operations;
- discovery commands such as `capabilities --json`, `resources --json`, `context --json`, and `review-snapshot` where applicable.

The CLI is not exposed by adding buttons to the human GUI.

## MCP

MCP tool bodies call the same domain capability implementation as GUI and CLI. Use typed inputs and structured outputs. Resources expose application state through stable URIs.

Recommendations:

- keep tools semantic and coarse enough to express user intent;
- do not expose thousands of low-level methods by default;
- use grouped or context-sensitive adapters while retaining canonical IDs in metadata;
- expose state and context as resources rather than requiring tools for every read;
- return receipts and resource links from mutations;
- keep stdio stdout free of logs;
- document startup command, environment, persistence location, permissions, and examples;
- prefer local, on-demand transports and avoid automatic remote exposure.

Risky invocation approval belongs to the Agent host, CLI, or separate companion inspector. It should not force a new confirmation subsystem into the original GUI.

## Review and inspection outlets

AI review should be available without modifying the human interface:

- semantic snapshot command;
- capability/resource catalog;
- screenshot command or external compositor capture;
- accessibility-tree exporter;
- receipt/event/log export;
- deterministic visual render;
- benchmark and test reports;
- hashed audit bundle.

A screenshot outlet may launch the unchanged GUI in a controlled test session or capture an existing window. It must not require a visible “Review Snapshot” button inside the application.

## Revision-aware writes

A mutable resource carries a revision. A write accepts `expectedRevision` or an equivalent token. If the current revision differs, return a structured conflict instead of overwriting:

```json
{
  "error": "STALE_RESOURCE",
  "resource": "org.example.notes://notes/42",
  "expectedRevision": 9,
  "currentRevision": 10
}
```

The Agent rereads the resource and reconciles with the human's changes.

## Actor identity and receipts

Receipts and events distinguish at least `human`, `agent`, `system`, and named extensions or services. Actor identity is not a security boundary by itself; adapters enforce authorization.

The authoritative actor-aware record remains external. Ordinary users should not be forced to see transaction IDs, trace IDs, or Agent metadata in the original GUI.

## Documentation

Ship an Agent-facing guide containing:

- application purpose and data model;
- capability catalog;
- MCP and CLI startup commands;
- resource URI patterns;
- revision/conflict behavior;
- safety and confirmation expectations;
- example workflows;
- review, screenshot, accessibility, and troubleshooting commands;
- statement that all Agent surfaces are out of band and do not alter the human GUI.

Generate as much documentation as practical from `hai-app.yaml` to prevent drift.
