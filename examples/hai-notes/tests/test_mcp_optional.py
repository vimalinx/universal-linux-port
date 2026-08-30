from __future__ import annotations

import asyncio
import importlib
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path


def mcp_v2_api_available() -> bool:
    """Return true only for the optional SDK generation this example targets."""
    if importlib.util.find_spec("mcp") is None:
        return False
    try:
        module = importlib.import_module("mcp")
        server = importlib.import_module("mcp.server")
    except ImportError:
        return False
    return hasattr(module, "Client") and hasattr(server, "MCPServer")


@unittest.skipUnless(mcp_v2_api_available(), "optional MCP SDK v2 API is not installed")
class MCPIntegrationTests(unittest.TestCase):
    def test_in_memory_client_discovers_calls_and_reads(self) -> None:
        async def scenario() -> None:
            from mcp import Client
            from hai_notes.mcp_server import mcp

            with tempfile.TemporaryDirectory(prefix="hai-notes-mcp-") as temp:
                old = os.environ.get("HAI_NOTES_STATE")
                os.environ["HAI_NOTES_STATE"] = str(Path(temp) / "state.json")
                try:
                    async with Client(mcp) as client:
                        tools = await client.list_tools()
                        names = {tool.name for tool in tools}
                        self.assertIn("note_create", names)
                        self.assertIn("review_snapshot", names)

                        created = await client.call_tool("note_create", {"title": "MCP note", "body": "shared"})
                        self.assertFalse(created.is_error)
                        payload = created.structured_content
                        self.assertIsInstance(payload, dict)
                        resource = payload.get("result", payload)
                        note = resource["resource"]

                        read = await client.read_resource(f"hai-notes://notes/{note['id']}")
                        serialized = json.dumps(read, default=str, ensure_ascii=False)
                        self.assertIn("MCP note", serialized)
                finally:
                    if old is None:
                        os.environ.pop("HAI_NOTES_STATE", None)
                    else:
                        os.environ["HAI_NOTES_STATE"] = old

        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
