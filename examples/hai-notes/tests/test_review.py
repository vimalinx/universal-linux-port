from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from hai_notes.core import NotesApp
from hai_notes.review import benchmark, generate_snapshot


PROJECT = Path(__file__).resolve().parents[1]


class ReviewTests(unittest.TestCase):
    def test_semantic_and_visual_snapshot_are_regenerable(self) -> None:
        with tempfile.TemporaryDirectory(prefix="hai-notes-review-") as temp:
            root = Path(temp)
            app = NotesApp(root / "state.json")
            app.create_note("Reviewable", "body omitted from semantic review")
            result = generate_snapshot(app, root / "snapshot.json", root / "snapshot.svg")
            snapshot = json.loads((root / "snapshot.json").read_text(encoding="utf-8"))
            visual = (root / "snapshot.svg").read_text(encoding="utf-8")
            self.assertEqual(result["stateRevision"], snapshot["state"]["revision"])
            self.assertIn("HAI Notes · Review Snapshot", visual)
            self.assertNotIn("body omitted from semantic review", json.dumps(snapshot))

    def test_benchmark_has_declared_metrics(self) -> None:
        with tempfile.TemporaryDirectory(prefix="hai-notes-bench-test-") as temp:
            output = Path(temp) / "current.json"
            result = benchmark(PROJECT, output, iterations=3)
            self.assertTrue(output.exists())
            self.assertEqual(
                set(result["metrics"]),
                {"startup.core_init_ms", "operations.roundtrip_ms", "package.source_kb"},
            )
            self.assertGreater(result["metrics"]["package.source_kb"]["value"], 0)


if __name__ == "__main__":
    unittest.main()
