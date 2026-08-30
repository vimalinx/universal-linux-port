from __future__ import annotations

import copy
import fcntl
import json
import os
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .errors import NotFoundError, StaleResourceError, ValidationError


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def default_state_path() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "hai-notes" / "state.json"


def resource_uri(note_id: str) -> str:
    return f"hai-notes://notes/{note_id}"


class NotesApp:
    """Revisioned domain core shared by GUI, CLI and MCP adapters."""

    def __init__(self, state_path: Path | str | None = None) -> None:
        self.state_path = Path(state_path or os.environ.get("HAI_NOTES_STATE") or default_state_path()).expanduser().resolve()
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.lock_path = self.state_path.with_suffix(self.state_path.suffix + ".lock")
        self.events_path = self.state_path.parent / "events.jsonl"
        self.receipts_path = self.state_path.parent / "receipts.jsonl"
        if not self.state_path.exists():
            self._atomic_write(self._empty_state())

    @staticmethod
    def _empty_state() -> dict[str, Any]:
        return {
            "schema": "hai-notes-state/0.1",
            "revision": 0,
            "notes": {},
            "context": {"activeNote": None, "revision": 0},
            "transactions": [],
        }

    @contextmanager
    def _locked_state(self, write: bool = False) -> Iterator[dict[str, Any]]:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        with self.lock_path.open("a+") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            state = self._read_state()
            before = json.dumps(state, sort_keys=True, ensure_ascii=False)
            yield state
            after = json.dumps(state, sort_keys=True, ensure_ascii=False)
            if write and before != after:
                self._atomic_write(state)
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    def _read_state(self) -> dict[str, Any]:
        try:
            value = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValidationError(f"Cannot read state {self.state_path}: {exc}") from exc
        if not isinstance(value, dict) or value.get("schema") != "hai-notes-state/0.1":
            raise ValidationError("Unsupported or invalid state file")
        return value

    def _atomic_write(self, state: dict[str, Any]) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=self.state_path.name + ".", dir=self.state_path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(state, handle, indent=2, ensure_ascii=False, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.state_path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    @staticmethod
    def _validate_text(title: str, body: str) -> None:
        if not title.strip():
            raise ValidationError("title must not be empty")
        if len(title) > 200:
            raise ValidationError("title must be at most 200 characters")
        if len(body) > 1_000_000:
            raise ValidationError("body exceeds the 1,000,000 character reference-app limit")

    def _append_jsonl(self, path: Path, value: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n")

    def _event(self, event_type: str, subject: str, data: dict[str, Any]) -> dict[str, Any]:
        event = {
            "specversion": "1.0",
            "id": f"evt-{uuid.uuid4().hex}",
            "source": "hai-notes://app",
            "type": event_type,
            "subject": subject,
            "time": utc_now(),
            "data": data,
        }
        self._append_jsonl(self.events_path, event)
        return event

    def _receipt(
        self,
        *,
        capability: str,
        actor: str,
        resource: str,
        before: dict[str, Any] | None,
        after: dict[str, Any] | None,
        input_summary: dict[str, Any],
        undoable: bool = True,
    ) -> dict[str, Any]:
        transaction_id = f"tx-{uuid.uuid4().hex}"
        changed = {
            "uri": resource,
            "beforeRevision": before.get("revision") if before else None,
            "afterRevision": after.get("revision") if after else None,
        }
        receipt = {
            "schema": "hai-receipt/0.1",
            "id": transaction_id,
            "uri": f"hai-notes://transactions/{transaction_id}",
            "capability": capability,
            "actor": {"type": actor},
            "status": "completed",
            "inputs": input_summary,
            "outputs": [resource] if after is not None else [],
            "changedResources": [changed],
            "undo": {"available": undoable},
            "startedAt": utc_now(),
            "completedAt": utc_now(),
            "before": copy.deepcopy(before),
            "after": copy.deepcopy(after),
        }
        self._append_jsonl(self.receipts_path, receipt)
        return receipt

    @staticmethod
    def _public_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
        return {key: copy.deepcopy(value) for key, value in receipt.items() if key not in {"before", "after"}}

    def list_notes(self) -> dict[str, Any]:
        with self._locked_state() as state:
            notes = sorted(state["notes"].values(), key=lambda n: (n["updatedAt"], n["id"]), reverse=True)
            return {
                "uri": "hai-notes://notes",
                "revision": state["revision"],
                "items": [
                    {
                        "uri": resource_uri(note["id"]),
                        "id": note["id"],
                        "title": note["title"],
                        "revision": note["revision"],
                        "updatedAt": note["updatedAt"],
                    }
                    for note in notes
                ],
            }

    def get_note(self, note_id: str) -> dict[str, Any]:
        with self._locked_state() as state:
            note = state["notes"].get(note_id)
            if note is None:
                raise NotFoundError(f"note {note_id!r} does not exist")
            return {"uri": resource_uri(note_id), **copy.deepcopy(note)}

    def create_note(self, title: str, body: str = "", *, actor: str = "agent") -> dict[str, Any]:
        self._validate_text(title, body)
        now = utc_now()
        note_id = uuid.uuid4().hex[:12]
        note = {"id": note_id, "title": title.strip(), "body": body, "revision": 1, "createdAt": now, "updatedAt": now}
        with self._locked_state(write=True) as state:
            state["notes"][note_id] = note
            state["revision"] += 1
            before_context = copy.deepcopy(state["context"])
            state["context"] = {"activeNote": note_id, "revision": before_context["revision"] + 1}
            receipt = self._receipt(
                capability="note.create",
                actor=actor,
                resource=resource_uri(note_id),
                before=None,
                after=note,
                input_summary={"title": title.strip(), "bodyCharacters": len(body)},
            )
            state["transactions"].append(receipt)
            state["transactions"] = state["transactions"][-200:]
        self._event("note.changed", resource_uri(note_id), {"operation": "created", "revision": 1, "transaction": receipt["uri"]})
        self._event("context.changed", "hai-notes://context/current", {"activeNote": note_id, "transaction": receipt["uri"]})
        self._event("transaction.completed", receipt["uri"], {"capability": receipt["capability"], "status": receipt["status"]})
        return {"resource": {"uri": resource_uri(note_id), **copy.deepcopy(note)}, "receipt": self._public_receipt(receipt)}

    def update_note(
        self,
        note_id: str,
        expected_revision: int,
        *,
        title: str | None = None,
        body: str | None = None,
        actor: str = "agent",
    ) -> dict[str, Any]:
        with self._locked_state(write=True) as state:
            note = state["notes"].get(note_id)
            if note is None:
                raise NotFoundError(f"note {note_id!r} does not exist")
            if note["revision"] != expected_revision:
                raise StaleResourceError(resource_uri(note_id), expected_revision, note["revision"])
            new_title = note["title"] if title is None else title
            new_body = note["body"] if body is None else body
            self._validate_text(new_title, new_body)
            before = copy.deepcopy(note)
            note.update({"title": new_title.strip(), "body": new_body, "revision": note["revision"] + 1, "updatedAt": utc_now()})
            after = copy.deepcopy(note)
            state["revision"] += 1
            receipt = self._receipt(
                capability="note.update",
                actor=actor,
                resource=resource_uri(note_id),
                before=before,
                after=after,
                input_summary={"note": resource_uri(note_id), "expectedRevision": expected_revision, "titleChanged": title is not None, "bodyCharacters": len(new_body)},
            )
            state["transactions"].append(receipt)
            state["transactions"] = state["transactions"][-200:]
        self._event("note.changed", resource_uri(note_id), {"operation": "updated", "revision": after["revision"], "transaction": receipt["uri"]})
        self._event("transaction.completed", receipt["uri"], {"capability": receipt["capability"], "status": receipt["status"]})
        return {"resource": {"uri": resource_uri(note_id), **after}, "receipt": self._public_receipt(receipt)}

    def delete_note(self, note_id: str, expected_revision: int, *, actor: str = "agent") -> dict[str, Any]:
        with self._locked_state(write=True) as state:
            note = state["notes"].get(note_id)
            if note is None:
                raise NotFoundError(f"note {note_id!r} does not exist")
            if note["revision"] != expected_revision:
                raise StaleResourceError(resource_uri(note_id), expected_revision, note["revision"])
            before = copy.deepcopy(note)
            del state["notes"][note_id]
            state["revision"] += 1
            if state["context"].get("activeNote") == note_id:
                state["context"] = {"activeNote": None, "revision": state["context"]["revision"] + 1}
            receipt = self._receipt(
                capability="note.delete",
                actor=actor,
                resource=resource_uri(note_id),
                before=before,
                after=None,
                input_summary={"note": resource_uri(note_id), "expectedRevision": expected_revision},
            )
            state["transactions"].append(receipt)
            state["transactions"] = state["transactions"][-200:]
        self._event("note.changed", resource_uri(note_id), {"operation": "deleted", "deletedRevision": expected_revision, "transaction": receipt["uri"]})
        self._event("transaction.completed", receipt["uri"], {"capability": receipt["capability"], "status": receipt["status"]})
        return {"deleted": resource_uri(note_id), "receipt": self._public_receipt(receipt)}

    def get_context(self) -> dict[str, Any]:
        with self._locked_state() as state:
            return {"uri": "hai-notes://context/current", **copy.deepcopy(state["context"]), "stateRevision": state["revision"]}

    def activate_note(self, note_id: str | None, *, actor: str = "agent") -> dict[str, Any]:
        with self._locked_state(write=True) as state:
            if note_id is not None and note_id not in state["notes"]:
                raise NotFoundError(f"note {note_id!r} does not exist")
            before = copy.deepcopy(state["context"])
            state["context"] = {"activeNote": note_id, "revision": before["revision"] + 1}
            after = copy.deepcopy(state["context"])
            state["revision"] += 1
            receipt = self._receipt(
                capability="context.activate",
                actor=actor,
                resource="hai-notes://context/current",
                before=before,
                after=after,
                input_summary={"note": resource_uri(note_id) if note_id else None},
            )
            state["transactions"].append(receipt)
            state["transactions"] = state["transactions"][-200:]
        self._event("context.changed", "hai-notes://context/current", {"activeNote": note_id, "transaction": receipt["uri"]})
        self._event("transaction.completed", receipt["uri"], {"capability": receipt["capability"], "status": receipt["status"]})
        return {"resource": {"uri": "hai-notes://context/current", **after}, "receipt": self._public_receipt(receipt)}

    def get_transaction(self, transaction_id: str) -> dict[str, Any]:
        with self._locked_state() as state:
            for tx in state["transactions"]:
                if tx["id"] == transaction_id:
                    return self._public_receipt(tx)
        raise NotFoundError(f"transaction {transaction_id!r} does not exist")

    def undo(self, transaction_id: str, *, actor: str = "agent") -> dict[str, Any]:
        with self._locked_state(write=True) as state:
            original = next((tx for tx in state["transactions"] if tx["id"] == transaction_id), None)
            if original is None:
                raise NotFoundError(f"transaction {transaction_id!r} does not exist")
            if not original.get("undo", {}).get("available"):
                raise ValidationError(f"transaction {transaction_id!r} is not undoable")
            uri = original["changedResources"][0]["uri"]
            before = copy.deepcopy(original.get("before"))
            after = copy.deepcopy(original.get("after"))
            if uri.startswith("hai-notes://notes/"):
                note_id = uri.rsplit("/", 1)[-1]
                current = copy.deepcopy(state["notes"].get(note_id))
                expected_after_revision = after.get("revision") if after else None
                if after is None:
                    if current is not None:
                        raise StaleResourceError(uri, -1, current["revision"])
                    restored = before or {}
                    restored["revision"] = int(restored.get("revision", 0)) + 1
                    restored["updatedAt"] = utc_now()
                    state["notes"][note_id] = restored
                    new_value = copy.deepcopy(restored)
                elif before is None:
                    if current is None:
                        raise NotFoundError(f"created note {note_id!r} is already absent")
                    if current["revision"] != expected_after_revision:
                        raise StaleResourceError(uri, expected_after_revision, current["revision"])
                    del state["notes"][note_id]
                    new_value = None
                else:
                    if current is None:
                        raise NotFoundError(f"note {note_id!r} is absent")
                    if current["revision"] != expected_after_revision:
                        raise StaleResourceError(uri, expected_after_revision, current["revision"])
                    restored = before
                    restored["revision"] = current["revision"] + 1
                    restored["updatedAt"] = utc_now()
                    state["notes"][note_id] = restored
                    new_value = copy.deepcopy(restored)
            elif uri == "hai-notes://context/current":
                current = copy.deepcopy(state["context"])
                expected_after_revision = after.get("revision") if after else -1
                if current["revision"] != expected_after_revision:
                    raise StaleResourceError(uri, expected_after_revision, current["revision"])
                restored = before or {"activeNote": None, "revision": 0}
                restored["revision"] = current["revision"] + 1
                state["context"] = restored
                new_value = copy.deepcopy(restored)
            else:
                raise ValidationError(f"undo does not support resource {uri}")
            state["revision"] += 1
            receipt = self._receipt(
                capability="transaction.undo",
                actor=actor,
                resource=uri,
                before=current,
                after=new_value,
                input_summary={"transaction": original["uri"]},
                undoable=False,
            )
            original["undo"]["available"] = False
            original["undo"]["undoneBy"] = receipt["uri"]
            state["transactions"].append(receipt)
            state["transactions"] = state["transactions"][-200:]
        if uri.startswith("hai-notes://notes/"):
            self._event("note.changed", uri, {"operation": "undo", "transaction": receipt["uri"]})
        elif uri == "hai-notes://context/current":
            self._event("context.changed", uri, {"activeNote": new_value.get("activeNote") if isinstance(new_value, dict) else None, "transaction": receipt["uri"]})
        self._event("transaction.completed", receipt["uri"], {"capability": receipt["capability"], "status": receipt["status"], "undoOf": original["uri"]})
        return {"resource": new_value, "receipt": self._public_receipt(receipt)}

    def read_resource(self, uri: str) -> dict[str, Any]:
        if uri == "hai-notes://notes":
            return self.list_notes()
        if uri == "hai-notes://context/current":
            return self.get_context()
        if uri.startswith("hai-notes://notes/"):
            return self.get_note(uri.rsplit("/", 1)[-1])
        if uri.startswith("hai-notes://transactions/"):
            return self.get_transaction(uri.rsplit("/", 1)[-1])
        raise NotFoundError(f"resource {uri!r} does not exist")

    def semantic_snapshot(self, recent: int = 12) -> dict[str, Any]:
        with self._locked_state() as state:
            notes = sorted(state["notes"].values(), key=lambda n: n["updatedAt"], reverse=True)
            transactions = [self._public_receipt(tx) for tx in state["transactions"][-recent:]]
            return {
                "schema": "hai-semantic-snapshot/0.1",
                "application": {"id": "org.vimalinx.HAINotes", "version": "0.1.0"},
                "generatedAt": utc_now(),
                "state": {"uri": "hai-notes://notes", "revision": state["revision"], "count": len(notes)},
                "context": {"uri": "hai-notes://context/current", **copy.deepcopy(state["context"])},
                "resources": [
                    {
                        "uri": resource_uri(note["id"]),
                        "title": note["title"],
                        "revision": note["revision"],
                        "bodyCharacters": len(note["body"]),
                        "updatedAt": note["updatedAt"],
                    }
                    for note in notes
                ],
                "recentReceipts": transactions,
                "evidence": {
                    "stateFile": str(self.state_path),
                    "events": str(self.events_path),
                    "receipts": str(self.receipts_path),
                },
            }
