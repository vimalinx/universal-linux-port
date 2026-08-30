# Linux Integration

A migrated application should behave like a Linux application rather than a Windows bundle hidden behind a launcher.

## Files and state

Follow XDG base directories:

- configuration in `$XDG_CONFIG_HOME`;
- mutable data in `$XDG_DATA_HOME`;
- caches in `$XDG_CACHE_HOME`;
- runtime sockets and transient state in `$XDG_RUNTIME_DIR`;
- user-selected documents at their explicit locations.

Document migrations from registry, AppData, plist, or application-bundle paths. Preserve backups and rollback for user data.

## Desktop integration

Provide as relevant:

- a reverse-DNS application ID;
- `.desktop` entry with a compatible `Exec` command;
- AppStream metadata and icons;
- MIME associations and URI handlers;
- keyboard shortcuts and desktop actions;
- D-Bus activation where implemented;
- notifications through standard desktop services;
- portals for file selection, opening URIs, screenshots, printing, camera and other sandbox-sensitive access.

## Packaging

Choose packaging based on user and distribution goals:

- native packages for deep integration and managed fleets;
- Flatpak for sandboxing and cross-distribution desktop delivery;
- AppImage for portable single-file distribution where appropriate;
- source or container packages for developer tools and services.

Do not use broad filesystem/device permissions when a portal or narrow permission is sufficient. Record sandbox limitations in the HAI-App manifest and Agent documentation.

## Services and IPC

Map Windows Services, COM, named pipes and background helpers to semantic Linux architecture. Possible implementations include systemd user services, D-Bus, Unix sockets, in-process components, or explicit workers. Do not reproduce platform complexity without a product need.

## Graphics, audio and input

Prefer current Linux stacks and mature cross-platform libraries. Test Wayland and XWayland behavior where relevant, high DPI, fractional scaling, multiple monitors, clipboard, drag-and-drop, input methods, PipeWire audio/video capture, and GPU fallback paths.

## Packaging acceptance

At minimum verify:

- clean installation and removal;
- first launch without a development checkout;
- desktop/menu launch;
- file and URI opening where declared;
- user-data persistence across upgrades;
- no writes outside declared locations;
- MCP/CLI entrypoints resolve in the installed environment;
- review and diagnostic commands work after packaging.

## Agent adapter lifecycle

Do not auto-start MCP servers, remote listeners, screenshot loops, or Agent-specific companion windows with the human GUI. Prefer stdio launched by the Agent host, a user-activated CLI, a local Unix socket, or another on-demand adapter. A separate inspector may be packaged as its own desktop entry, but it remains optional and never changes or overlays the original application window.
