# Tool Catalog

Use tools as instruments. Availability, target architecture, licensing, and sandbox constraints vary by environment.

Run:

```bash
python scripts/toolbox_status.py --json
python scripts/inspect_artifact.py TARGET --output evidence/artifact.json
```

## Intake and packaging

- `file`, `readelf`, `objdump`, `nm`, `ldd`, `otool`, `dumpbin`
- Detect It Easy, TrID, `pefile`, `lief`
- `7z`, `unzip`, `asar`, MSI extractors, AppImage tools
- Syft for SBOM and dependency inventory
- SPDX and CycloneDX tooling

## Managed and packaged runtimes

- Electron/ASAR tools and package metadata
- ILSpy, dnSpyEx, `ildasm`, `dotnet` metadata tools
- JADX for JVM/Android artifacts where applicable
- Python freezer unpackers and bytecode tools
- Java archive and classfile tooling

## Static reverse engineering

- Ghidra and headless Ghidra integrations
- rev.ng for model-based lifting and recompilable representations
- Binary Ninja, IDA, radare2/rizin, angr where available
- capa-style capability rules for locating evidence
- `strings`, symbol and relocation tools for inexpensive triage

## Dynamic observation

- Wine/Proton with isolated prefixes
- Frida for function/API instrumentation
- Qiling or Unicorn-based emulation
- `strace`, `ltrace`, eBPF tools, `perf`, process monitors
- filesystem snapshots and diffs
- registry snapshots inside isolated Wine prefixes
- network capture in an authorized sandbox
- accessibility inspection and deterministic GUI automation

Unknown software should not be executed directly on the host. Prefer a disposable VM, isolated container where technically sufficient, or a tightly constrained compatibility prefix. Treat anti-analysis behavior as a safety signal, not a challenge to bypass controls.

## Build and implementation

- GCC/Clang, Rust/Cargo, CMake/Meson/Ninja
- Qt 6, GTK 4, Slint, Tauri, web frontends
- FFmpeg, GStreamer, OpenCV, Vulkan, OpenGL, PipeWire and mature native libraries
- cbindgen, CXX, bindgen, pybind11 and stable FFI boundaries
- WASI/WIT/Component Model tools for sandboxed plugins when appropriate

## Validation

- unit, property, integration, replay, and differential tests
- Playwright or native GUI automation
- image similarity, structured-data comparison, audio/video metrics
- ASan, UBSan, TSan, Valgrind, Miri, fuzzers
- `hyperfine`, `perf`, heap profilers and application-specific benchmarks
- Flatpak validators, desktop-file validators and AppStream tools

## Review and observability

- semantic resource snapshots emitted by the application
- capability catalogs and generated CLI/MCP documentation
- receipts, transactions and event logs
- screenshots via `grim`, `gnome-screenshot`, Spectacle, `scrot`, or ImageMagick
- OpenTelemetry traces where operationally useful
- reproducible review bundles assembled by `build_review_bundle.py`

## Included scripts are intentionally modest

The bundled scripts provide portable, inspectable foundations. They do not replace expert tools or decide a migration strategy. Add project-specific wrappers to the working tree when they make repeated observations safer or more reproducible.
