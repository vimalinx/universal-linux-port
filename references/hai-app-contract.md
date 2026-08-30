# HAI-App 0.1 Contract

HAI-App is a semantic application contract for software operated by both people and AI agents. It does not prescribe a transport, programming language, GUI toolkit, process model, or plugin runtime.

The canonical machine-readable form is `hai-app.yaml`, validated against `assets/schemas/hai-app.schema.json`. JSON is valid YAML and is recommended when a zero-dependency parser is useful.

## Design goals

1. **One domain model.** GUI, CLI, MCP, D-Bus, scripts, and plugins are adapters over the same capabilities and resources.
2. **Semantic control.** Canonical operations represent intent, not pixels or widget actions.
3. **Explicit state.** Important application objects have stable resource URIs and revisions.
4. **Human–agent concurrency.** Writes use expected revisions or equivalent conflict detection.
5. **Observable work.** Important changes emit events and structured receipts.
6. **Composable cost.** Small utilities can implement only the Core profile; professional applications can add transactions, tasks, streams, real-time data planes, and plugins.
7. **Transport independence.** The contract maps naturally to MCP and CLI but does not force internal IPC or JSON between the GUI and the core.
8. **Performance ceiling.** Bulk media and high-frequency data use handles and native data-plane transports instead of inline JSON.
9. **Reviewability.** A person or Agent can regenerate semantic snapshots, logs, screenshots, benchmark reports, and an audit bundle.
10. **Interface continuity.** Rewriting internals or adding Agent surfaces does not silently redesign an established GUI; fidelity and every deviation are explicit and reviewable.
11. **Surface separation.** Agent controls, review tooling, approvals, diagnostics, and audit data stay outside an established human GUI unless visible integration was explicitly requested and scoped.

## Core document

```yaml
spec: hai-app/0.1
application: { ... }
profiles: [core, reviewable]
surfaces: { human: [...], agent: [...] }
interfaceContinuity: { ... }
surfaceSeparation: { ... }
capabilities: [ ... ]
resourceTypes: [ ... ]
review: { ... }
performance: { ... }
```

All applications produced by this Skill must declare `core` and `reviewable`, at least one human surface, at least one Agent surface of kind `mcp` or `cli`, and `surfaceSeparation` for a GUI. Migrated GUIs also declare `interfaceContinuity`. The defaults are preservation of the original human interface and out-of-band Agent integration.

## Profiles

Profiles let the contract have a low floor and a high ceiling.

| Profile | Adds |
| --- | --- |
| `core` | Application identity, human/agent surfaces, typed capabilities, typed resources |
| `interactive` | Explicit context resources and change events |
| `transactional` | Receipts, revision-aware writes, undo/compensation semantics |
| `async` | Long-running Task resources, progress and cancellation |
| `streaming` | Ordered streams, chunking and backpressure |
| `realtime` | Low-copy local data plane and latency declarations |
| `extensible` | Namespaced extension/plugin contracts |
| `collaborative` | Shared human–agent context, actor identity and conflict handling |
| `reviewable` | Semantic snapshots, visual capture, logs and reproducible review bundle |

Profiles are independent where possible. A text editor may use `core`, `interactive`, `transactional`, `collaborative`, and `reviewable`; a batch converter may use `core`, `async`, and `reviewable`.

## Interface continuity

`interfaceContinuity` describes the human-interface contract when an application is ported, recovered, rewritten, or modernized. It separates internal freedom from user-facing continuity.

```yaml
interfaceContinuity:
  mode: preserve
  baseline:
    status: captured
    applicationVersion: "4.2.1"
    environment: "Windows 11, 1440x900, 100%, light theme, en-US"
    references:
      - review/original/main-window.png
      - review/original/export-dialog.png
      - review/original/shortcuts.json
  preserve:
    - visual-identity
    - information-architecture
    - spatial-layout
    - interaction-patterns
    - workflow-order
    - terminology
    - keyboard-shortcuts
    - window-behavior
    - feature-discoverability
    - interaction-density
    - agent-ui-absence
  deviations: []
  comparisons:
    - id: gui.main-workspace
      scenario: Open the standard project fixture and enter the primary workspace
      baseline: review/original/main-window.png
      candidate: review/linux/main-window.png
      methods: [screenshot-side-by-side, interaction-trace]
      result: pass
      report: review/gui-parity.md
```

Modes:

- `preserve` is the default for an existing GUI.
- `platform-adapted` permits only minimal Linux/platform/accessibility adaptations while retaining product identity and workflows.
- `approved-redesign` requires an explicit user authorization reference and approver.
- `new-application` is for work with no pre-existing GUI.
- `not-applicable` is for non-GUI software and cannot satisfy strict GUI-port completion.

The protected dimensions include visual identity, information architecture, spatial layout, interaction patterns, workflow order, terminology, shortcuts, window behavior, data presentation, discoverability, interaction density, accessibility semantics, and the absence of Agent-specific chrome. A new toolkit does not imply a new layout. Agent operability does not imply a chat panel or visible AI controls.

Deviations are limited to enumerated reasons: platform requirement, technical impossibility, accessibility, security, law, bug fix, or explicit user request. Each deviation records the before/after state, justification, approver where applicable, and evidence. Strict validation rejects pending or failed GUI comparisons.

See `gui-fidelity.md` for the complete preservation policy and evidence practice.

## Surface separation

`surfaceSeparation` defines where Agent control, review, approval, and diagnostics live. For an existing GUI, the default is `out-of-band`: the original human interface contains no Agent-specific additions.

```yaml
surfaceSeparation:
  mode: out-of-band
  agentSurfaceIds:
    - surface.cli
    - surface.mcp
  humanGuiAdditions: []
  controlLocations:
    - cli
    - agent-host
  reviewLocations:
    - artifacts
    - agent-host
  approvalLocations:
    - agent-host
  activation: on-demand
  idlePolicy: dormant
  networkExposure: none
  authorization:
    status: not-required
```

Modes:

- `out-of-band` — default for migrated software and recommended for new applications. Agent controls and review/approval presentation stay outside the human GUI.
- `approved-integrated` — visible Agent-specific GUI additions were explicitly requested. Every addition, authorization reference, approver, and scope is recorded. For an existing GUI this also requires `interfaceContinuity.mode: approved-redesign`.
- `new-application-integrated` — a new application was intentionally designed with visible Agent UI; it cannot be used to bypass preservation of an existing GUI.
- `not-applicable` — only for software without a GUI.

`agentSurfaceIds` must cover every declared Agent surface. In `out-of-band` mode, `humanGuiAdditions` is empty, none of the control/review/approval locations is `human-gui`, and adapters should use on-demand or host-managed activation with dormant or minimal idle behavior. Remote exposure requires explicit user authorization and scope.

A separate companion inspector is allowed as an external surface. It must be a distinct executable or window, remain closed during ordinary use, and never become a dependency of the original GUI. Review outlets such as screenshots, accessibility trees, semantic snapshots, receipts, traces, and audit bundles are generated through CLI, Agent host, test harness, or artifacts rather than GUI buttons.

“Out of band” does not mean covert. Agent surfaces remain documented, permissioned, discoverable, and auditable. It means they do not occupy or restructure the human product surface.

## Capability

A Capability is a stable semantic action such as `document.export`, `image.crop`, or `project.build`.

A capability declares:

- stable ID and version;
- input and output JSON Schemas;
- resource effects;
- safety and confirmation semantics;
- synchronous or Task-based execution;
- idempotency, cancellation, batching, and timeout hints;
- preview, undo, and grouping semantics;
- human and Agent bindings.

Example:

```yaml
id: note.update
version: 1.0.0
title: Update note
inputSchema:
  type: object
  required: [note, expectedRevision]
  properties:
    note: {type: string, format: uri}
    expectedRevision: {type: integer, minimum: 0}
    title: {type: string}
    body: {type: string}
outputSchema:
  $ref: '#/$defs/receipt'
effects:
  class: reversible-write
  reads: [note]
  writes: [note]
safety:
  risk: low
  confirmation: never
execution:
  mode: immediate
  idempotent: false
  cancellable: false
  batchable: false
transaction:
  undoable: true
  previewable: false
  groupable: true
bindings:
  human: [gui.note-save]
  cli: {command: hai-notes update}
  mcp: {tool: note_update}
```

### Capability rules

Human and Agent exposure need not be one-to-one. User workflows retain their established GUI interactions; Agent-only operations such as semantic inspection, review export, or batch orchestration may have no human binding and stay out of band. When both surfaces expose the same intent, they invoke the same domain implementation.

- IDs use lower-case dot-separated semantic names.
- The canonical action must not be named after a button, dialog, menu path, coordinate, or implementation class.
- Read-only actions declare `effects.class: read`.
- Mutating actions declare reads and writes, safety level, confirmation, and transaction semantics.
- Destructive or externally visible actions need explicit confirmation and compensation policy.
- Large payloads are referenced by Resource or Stream handles.
- Canonical capability IDs remain stable even if an MCP adapter groups or dynamically exposes tools to reduce model context.

## Resource

A Resource is an important typed application object identified by URI.

Examples:

```text
org.example.notes://notes/42
org.example.notes://context/current
org.example.notes://transactions/7f2a
org.example.video://tasks/render-83
```

A resource type declares a URI template, schema, mutability, revisioning, and content transport. Mutable collaborative resources should use monotonically increasing revisions or an equivalently strong version token.

State is authoritative in resources. Events only announce that state changed; consumers refetch the current resource when correctness matters.

## Context

Context is explicit shared working state, not hidden connection state. It can include the active document, selection, project, viewport, focused object, mode, and actor.

Contexts are resources. This keeps AI behavior deterministic across reconnects and allows people to inspect what context was shared.

Expose semantic context, not raw pixel state. Accessibility and screenshots are fallback and review surfaces, not the canonical domain model.

## Event

An Event announces something happened, for example `note.changed`, `selection.changed`, or `task.completed`.

Events declare a type, subject resource, data schema, and delivery expectation. The associated resource remains the source of truth. A consumer must recover by rereading resources after missed events.

CloudEvents-compatible envelopes are recommended but not required by HAI-App 0.1.

## Task

A Task represents long-running work. The initiating capability returns a Task resource promptly. The task exposes:

- state: queued, running, paused, completed, failed, cancelled;
- progress and phase;
- result or error;
- timestamps;
- cancellation and optional pause/resume capability IDs.

Do not keep an MCP or CLI request blocked for work that can be represented as a Task.

## Transaction and receipt

A Transaction groups meaningful state changes. A Receipt is the immutable record of an attempted capability invocation.

A receipt should include:

- ID and transaction URI;
- capability ID and actor;
- status;
- normalized inputs or safe input summary;
- output resource links;
- resources changed and before/after revisions;
- undo or compensation availability;
- warnings and errors;
- timestamps and optional trace identifiers.

If the original GUI already has undo or history, Agent-caused operations may appear there using the same neutral operation names as human operations. Do not add an Agent-specific history panel or expose transaction IDs in the GUI; actor-aware receipts remain available through the external review surfaces.

## Stream and data plane

A Stream handles ordered or high-frequency data such as terminal output, audio, video, compiler logs, model tokens, or sensor frames.

Control messages may use JSON. Bulk data must use declared data-plane transports where appropriate:

- in-process references;
- file or content-addressed object;
- Unix file descriptor;
- memory map or shared memory;
- pipe/socket stream;
- GPU-native resource handle;
- remote object or media stream.

The manifest declares `maxInlineBytes`. Payloads above that limit should be represented by a Resource or Stream reference.

## Extension

Extensions use reverse-DNS identifiers such as `org.blender.geometry` or `com.example.timeline`. An extension declares its version, schema or interface reference, compatibility policy, and optional plugin runtime.

Core capability and resource IDs must not be overloaded by an extension. Add namespaced types or bind to an explicit extension point.

## Review

The `reviewable` profile requires a deterministic semantic snapshot and an audit-bundle command. GUI applications expose at least one visual review path, but the review path stays out of band: CLI, Agent host, test harness, compositor capture, or generated artifacts. Migrated GUIs also provide original-interface baselines and parity comparisons through `interfaceContinuity`. A deterministic visual snapshot is the portable floor; native screenshots and accessibility snapshots are recommended additional outlets.

The review section declares:

- semantic snapshot command and output path;
- deterministic visual snapshot and optional native screenshot/accessibility snapshot commands;
- capability catalog command;
- state/resource snapshot command;
- receipt, event, and log paths;
- benchmark report paths;
- audit-bundle command.

The output must be understandable without reverse-engineering the GUI implementation.

## Conformance

Conformance has two layers:

1. JSON Schema validates structure and profile-required sections.
2. `scripts/validate_hai_app.py` checks semantic rules, bindings, uniqueness, revisioning, safety, GUI continuity, out-of-band surface separation, review commands, and referential integrity.

A project passes only when strict validation exits with code 0 and its declared review bundle can be regenerated.
