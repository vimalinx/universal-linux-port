# Engineering Playbook

This is a collection of decision lenses, not a fixed migration workflow. The active Agent chooses what is useful for the target.

## Optimize for the product, not the artifact

The source artifact may be a PE executable, MSI, app bundle, Electron package, .NET assembly, Java archive, Python freezer, native library, service, driver, or a mixed installation. Binary boundaries do not necessarily equal semantic component boundaries.

A single DLL may contain several domain components; several executables may form one component. Build the component model that helps implementation and validation, not one that merely mirrors files.

## Transformation choices

Use different choices per component:

- **Preserve:** retain portable source, data, schemas, web assets, or libraries.
- **Rebuild:** compile available source or recovered managed code for Linux.
- **Cross-port:** replace platform calls while preserving most native source.
- **Adapt:** add a Linux adapter or compatibility shim behind a stable domain interface.
- **Recover:** use decompilation, lifting, types, traces, and tests to reconstruct logic.
- **Reimplement:** reproduce useful behavior from observed specifications.
- **Encapsulate:** temporarily keep a Windows/macOS component behind Wine, VM, remote service, or compatibility runtime.
- **Replace:** use a mature Linux-native library or service with equivalent semantics.
- **Redesign:** use only when the user explicitly asks for a redesigned human interface. Internal architectural improvement does not require or imply GUI redesign.

A hybrid port is valid. Record which parts remain compatibility-backed and how they can be replaced later.

## Evidence and judgment

Tools report facts; the Agent interprets them. Useful evidence includes:

- package and runtime signatures;
- imports, exports, resources, strings, symbols, debug metadata;
- process, file, registry, IPC, network, audio, graphics, and hardware traces;
- accessibility trees and screenshots;
- configuration and data-file diffs;
- call graphs and decompiled functions;
- protocol captures and fixtures;
- user workflows and expected outputs;
- baseline performance measurements.

Do not collect evidence merely because a tool exists. Ask what uncertainty blocks a reliable decision, then choose a low-risk, high-information observation.

## Behavioral oracle

When safe and authorized, turn the original application into an oracle:

1. Define a meaningful user scenario.
2. Prepare deterministic input fixtures and environment.
3. Capture semantic actions, files, resources, UI states, timings, and outputs.
4. Run the same scenario against the Linux implementation.
5. Compare behavior at the right level: exact bytes, structured data, image/audio similarity, protocol effects, or user-visible workflow.

Do not overfit to irrelevant quirks. Preserve behavior that users, integrations, or data formats depend upon.

## Early vertical slices

A useful early slice connects:

```text
GUI action ─┐
CLI/MCP call ├─> one domain capability ─> resource change ─> receipt/event ─> review evidence
```

This proves the architecture before a large rewrite accumulates untestable code.

## Managed and packaged applications

For Electron, .NET, Java, Python, and other packaged runtimes, inspect the application payload before reversing the launcher or runtime. Common high-return moves include:

- reuse the web UI while replacing Electron/Node backend boundaries;
- recover IL or bytecode and replace platform-specific libraries;
- unpack Python or Java application resources;
- isolate native addons for targeted porting;
- replace updater, notification, registry, shell, and service integrations with Linux equivalents.

## Native applications

For native Win32/macOS code:

- identify portable library code versus platform orchestration;
- recover type and data-format semantics before renaming every function;
- correlate static call graphs with runtime traces;
- use function- or module-level replacement when a complete rewrite is unnecessary;
- retain optimized C/C++ libraries when they remain suitable;
- design Linux platform adapters around semantic interfaces, not one-for-one syscall wrappers.

## GUI preservation and reconstruction

Recover user intent for the Agent-facing semantic API, but preserve the established widget-level human experience. An export dialog should map internally to a typed `document.export` capability; that does not mean the dialog should be removed, relocated, renamed, or visually redesigned.

A toolkit change is an implementation choice, not permission to change the GUI. Preserve visual identity, information architecture, spatial layout, interaction density, terminology, shortcuts, window behavior, and workflow order by default. Reimplementation is not redesign, and AI-native does not mean adding visible AI chrome.

Only deviate when the user explicitly requests a redesign or when a minimal change is required by Linux platform constraints, accessibility, security, law, a demonstrated bug, or technical impossibility. Record every deviation and compare the original and rewritten interface using `interfaceContinuity`. Keep Agent control, review, approval, and diagnostic surfaces outside the GUI through `surfaceSeparation`; do not add Agent chrome as a convenience. Read `gui-fidelity.md` before GUI work.

Accessibility metadata, keyboard operation, high-DPI behavior, Wayland behavior, focus, and externally generated review capture belong in the acceptance criteria. Improvements in these areas should preserve the product's established identity and workflow unless an explicit change is authorized. Review capture must not require a new button or panel in the original GUI.

## Data compatibility

Determine which compatibility level matters:

- read old data only;
- read and write old data;
- lossless round-trip;
- migration to a new documented format;
- interoperable exchange with the original application;
- preservation of metadata, IDs, timestamps, and ordering.

Never silently migrate irreplaceable user data without backup, validation, and a rollback path.

## Stopping conditions

The Agent decides when evidence is sufficient, but completion is constrained by the HAI-App gate. Mark unknowns explicitly. It is acceptable to ship a documented compatibility-backed component; it is not acceptable to describe an unverified behavior as native parity.
