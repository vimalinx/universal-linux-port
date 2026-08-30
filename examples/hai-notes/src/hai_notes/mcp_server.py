from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

try:
    from mcp.server import MCPServer
    from mcp.server.mcpserver.exceptions import ResourceNotFoundError, ToolError
except ImportError as exc:  # pragma: no cover - exercised by CLI error path when optional dependency absent
    raise RuntimeError("MCP support requires the optional dependency: pip install -e '.[mcp]'") from exc

from .contract import catalog
from .core import NotesApp
from .errors import HAINotesError, NotFoundError
from .review import generate_snapshot

mcp = MCPServer(
    "HAI Notes",
    instructions=(
        "Use resources for current state and revision tokens. Mutating tools return HAI receipts. "
        "Pass expected_revision on updates/deletes; reread after STALE_RESOURCE conflicts."
    ),
)


def app() -> NotesApp:
    return NotesApp(os.environ.get("HAI_NOTES_STATE"))


def tool_call(function: Any, /, *args: Any, **kwargs: Any) -> Any:
    """Convert expected domain failures into model-readable MCP tool errors."""
    try:
        return function(*args, **kwargs)
    except HAINotesError as exc:
        raise ToolError(json.dumps(exc.as_dict(), ensure_ascii=False)) from exc


def read_resource(uri: str) -> str:
    try:
        return json.dumps(app().read_resource(uri), ensure_ascii=False)
    except NotFoundError as exc:
        raise ResourceNotFoundError(str(exc)) from exc
    except HAINotesError as exc:
        raise ResourceNotFoundError(json.dumps(exc.as_dict(), ensure_ascii=False)) from exc


@mcp.tool(title="List notes")
def note_list() -> dict[str, Any]:
    """List note resources and current collection revision."""
    return tool_call(app().list_notes)


@mcp.tool(title="Read note")
def note_get(note_id: str) -> dict[str, Any]:
    """Read one note and its revision token."""
    return tool_call(app().get_note, note_id)


@mcp.tool(title="Create note")
def note_create(title: str, body: str = "") -> dict[str, Any]:
    """Create a note. Returns the resource and a reversible transaction receipt."""
    return tool_call(app().create_note, title, body, actor="agent")


@mcp.tool(title="Update note")
def note_update(
    note_id: str,
    expected_revision: int,
    title: str | None = None,
    body: str | None = None,
) -> dict[str, Any]:
    """Update a note only when expected_revision matches the current resource revision."""
    return tool_call(app().update_note, note_id, expected_revision, title=title, body=body, actor="agent")


@mcp.tool(title="Delete note")
def note_delete(note_id: str, expected_revision: int) -> dict[str, Any]:
    """Delete a note revision and return an undoable transaction receipt."""
    return tool_call(app().delete_note, note_id, expected_revision, actor="agent")


@mcp.tool(title="Read shared context")
def context_get() -> dict[str, Any]:
    """Read the explicit current human/Agent working context."""
    return tool_call(app().get_context)


@mcp.tool(title="Activate note")
def context_activate(note_id: str | None = None) -> dict[str, Any]:
    """Set or clear the shared active-note context."""
    return tool_call(app().activate_note, note_id, actor="agent")


@mcp.tool(title="Undo transaction")
def transaction_undo(transaction_id: str) -> dict[str, Any]:
    """Undo a transaction if the affected resource has not diverged."""
    return tool_call(app().undo, transaction_id, actor="agent")


@mcp.tool(title="Generate review snapshot")
def review_snapshot(
    json_output: str = "review/snapshot.json",
    svg_output: str = "review/snapshot.svg",
) -> dict[str, Any]:
    """Generate semantic JSON and deterministic visual SVG evidence for AI or human review."""
    return tool_call(generate_snapshot, app(), Path(json_output).resolve(), Path(svg_output).resolve())


@mcp.tool(title="Discover HAI capabilities")
def capability_catalog() -> dict[str, Any]:
    """Return canonical capability IDs and CLI/MCP/human bindings."""
    return catalog()


@mcp.resource("hai-notes://context/current", title="Current HAI Notes context")
def current_context_resource() -> str:
    return read_resource("hai-notes://context/current")


@mcp.resource("hai-notes://notes", title="HAI Notes collection")
def notes_collection_resource() -> str:
    return read_resource("hai-notes://notes")


@mcp.resource("hai-notes://notes/{note_id}", title="HAI Notes note resource")
def note_resource(note_id: str) -> str:
    return read_resource(f"hai-notes://notes/{note_id}")


@mcp.resource("hai-notes://transactions/{transaction_id}", title="HAI Notes transaction receipt")
def transaction_resource(transaction_id: str) -> str:
    return read_resource(f"hai-notes://transactions/{transaction_id}")


def run() -> None:
    # Never write diagnostics to stdout in stdio mode; it carries MCP messages.
    print("HAI Notes MCP server starting on stdio", file=sys.stderr)
    mcp.run(transport="stdio")


def main() -> int:
    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
