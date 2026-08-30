from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path

from hai_notes.contract import CAPABILITIES


PROJECT = Path(__file__).resolve().parents[1]


class ContractTests(unittest.TestCase):
    def test_manifest_catalog_and_adapter_bindings_match(self) -> None:
        manifest = json.loads((PROJECT / "hai-app.yaml").read_text(encoding="utf-8"))
        manifest_caps = {cap["id"]: cap for cap in manifest["capabilities"]}
        catalog_caps = {cap["id"]: cap for cap in CAPABILITIES}
        self.assertEqual(set(manifest_caps), set(catalog_caps))
        for cap_id, item in catalog_caps.items():
            binding = manifest_caps[cap_id]["bindings"]
            self.assertEqual(binding["mcp"]["tool"], item["mcp"])
            if item.get("human"):
                self.assertIn(item["human"], binding["human"])
            else:
                self.assertEqual(binding.get("human"), [])
            self.assertIn(item["cli"], binding["cli"]["command"])

    def test_gui_contains_no_agent_or_review_control_surface(self) -> None:
        source = (PROJECT / "src" / "hai_notes" / "gui.py").read_text(encoding="utf-8")
        forbidden = [
            "Review Snapshot",
            "review_snapshot",
            "mcp_server",
            "Agent panel",
            "AI assistant",
        ]
        for item in forbidden:
            self.assertNotIn(item, source)

    def test_mcp_source_declares_every_manifest_tool(self) -> None:
        manifest = json.loads((PROJECT / "hai-app.yaml").read_text(encoding="utf-8"))
        expected = {cap["bindings"]["mcp"]["tool"] for cap in manifest["capabilities"]}
        tree = ast.parse((PROJECT / "src" / "hai_notes" / "mcp_server.py").read_text(encoding="utf-8"))
        actual = set()
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                if (
                    isinstance(decorator, ast.Call)
                    and isinstance(decorator.func, ast.Attribute)
                    and decorator.func.attr == "tool"
                ):
                    actual.add(node.name)
        self.assertTrue(expected.issubset(actual), msg=f"missing={expected - actual}")


if __name__ == "__main__":
    unittest.main()
