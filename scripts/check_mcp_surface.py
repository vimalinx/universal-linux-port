#!/usr/bin/env python3
"""Statically compare a Python MCPServer surface with HAI-App MCP bindings."""

from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
from typing import Any

from _common import load_structured


def decorator_kind(call: ast.Call) -> str | None:
    target = call.func
    if isinstance(target, ast.Attribute) and target.attr in {"tool", "resource"}:
        return target.attr
    return None


def constant_string(node: ast.AST | None) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def scan_server(source: Path) -> dict[str, Any]:
    tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
    tools: dict[str, dict[str, Any]] = {}
    resources: dict[str, dict[str, Any]] = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            if not isinstance(decorator, ast.Call):
                continue
            kind = decorator_kind(decorator)
            if kind == "tool":
                declared_name = None
                for keyword in decorator.keywords:
                    if keyword.arg == "name":
                        declared_name = constant_string(keyword.value)
                tool_name = declared_name or node.name
                tools[tool_name] = {"function": node.name, "line": node.lineno}
            elif kind == "resource":
                pattern = constant_string(decorator.args[0]) if decorator.args else None
                if pattern:
                    resources[pattern] = {"function": node.name, "line": node.lineno}
    return {"tools": tools, "resources": resources}


def expected_surface(manifest: dict[str, Any]) -> dict[str, set[str]]:
    tools: set[str] = set()
    for capability in manifest.get("capabilities", []):
        if not isinstance(capability, dict):
            continue
        binding = capability.get("bindings", {}).get("mcp") if isinstance(capability.get("bindings"), dict) else None
        if isinstance(binding, dict) and isinstance(binding.get("tool"), str):
            tools.add(binding["tool"])

    # A resource type need not be mapped to MCP, but URI templates are the canonical
    # candidates. The report distinguishes missing resources from missing tools.
    resources = {
        item["uriTemplate"]
        for item in manifest.get("resourceTypes", [])
        if isinstance(item, dict) and isinstance(item.get("uriTemplate"), str)
    }
    return {"tools": tools, "resources": resources}


def normalize_template(value: str) -> str:
    # HAI-App commonly uses {noteId}; Python handlers may use {note_id}. The URI
    # shape, not the local parameter spelling, is what matters here.
    import re

    return re.sub(r"\{[^{}]+\}", "{}", value)


def check(manifest_path: Path, server_path: Path) -> dict[str, Any]:
    manifest = load_structured(manifest_path)
    if not isinstance(manifest, dict):
        raise ValueError("manifest top level must be an object")
    actual = scan_server(server_path)
    expected = expected_surface(manifest)

    actual_tools = set(actual["tools"])
    missing_tools = sorted(expected["tools"] - actual_tools)
    extra_tools = sorted(actual_tools - expected["tools"])

    actual_resource_map = {normalize_template(item): item for item in actual["resources"]}
    expected_resource_map = {normalize_template(item): item for item in expected["resources"]}
    missing_resources = sorted(
        original for normalized, original in expected_resource_map.items() if normalized not in actual_resource_map
    )
    extra_resources = sorted(
        original for normalized, original in actual_resource_map.items() if normalized not in expected_resource_map
    )

    return {
        "ok": not missing_tools,
        "manifest": str(manifest_path),
        "server": str(server_path),
        "expectedTools": sorted(expected["tools"]),
        "actualTools": sorted(actual_tools),
        "missingTools": missing_tools,
        "extraTools": extra_tools,
        "expectedResources": sorted(expected["resources"]),
        "actualResources": sorted(actual["resources"]),
        "missingResources": missing_resources,
        "extraResources": extra_resources,
        "notes": [
            "Extra MCP tools are allowed when they provide adapter discovery or diagnostics rather than canonical domain capabilities."
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("server", type=Path)
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--require-all-resources", action="store_true")
    args = parser.parse_args()

    result = check(args.manifest.resolve(), args.server.resolve())
    if args.require_all_resources and result["missingResources"]:
        result["ok"] = False
    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"MCP tools: {len(result['actualTools'])}; resources: {len(result['actualResources'])}")
        for item in result["missingTools"]:
            print(f"ERROR missing tool: {item}")
        for item in result["missingResources"]:
            print(f"WARNING missing resource: {item}")
        for item in result["extraTools"]:
            print(f"NOTE extra tool: {item}")
        print("PASS" if result["ok"] else "FAIL")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
