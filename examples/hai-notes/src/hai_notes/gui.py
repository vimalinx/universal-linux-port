from __future__ import annotations

import argparse
import json
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from .core import NotesApp
from .errors import HAINotesError


class NotesWindow:
    def __init__(self, root: tk.Tk, app: NotesApp) -> None:
        self.root = root
        self.app = app
        self.current_id: str | None = None
        self.current_revision: int | None = None
        self.collection_revision = -1
        self.row_ids: list[str] = []

        root.minsize(820, 520)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)

        sidebar = ttk.Frame(root, padding=10)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.rowconfigure(1, weight=1)
        ttk.Label(sidebar, text="Notes", font=("Sans", 16, "bold")).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))
        self.listbox = tk.Listbox(sidebar, width=30, exportselection=False)
        self.listbox.grid(row=1, column=0, columnspan=3, sticky="nsew")
        self.listbox.bind("<<ListboxSelect>>", self.on_select)
        ttk.Button(sidebar, text="New", command=self.new_note).grid(row=2, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(sidebar, text="Delete", command=self.delete_note).grid(row=2, column=1, sticky="ew", padx=6, pady=(8, 0))
        ttk.Button(sidebar, text="Undo", command=self.undo_last).grid(row=2, column=2, sticky="ew", pady=(8, 0))

        editor = ttk.Frame(root, padding=(4, 10, 10, 10))
        editor.grid(row=0, column=1, sticky="nsew")
        editor.columnconfigure(0, weight=1)
        editor.rowconfigure(2, weight=1)
        ttk.Label(editor, text="Title").grid(row=0, column=0, sticky="w")
        self.title_var = tk.StringVar()
        self.title_entry = ttk.Entry(editor, textvariable=self.title_var)
        self.title_entry.grid(row=1, column=0, sticky="ew", pady=(4, 10))
        self.body = tk.Text(editor, wrap="word", undo=True)
        self.body.grid(row=2, column=0, sticky="nsew")

        actions = ttk.Frame(editor)
        actions.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        ttk.Button(actions, text="Save", command=self.save_note).pack(side="left")
        ttk.Button(actions, text="Refresh", command=lambda: self.refresh(force=True)).pack(side="left", padx=8)
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(actions, textvariable=self.status_var).pack(side="right")

        try:
            self.current_id = self.app.get_context().get("activeNote")
        except Exception:
            self.current_id = None
        self.refresh(force=True)
        if self.current_id:
            try:
                self.load_note(self.current_id, activate=False)
            except Exception as exc:
                self.show_error(exc)
        self.root.after(1500, self.poll)

    def show_error(self, exc: Exception) -> None:
        if isinstance(exc, HAINotesError):
            message = json.dumps(exc.as_dict(), indent=2, ensure_ascii=False)
        else:
            message = str(exc)
        messagebox.showerror("HAI Notes", message, parent=self.root)
        self.status_var.set("Operation failed")

    def refresh(self, force: bool = False) -> None:
        try:
            collection = self.app.list_notes()
            if not force and collection["revision"] == self.collection_revision:
                return
            selected = self.current_id
            self.collection_revision = collection["revision"]
            self.row_ids = [item["id"] for item in collection["items"]]
            self.listbox.delete(0, tk.END)
            for item in collection["items"]:
                marker = "●" if item["id"] == selected else " "
                self.listbox.insert(tk.END, f"{marker} {item['title']}")
            if selected in self.row_ids:
                index = self.row_ids.index(selected)
                self.listbox.selection_set(index)
                self.listbox.see(index)
            elif selected is not None:
                self.new_note(clear_status=False)
            self.status_var.set(f"{len(self.row_ids)} notes")
        except Exception as exc:
            self.show_error(exc)

    def poll(self) -> None:
        self.refresh()
        self.root.after(1500, self.poll)

    def load_note(self, note_id: str, *, activate: bool) -> None:
        note = self.app.get_note(note_id)
        self.current_id = note_id
        self.current_revision = note["revision"]
        self.title_var.set(note["title"])
        self.body.delete("1.0", tk.END)
        self.body.insert("1.0", note["body"])
        if activate:
            self.app.activate_note(note_id, actor="human")
            self.status_var.set("Ready")
        else:
            self.status_var.set("Ready")

    def on_select(self, _event: object = None) -> None:
        selection = self.listbox.curselection()
        if not selection:
            return
        note_id = self.row_ids[selection[0]]
        try:
            self.load_note(note_id, activate=True)
        except Exception as exc:
            self.show_error(exc)

    def new_note(self, clear_status: bool = True) -> None:
        self.current_id = None
        self.current_revision = None
        self.title_var.set("")
        self.body.delete("1.0", tk.END)
        self.listbox.selection_clear(0, tk.END)
        self.title_entry.focus_set()
        if clear_status:
            self.status_var.set("New note · save to create")

    def save_note(self) -> None:
        title = self.title_var.get()
        body = self.body.get("1.0", "end-1c")
        try:
            if self.current_id is None:
                result = self.app.create_note(title, body, actor="human")
            else:
                assert self.current_revision is not None
                result = self.app.update_note(
                    self.current_id,
                    self.current_revision,
                    title=title,
                    body=body,
                    actor="human",
                )
            resource = result["resource"]
            self.current_id = resource["id"]
            self.current_revision = resource["revision"]
            self.status_var.set("Saved")
            self.refresh(force=True)
        except Exception as exc:
            self.show_error(exc)

    def delete_note(self) -> None:
        if self.current_id is None or self.current_revision is None:
            return
        if not messagebox.askyesno("Delete note", "Delete this note? The transaction can be undone until the resource diverges.", parent=self.root):
            return
        try:
            result = self.app.delete_note(self.current_id, self.current_revision, actor="human")
            self.new_note(clear_status=False)
            self.status_var.set("Deleted")
            self.refresh(force=True)
        except Exception as exc:
            self.show_error(exc)

    def undo_last(self) -> None:
        try:
            snapshot = self.app.semantic_snapshot(recent=20)
            transaction = next((tx for tx in reversed(snapshot["recentReceipts"]) if tx.get("undo", {}).get("available")), None)
            if not transaction:
                self.status_var.set("No undoable transaction")
                return
            self.app.undo(transaction["id"], actor="human")
            self.status_var.set("Undone")
            self.refresh(force=True)
            context = self.app.get_context()
            if context.get("activeNote"):
                self.current_id = context["activeNote"]
        except Exception as exc:
            self.show_error(exc)


def run_gui(app: NotesApp, title: str = "HAI Notes") -> None:
    root = tk.Tk()
    root.title(title)
    try:
        ttk.Style(root).theme_use("clam")
    except tk.TclError:
        pass
    NotesWindow(root, app)
    root.mainloop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="HAI Notes GUI")
    parser.add_argument("--state", type=Path)
    parser.add_argument("--title", default="HAI Notes")
    args = parser.parse_args(argv)
    run_gui(NotesApp(args.state), title=args.title)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
