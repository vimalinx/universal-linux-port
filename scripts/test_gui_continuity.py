#!/usr/bin/env python3
"""Self-test strict GUI continuity and out-of-band Agent-surface guardrails."""

from __future__ import annotations

import copy
import json
import tempfile
from pathlib import Path
from typing import Any

from validate_hai_app import validate_manifest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples" / "hai-notes" / "hai-app.yaml"
SCHEMA = ROOT / "assets" / "schemas" / "hai-app.schema.json"

MANDATORY = [
    "visual-identity",
    "information-architecture",
    "spatial-layout",
    "interaction-patterns",
    "workflow-order",
    "terminology",
    "keyboard-shortcuts",
    "window-behavior",
    "feature-discoverability",
    "interaction-density",
    "agent-ui-absence",
]


def load() -> dict[str, Any]:
    return json.loads(SOURCE.read_text(encoding="utf-8"))


def migrated(base: dict[str, Any]) -> dict[str, Any]:
    value = copy.deepcopy(base)
    value["application"]["source"] = {
        "name": "Original GUI application",
        "platform": "windows",
        "version": "1.0.0",
        "migrationMode": "reimplement",
    }
    return value


def validate(value: dict[str, Any], directory: Path) -> dict[str, Any]:
    path = directory / "hai-app.yaml"
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    return validate_manifest(path, schema_path=SCHEMA, strict=True, project_root=directory)


def contains(result: dict[str, Any], phrase: str) -> bool:
    return any(phrase in item for item in result.get("errors", []))


def preserved_fixture(base: dict[str, Any]) -> dict[str, Any]:
    value = migrated(base)
    value["interfaceContinuity"] = {
        "mode": "preserve",
        "baseline": {"status": "captured", "references": ["original.png"]},
        "preserve": MANDATORY,
        "authorization": {"status": "not-required"},
        "deviations": [],
        "comparisons": [{
            "id": "gui.main",
            "scenario": "Main window",
            "baseline": "original.png",
            "candidate": "candidate.png",
            "methods": ["screenshot-side-by-side"],
            "result": "pending",
        }],
    }
    return value


def main() -> int:
    checks: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="hai-gui-continuity-") as temp:
        directory = Path(temp)
        base = load()
        (directory / "original.png").write_bytes(b"fixture")
        (directory / "candidate.png").write_bytes(b"fixture")

        missing = migrated(base)
        missing.pop("interfaceContinuity", None)
        result = validate(missing, directory)
        checks.append({
            "id": "reject-missing-continuity",
            "ok": not result["ok"] and contains(result, "GUI ports must declare"),
            "errors": result["errors"],
        })

        missing_separation = preserved_fixture(base)
        missing_separation["interfaceContinuity"]["comparisons"][0]["result"] = "pass"
        missing_separation.pop("surfaceSeparation", None)
        result = validate(missing_separation, directory)
        checks.append({
            "id": "reject-missing-surface-separation",
            "ok": not result["ok"] and contains(result, "must declare an out-of-band Agent surface boundary"),
            "errors": result["errors"],
        })

        bypass = migrated(base)
        bypass["interfaceContinuity"] = {
            "mode": "new-application",
            "baseline": {"status": "not-applicable", "reason": "Attempted bypass"},
            "preserve": [],
            "deviations": [],
            "comparisons": [],
        }
        result = validate(bypass, directory)
        checks.append({
            "id": "reject-new-application-bypass",
            "ok": not result["ok"] and contains(result, "cannot use new-application"),
            "errors": result["errors"],
        })

        redesign = migrated(base)
        redesign["interfaceContinuity"] = {
            "mode": "approved-redesign",
            "baseline": {"status": "unavailable", "reason": "Fixture"},
            "preserve": [],
            "deviations": [],
            "comparisons": [],
        }
        result = validate(redesign, directory)
        checks.append({
            "id": "reject-unauthorized-redesign",
            "ok": not result["ok"] and contains(result, "explicit user authorization"),
            "errors": result["errors"],
        })

        intrusive = preserved_fixture(base)
        intrusive["interfaceContinuity"]["comparisons"][0]["result"] = "pass"
        intrusive["surfaceSeparation"]["humanGuiAdditions"] = [{
            "id": "agent.review.panel",
            "kind": "panel",
            "description": "Visible Agent review panel",
            "authorizationReference": "none",
        }]
        result = validate(intrusive, directory)
        checks.append({
            "id": "reject-agent-chrome-in-human-gui",
            "ok": not result["ok"] and contains(result, "must not add Agent-specific"),
            "errors": result["errors"],
        })

        embedded_review = preserved_fixture(base)
        embedded_review["interfaceContinuity"]["comparisons"][0]["result"] = "pass"
        embedded_review["surfaceSeparation"]["reviewLocations"] = ["human-gui"]
        result = validate(embedded_review, directory)
        checks.append({
            "id": "reject-human-gui-as-agent-review-surface",
            "ok": not result["ok"] and contains(result, "cannot use the human GUI"),
            "errors": result["errors"],
        })

        integrated = preserved_fixture(base)
        integrated["interfaceContinuity"]["comparisons"][0]["result"] = "pass"
        integrated["surfaceSeparation"] = {
            "mode": "approved-integrated",
            "agentSurfaceIds": ["surface.cli", "surface.mcp"],
            "humanGuiAdditions": [{
                "id": "agent.control.panel",
                "kind": "panel",
                "description": "Visible Agent control panel",
                "authorizationReference": "missing",
            }],
            "controlLocations": ["human-gui"],
            "reviewLocations": ["human-gui"],
            "approvalLocations": ["human-gui"],
            "activation": "on-demand",
            "idlePolicy": "dormant",
            "networkExposure": "none",
            "authorization": {"status": "not-required"},
        }
        result = validate(integrated, directory)
        checks.append({
            "id": "reject-unauthorized-visible-agent-integration",
            "ok": not result["ok"] and contains(result, "requires explicit user authorization"),
            "errors": result["errors"],
        })

        pending = preserved_fixture(base)
        result = validate(pending, directory)
        checks.append({
            "id": "reject-pending-comparison",
            "ok": not result["ok"] and contains(result, "still pending"),
            "errors": result["errors"],
        })

        preserved = copy.deepcopy(pending)
        preserved["interfaceContinuity"]["comparisons"][0]["result"] = "pass"
        result = validate(preserved, directory)
        checks.append({
            "id": "accept-preserved-interface-with-out-of-band-agent-surfaces",
            "ok": result["ok"],
            "errors": result["errors"],
            "warnings": result["warnings"],
        })

    output = {"ok": all(check["ok"] for check in checks), "checks": checks}
    print(json.dumps(output, indent=2, ensure_ascii=False))
    return 0 if output["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
