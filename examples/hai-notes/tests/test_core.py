from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from hai_notes.core import NotesApp
from hai_notes.errors import NotFoundError, StaleResourceError


class NotesCoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="hai-notes-test-")
        self.state = Path(self.temp.name) / "state.json"
        self.app = NotesApp(self.state)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_shared_core_revision_conflict_and_receipts(self) -> None:
        created = self.app.create_note("Shared", "first", actor="human")
        note = created["resource"]
        self.assertEqual(note["revision"], 1)
        self.assertEqual(created["receipt"]["capability"], "note.create")
        self.assertTrue(created["receipt"]["undo"]["available"])

        agent_view = NotesApp(self.state)
        updated = agent_view.update_note(note["id"], 1, body="agent update", actor="agent")
        self.assertEqual(updated["resource"]["revision"], 2)
        self.assertEqual(self.app.get_note(note["id"])["body"], "agent update")

        with self.assertRaises(StaleResourceError) as stale:
            self.app.update_note(note["id"], 1, body="stale human update", actor="human")
        self.assertEqual(stale.exception.current, 2)

        undone = self.app.undo(updated["receipt"]["id"], actor="human")
        self.assertEqual(undone["resource"]["body"], "first")
        self.assertEqual(undone["resource"]["revision"], 3)
        self.assertFalse(self.app.get_transaction(updated["receipt"]["id"])["undo"]["available"])

    def test_delete_and_undo_restore_resource(self) -> None:
        created = self.app.create_note("Delete me", "restorable")
        note = created["resource"]
        deleted = self.app.delete_note(note["id"], note["revision"])
        with self.assertRaises(NotFoundError):
            self.app.get_note(note["id"])
        restored = self.app.undo(deleted["receipt"]["id"])
        self.assertEqual(restored["resource"]["body"], "restorable")
        self.assertGreater(restored["resource"]["revision"], note["revision"])

    def test_semantic_snapshot_redacts_body_and_events_are_declared(self) -> None:
        secret = "this body should not be copied into routine review evidence"
        created = self.app.create_note("Private title", secret)
        self.app.activate_note(created["resource"]["id"])
        snapshot = self.app.semantic_snapshot()
        encoded = json.dumps(snapshot, ensure_ascii=False)
        self.assertNotIn(secret, encoded)
        self.assertIn("bodyCharacters", encoded)

        event_types = {
            json.loads(line)["type"]
            for line in self.app.events_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        }
        self.assertTrue(event_types)
        self.assertLessEqual(event_types, {"note.changed", "context.changed", "transaction.completed"})

    def test_resource_reads_and_context(self) -> None:
        created = self.app.create_note("Resource", "body")
        note_id = created["resource"]["id"]
        self.assertEqual(self.app.read_resource("hai-notes://notes")["items"][0]["id"], note_id)
        self.assertEqual(self.app.read_resource(f"hai-notes://notes/{note_id}")["body"], "body")
        self.assertEqual(self.app.read_resource("hai-notes://context/current")["activeNote"], note_id)
        self.assertEqual(
            self.app.read_resource(created["receipt"]["uri"])["capability"],
            "note.create",
        )


if __name__ == "__main__":
    unittest.main()
