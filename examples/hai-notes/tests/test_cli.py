from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]


class CLITests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="hai-notes-cli-")
        self.state = Path(self.temp.name) / "state.json"
        self.env = os.environ.copy()
        self.env["PYTHONPATH"] = str(PROJECT / "src") + (
            os.pathsep + self.env["PYTHONPATH"] if self.env.get("PYTHONPATH") else ""
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def run_cli(self, *args: str, expected: int = 0) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            [sys.executable, "-m", "hai_notes.cli", "--state", str(self.state), *args],
            cwd=PROJECT,
            env=self.env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
        )
        self.assertEqual(result.returncode, expected, msg=f"stdout={result.stdout}\nstderr={result.stderr}")
        return result

    def test_cli_lifecycle_and_structured_error(self) -> None:
        created = json.loads(
            self.run_cli("create", "--title", "CLI note", "--body", "body", "--json").stdout
        )
        note = created["resource"]
        listed = json.loads(self.run_cli("list", "--json").stdout)
        self.assertEqual(listed["items"][0]["id"], note["id"])

        updated = json.loads(
            self.run_cli(
                "update",
                note["id"],
                "--expected-revision",
                "1",
                "--body",
                "updated",
                "--json",
            ).stdout
        )
        self.assertEqual(updated["resource"]["revision"], 2)

        stale = self.run_cli(
            "update",
            note["id"],
            "--expected-revision",
            "1",
            "--body",
            "must fail",
            "--json",
            expected=2,
        )
        error = json.loads(stale.stderr)
        self.assertEqual(error["error"], "STALE_RESOURCE")
        self.assertEqual(error["currentRevision"], 2)

    def test_capability_discovery_is_machine_readable(self) -> None:
        catalog = json.loads(self.run_cli("capabilities", "--json").stdout)
        ids = {item["id"] for item in catalog["capabilities"]}
        self.assertIn("review.snapshot", ids)
        self.assertIn("note.update", ids)


if __name__ == "__main__":
    unittest.main()
