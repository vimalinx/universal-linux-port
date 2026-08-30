# HAI Notes Reference Application

HAI Notes is the executable reference for **HAI-App 0.1**. It is intentionally small, but it closes the architectural loop:

- a person uses a clean Tk GUI containing no Agent or review controls;
- an Agent uses structured CLI commands or an on-demand MCP server outside that GUI;
- GUI, CLI and MCP call the same `NotesApp` domain core;
- mutable resources carry monotonic revisions;
- stale Agent writes are rejected instead of overwriting human edits;
- meaningful writes return receipts and support conflict-safe undo;
- semantic state, a deterministic visual snapshot, event logs, tests and benchmarks can be regenerated for review.

The Python/Tk stack is only a portable reference implementation. The Universal Linux Port Skill normally recommends Rust, C++, Qt, Slint, Tauri, GTK or another stack according to the target application's constraints.

## Run from source

```bash
cd examples/hai-notes
python -m venv .venv
source .venv/bin/activate
pip install -e .

hai-notes gui
```

MCP support uses the current official Python SDK v2 and is an optional extra:

```bash
pip install -e '.[mcp]'
hai-notes-mcp
```

All source commands can also run without installation:

```bash
export PYTHONPATH="$PWD/src"
python -m hai_notes.cli --state runtime/state.json capabilities --json
python -m hai_notes.cli --state runtime/state.json create \
  --title 'Human + Agent' --body 'One shared core.' --json
python -m hai_notes.cli --state runtime/state.json list --json
python -m hai_notes.gui --state runtime/state.json
```

## Review the application

Generate semantic and visual state:

```bash
python -m hai_notes.cli --state runtime/state.json review-snapshot --json
```

Run tests and benchmark comparison:

```bash
python -m hai_notes.cli --state runtime/state.json self-test --json
python -m hai_notes.cli --state runtime/state.json benchmark \
  --compare benchmarks/baseline.json --json
```

Generate the complete audit bundle:

```bash
python -m hai_notes.cli --state runtime/state.json review-bundle --json
```

The deterministic `review/snapshot.svg` is available in headless environments. Review generation is deliberately external: the GUI contains no review button. A native compositor screenshot can additionally be captured with the Skill's `scripts/capture_window.py` while the unchanged GUI is open. In CI/X11, the real GUI can be launched and captured headlessly with:

```bash
PYTHONPATH=src xvfb-run -a python -m hai_notes.gui_capture \
  --state runtime/state.json --output review/gui-screenshot.png
```

## Architecture

```text
Tk GUI ─────────────┐
CLI ────────────────┼──> NotesApp domain core ──> local revisioned state
MCP tools/resources ┘                │
                                     ├── events.jsonl
                                     ├── receipts.jsonl
                                     └── semantic/visual review outputs
```

The GUI never calls MCP and never exposes MCP/review controls. MCP is an on-demand Agent adapter, not the application's internal architecture or a visible part of the human product.

Read `docs/AGENT.md` for the canonical capability and resource workflow.
