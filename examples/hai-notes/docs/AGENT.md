# HAI Notes Agent Guide

Use either the CLI or MCP surface. Both operate the same state used by the GUI, but they remain completely out of band: the human GUI contains no Agent controls, review button, actor metadata, or MCP dependency. The canonical capability IDs are defined in `hai-app.yaml`; adapter command names are transport bindings, not separate business operations.


## Surface separation

- Start the MCP server only from the Agent host when needed.
- Run review, screenshot, accessibility and audit commands from CLI/test tooling.
- Do not add Agent controls to `hai_notes.gui`.
- Human users see ordinary note state and ordinary undo; detailed Agent receipts remain in external JSONL and review outputs.
- No remote listener is enabled by default.

## State and concurrency

Important resources:

```text
hai-notes://notes
hai-notes://notes/{noteId}
hai-notes://context/current
hai-notes://transactions/{transactionId}
```

Every note includes a monotonic `revision`. Before updating or deleting a note, read it and pass that revision as `expected_revision` / `--expected-revision`. A concurrent human edit produces `STALE_RESOURCE`; reread the resource, reconcile intent, and retry deliberately. Never guess a new revision.

Mutating operations return a receipt containing:

- canonical capability ID;
- actor and completion status;
- changed resource URI;
- before/after revision numbers;
- transaction URI and undo availability.

Undo is allowed only while the affected resource still matches the original transaction's post-state. This prevents an old undo from erasing later human or Agent work.

## CLI discovery and examples

Set the source tree and an explicit state file:

```bash
export PYTHONPATH="$PWD/src"
STATE="$PWD/runtime/state.json"
```

Discover capabilities:

```bash
python -m hai_notes.cli --state "$STATE" capabilities --json
```

Create and inspect a note:

```bash
python -m hai_notes.cli --state "$STATE" create \
  --title 'Migration decision' \
  --body 'Prefer one domain core with GUI and Agent adapters.' \
  --json

python -m hai_notes.cli --state "$STATE" list --json
python -m hai_notes.cli --state "$STATE" get NOTE_ID --json
```

Revision-aware update:

```bash
python -m hai_notes.cli --state "$STATE" update NOTE_ID \
  --expected-revision 1 \
  --body 'Updated after rereading revision 1.' \
  --json
```

Shared context and undo:

```bash
python -m hai_notes.cli --state "$STATE" activate NOTE_ID --json
python -m hai_notes.cli --state "$STATE" context --json
python -m hai_notes.cli --state "$STATE" undo TRANSACTION_ID --json
```

Machine-review outputs:

```bash
python -m hai_notes.cli --state "$STATE" review-snapshot --json
python -m hai_notes.cli --state "$STATE" review-bundle --json
```

CLI errors are emitted as one structured JSON object on stderr and use a nonzero exit status.

## MCP server

Install the optional SDK and start stdio transport:

```bash
pip install -e '.[mcp]'
HAI_NOTES_STATE="$PWD/runtime/state.json" hai-notes-mcp
```

Generic MCP host configuration:

```json
{
  "command": "/absolute/path/to/.venv/bin/hai-notes-mcp",
  "env": {
    "HAI_NOTES_STATE": "/absolute/path/to/runtime/state.json"
  }
}
```

MCP tools:

```text
note_list
note_get
note_create
note_update
note_delete
context_get
context_activate
transaction_undo
review_snapshot
capability_catalog
```

MCP resources expose the same URIs listed above. Expected domain failures are returned as model-readable tool errors. Use `capability_catalog` or `hai-app.yaml` for full semantic discovery.

## Review policy

The default semantic snapshot includes note titles, URIs, revisions and body character counts, but omits note body text. This makes routine AI review useful without automatically copying private content into evidence bundles. Read a note resource only when its content is needed and authorized.
