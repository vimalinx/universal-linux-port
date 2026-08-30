# Language and Performance Selection

Language choice is an engineering decision, not a ritual. Measure the original application, identify the dominant costs, then choose a stack that improves the product without creating unnecessary rewrite risk.

## Default tendencies, not mandates

| Situation | Strong default |
| --- | --- |
| New long-lived domain core | Rust |
| Existing high-quality C/C++ core | Preserve and modernize it |
| Electron application with reusable UI | Existing web UI + Tauri/Rust core |
| Lightweight new native GUI | Rust + Slint, or GTK when desktop integration dominates |
| Large professional widget application | Qt 6 with C++ and/or Rust core |
| GNOME-focused Linux application | GTK 4 with Rust or C |
| Media, codec, GPU, scientific kernel | Reuse optimized C/C++/CUDA/Vulkan libraries behind narrow interfaces |
| Scripting and user automation | Python or JavaScript outside hot paths |
| Sandboxed cross-language plugin | WIT/WASM Component Model where ecosystem support is adequate |

Rust is a useful default for new core code because it combines native performance, memory and thread safety, predictable latency, strong tooling, and good C/FFI and WASM paths. It is not automatically faster than optimized C++ and should not trigger a rewrite of mature native libraries without evidence.

A language or GUI-toolkit change is internal engineering freedom, not permission to redesign the product. Preserve the original GUI and interaction contract while replacing the machinery behind it. Performance goals should first be pursued through architecture, rendering, data movement, state management, and hot-path optimization rather than by removing or rearranging familiar human controls.

## Optimization order

The largest improvements usually come from:

1. removing unnecessary runtimes and process boundaries;
2. simplifying architecture and data ownership;
3. choosing better algorithms and data structures;
4. reducing copies, serialization and IPC;
5. improving locality and batching;
6. exploiting concurrency without oversubscription;
7. using vectorization, GPU, or specialized libraries where workloads justify it;
8. compiler and profile-guided optimization;
9. micro-level language changes.

An Electron-to-Tauri migration often saves startup time, memory, and package size primarily by removing a bundled browser and Node process, not because every line moved to Rust.

## Control plane and data plane

Keep HAI-App control messages small. Pass a URI or handle for large data.

Bad:

```json
{"pixelsBase64": "...33 MB per frame..."}
```

Good:

```json
{
  "frame": "org.example.video://buffers/91",
  "operation": "color.grade",
  "lut": "org.example.video://luts/8"
}
```

The resource metadata can declare a local file descriptor, memory map, shared-memory region, GPU handle, file, or stream endpoint. GUI and core may share an in-process object with no serialization at all.

## Baseline dimensions

Choose relevant metrics rather than measuring everything:

- cold and warm startup;
- idle and peak RSS;
- package/install size;
- interactive frame and input latency;
- throughput and p50/p95/p99 task latency;
- CPU time, I/O, wakeups and energy;
- large-project load/save time;
- output quality and determinism;
- scalability with cores, files, documents, frames, or records.

Use stable fixtures, fixed build modes, warm-up rules, repeated samples, and hardware/environment metadata.

## Performance contract

The manifest declares performance objectives and benchmark artifacts. Material regressions require an accepted trade-off entry. An application that gains correctness or accessibility at a small cost may be acceptable; an unexplained 4× slowdown is not.

Example objective:

```yaml
performance:
  objectives:
    - metric: startup.cold_ms
      direction: lower
      priority: high
      maxRegressionPercent: 5
    - metric: memory.idle_rss_mb
      direction: lower
      priority: high
      maxRegressionPercent: 10
  baseline: benchmarks/baseline.json
  current: benchmarks/current.json
  report: review/performance-report.md
```

Run:

```bash
python scripts/compare_benchmarks.py baseline.json current.json \
  --report review/performance-report.md --strict
```

## FFI and process boundaries

Prefer a narrow typed boundary around preserved native components. Avoid repeated conversion between C++, Rust, Python, JavaScript, and JSON on hot paths. Batch calls and preserve native representations.

Use a separate process when it improves fault isolation, privilege separation, codec safety, GPU ownership, or lifecycle management—not merely because two modules use different languages.

## Build modes

Benchmark release builds with production settings. Keep debug and sanitised builds for validation. Record compiler versions, optimization flags, CPU features, graphics backend, and runtime configuration in benchmark metadata.

## Agent integration overhead

Agent-native support should not make ordinary human use slower. Keep the GUI-to-core path native and direct. Start CLI/MCP adapters on demand or under the Agent host, avoid periodic screenshot/accessibility crawling, avoid an always-on network listener by default, and lazy-load optional Agent dependencies. Benchmark GUI startup and idle memory with Agent tooling absent as well as present.
