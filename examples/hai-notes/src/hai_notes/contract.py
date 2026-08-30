from __future__ import annotations

CAPABILITIES: list[dict[str, object]] = [
    {"id": "note.list", "title": "List notes", "effect": "read", "cli": "list", "mcp": "note_list", "human": "gui.note-list"},
    {"id": "note.get", "title": "Read note", "effect": "read", "cli": "get", "mcp": "note_get", "human": "gui.note-select"},
    {"id": "note.create", "title": "Create note", "effect": "reversible-write", "cli": "create", "mcp": "note_create", "human": "gui.note-new"},
    {"id": "note.update", "title": "Update note", "effect": "reversible-write", "cli": "update", "mcp": "note_update", "human": "gui.note-save"},
    {"id": "note.delete", "title": "Delete note", "effect": "reversible-write", "cli": "delete", "mcp": "note_delete", "human": "gui.note-delete"},
    {"id": "context.get", "title": "Read current context", "effect": "read", "cli": "context", "mcp": "context_get", "human": "gui.context-status"},
    {"id": "context.activate", "title": "Activate note", "effect": "reversible-write", "cli": "activate", "mcp": "context_activate", "human": "gui.note-select"},
    {"id": "transaction.undo", "title": "Undo transaction", "effect": "reversible-write", "cli": "undo", "mcp": "transaction_undo", "human": "gui.undo"},
    {"id": "review.snapshot", "title": "Generate review snapshot", "effect": "read", "cli": "review-snapshot", "mcp": "review_snapshot", "human": None},
]


def catalog() -> dict[str, object]:
    return {
        "schema": "hai-capability-catalog/0.1",
        "application": "org.vimalinx.HAINotes",
        "capabilities": CAPABILITIES,
        "resourcePatterns": [
            "hai-notes://notes",
            "hai-notes://notes/{noteId}",
            "hai-notes://context/current",
            "hai-notes://transactions/{transactionId}",
        ],
    }
