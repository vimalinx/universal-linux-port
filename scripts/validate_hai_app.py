#!/usr/bin/env python3
"""Validate a HAI-App 0.1 manifest structurally and semantically."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from _common import load_structured

SEMANTIC_ID = re.compile(r"^[a-z][a-z0-9]*(?:\.[a-z][a-z0-9-]*)+$")
APP_ID = re.compile(r"^[a-z][a-z0-9]*(?:\.[A-Za-z][A-Za-z0-9]*){2,}$")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.notes: list[str] = []

    def error(self, location: str, message: str) -> None:
        self.errors.append(f"{location}: {message}")

    def warn(self, location: str, message: str) -> None:
        self.warnings.append(f"{location}: {message}")

    def note(self, location: str, message: str) -> None:
        self.notes.append(f"{location}: {message}")


def mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def sequence(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def validate_json_schema_fragments(manifest: dict[str, Any], report: Report) -> None:
    try:
        from jsonschema import Draft202012Validator  # type: ignore
    except ImportError:
        report.warn("schema", "jsonschema is not installed; embedded JSON Schema fragments were not meta-validated.")
        return

    fragments: list[tuple[str, Any]] = []
    for idx, cap in enumerate(sequence(manifest.get("capabilities"))):
        if isinstance(cap, dict):
            fragments.extend(
                [
                    (f"capabilities[{idx}].inputSchema", cap.get("inputSchema")),
                    (f"capabilities[{idx}].outputSchema", cap.get("outputSchema")),
                ]
            )
    for idx, resource in enumerate(sequence(manifest.get("resourceTypes"))):
        if isinstance(resource, dict):
            fragments.append((f"resourceTypes[{idx}].schema", resource.get("schema")))
    for idx, event in enumerate(sequence(manifest.get("events"))):
        if isinstance(event, dict):
            fragments.append((f"events[{idx}].dataSchema", event.get("dataSchema")))

    for location, fragment in fragments:
        if not isinstance(fragment, dict):
            continue
        try:
            Draft202012Validator.check_schema(fragment)
        except Exception as exc:  # jsonschema uses several exception classes
            report.error(location, f"invalid JSON Schema 2020-12 fragment: {exc}")


def run_structural_validation(manifest: dict[str, Any], schema_path: Path, report: Report) -> None:
    try:
        from jsonschema import Draft202012Validator  # type: ignore
    except ImportError:
        report.warn("schema", "jsonschema is not installed; only semantic fallback checks were run.")
        return

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    for error in sorted(validator.iter_errors(manifest), key=lambda e: list(e.absolute_path)):
        location = "$"
        for part in error.absolute_path:
            location += f"[{part}]" if isinstance(part, int) else f".{part}"
        report.error(location, error.message)


def unique_ids(items: list[Any], location: str, report: Report) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        item_id = item.get("id")
        if not isinstance(item_id, str):
            continue
        if item_id in result:
            report.error(f"{location}[{idx}].id", f"duplicate ID {item_id!r}")
        else:
            result[item_id] = item
    return result


def validate_semantics(manifest: dict[str, Any], report: Report, *, strict: bool, project_root: Path | None) -> None:
    if manifest.get("spec") != "hai-app/0.1":
        report.error("spec", "must equal 'hai-app/0.1'")

    application = mapping(manifest.get("application"))
    app_id = application.get("id")
    if isinstance(app_id, str) and not APP_ID.fullmatch(app_id):
        report.error("application.id", "must be a reverse-DNS application ID with at least three components")

    profiles = sequence(manifest.get("profiles"))
    profile_set = {p for p in profiles if isinstance(p, str)}
    if "core" not in profile_set:
        report.error("profiles", "must include 'core'")
    if strict and "reviewable" not in profile_set:
        report.error("profiles", "ports produced by this Skill must include 'reviewable'")

    surfaces = mapping(manifest.get("surfaces"))
    human_surfaces = sequence(surfaces.get("human"))
    agent_surfaces = sequence(surfaces.get("agent"))
    if not human_surfaces:
        report.error("surfaces.human", "at least one human surface is required")
    if not agent_surfaces:
        report.error("surfaces.agent", "at least one Agent surface is required")
    has_gui = any(isinstance(s, dict) and s.get("kind") == "gui" for s in human_surfaces)
    if strict and not has_gui:
        report.error("surfaces.human", "this Skill requires a GUI human surface")
    if strict and not any(isinstance(s, dict) and s.get("kind") in {"mcp", "cli"} for s in agent_surfaces):
        report.error("surfaces.agent", "this Skill requires an MCP or CLI Agent surface")

    interface = mapping(manifest.get("interfaceContinuity"))
    if strict and has_gui:
        if not interface:
            report.error(
                "interfaceContinuity",
                "GUI ports must declare how the original human interface is preserved; redesign is never implied by a rewrite",
            )
        else:
            mode = interface.get("mode")
            baseline = mapping(interface.get("baseline"))
            baseline_status = baseline.get("status")
            preserve = {item for item in sequence(interface.get("preserve")) if isinstance(item, str)}
            deviations = sequence(interface.get("deviations"))
            comparisons = sequence(interface.get("comparisons"))
            source = mapping(application.get("source"))
            migration_mode = source.get("migrationMode")
            source_platform = source.get("platform")

            if mode == "not-applicable":
                report.error("interfaceContinuity.mode", "a GUI application cannot mark interface continuity as not applicable")
            if mode == "new-application" and source_platform in {"windows", "macos", "web", "linux", "other"} and migration_mode in {
                "port", "rebuild", "recover", "reimplement", "hybrid", "modernize"
            }:
                report.error(
                    "interfaceContinuity.mode",
                    "a migrated application cannot use new-application to bypass GUI fidelity requirements",
                )

            continuity_modes = {"preserve", "platform-adapted", "approved-redesign"}
            if mode in continuity_modes:
                if baseline_status == "not-applicable":
                    report.error("interfaceContinuity.baseline.status", "migrated GUI requires an original-interface baseline")
                if baseline_status == "unavailable":
                    report.warn(
                        "interfaceContinuity.baseline",
                        "original GUI evidence is unavailable; preserve conservatively and document why parity cannot be proven",
                    )
                if baseline_status in {"captured", "documented"} and not comparisons:
                    report.error(
                        "interfaceContinuity.comparisons",
                        "captured/documented GUI baselines require at least one completed parity comparison",
                    )
                for idx, comparison in enumerate(comparisons):
                    if not isinstance(comparison, dict):
                        continue
                    result = comparison.get("result")
                    if result == "fail":
                        report.error(f"interfaceContinuity.comparisons[{idx}].result", "GUI parity comparison failed")
                    elif result == "pending":
                        report.error(f"interfaceContinuity.comparisons[{idx}].result", "GUI parity comparison is still pending")

            if mode in {"preserve", "platform-adapted"}:
                mandatory = {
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
                }
                missing = sorted(mandatory - preserve)
                if missing:
                    report.error(
                        "interfaceContinuity.preserve",
                        "preserve/platform-adapted mode must protect the established GUI dimensions: " + ", ".join(missing),
                    )

            authorization = mapping(interface.get("authorization"))
            if mode == "approved-redesign":
                if authorization.get("status") != "explicit" or not authorization.get("reference") or not authorization.get("approvedBy"):
                    report.error(
                        "interfaceContinuity.authorization",
                        "approved-redesign requires an explicit user authorization reference and approver",
                    )

            for idx, deviation in enumerate(deviations):
                if not isinstance(deviation, dict):
                    continue
                if deviation.get("reason") == "explicit-user-request" and not deviation.get("approvedBy"):
                    report.error(
                        f"interfaceContinuity.deviations[{idx}].approvedBy",
                        "a user-requested GUI deviation must identify the approving user or authority",
                    )

    separation = mapping(manifest.get("surfaceSeparation"))
    if strict and has_gui:
        if not separation:
            report.error(
                "surfaceSeparation",
                "GUI applications must declare an out-of-band Agent surface boundary; Agent controls and review UI must not be inserted into the human GUI",
            )
        else:
            separation_mode = separation.get("mode")
            declared_agent_ids = {item for item in sequence(separation.get("agentSurfaceIds")) if isinstance(item, str)}
            actual_agent_ids = {surface.get("id") for surface in agent_surfaces if isinstance(surface, dict) and isinstance(surface.get("id"), str)}
            unknown_agent_ids = sorted(declared_agent_ids - actual_agent_ids)
            missing_agent_ids = sorted(actual_agent_ids - declared_agent_ids)
            if unknown_agent_ids:
                report.error(
                    "surfaceSeparation.agentSurfaceIds",
                    "references unknown Agent surfaces: " + ", ".join(unknown_agent_ids),
                )
            if missing_agent_ids:
                report.error(
                    "surfaceSeparation.agentSurfaceIds",
                    "must cover every declared Agent surface: " + ", ".join(missing_agent_ids),
                )

            source = mapping(application.get("source"))
            migration_mode = source.get("migrationMode")
            source_platform = source.get("platform")
            is_migrated_gui = source_platform in {"windows", "macos", "web", "linux", "other"} and migration_mode in {
                "port", "rebuild", "recover", "reimplement", "hybrid", "modernize"
            }
            separation_authorization = mapping(separation.get("authorization"))

            if separation_mode == "not-applicable":
                report.error("surfaceSeparation.mode", "a GUI application cannot mark Agent surface separation as not applicable")
            if is_migrated_gui and separation_mode == "new-application-integrated":
                report.error(
                    "surfaceSeparation.mode",
                    "a migrated application cannot use new-application-integrated to insert Agent UI into the original GUI",
                )
            if is_migrated_gui and separation_mode not in {"out-of-band", "approved-integrated"}:
                report.error(
                    "surfaceSeparation.mode",
                    "a migrated GUI must keep Agent controls out of band unless visible integration was explicitly authorized",
                )

            additions = sequence(separation.get("humanGuiAdditions"))
            for location_name in ("controlLocations", "reviewLocations", "approvalLocations"):
                locations = {item for item in sequence(separation.get(location_name)) if isinstance(item, str)}
                if separation_mode == "out-of-band" and "human-gui" in locations:
                    report.error(
                        f"surfaceSeparation.{location_name}",
                        "out-of-band Agent integration cannot use the human GUI as a control, review, or approval surface",
                    )

            if separation_mode == "out-of-band":
                if additions:
                    report.error(
                        "surfaceSeparation.humanGuiAdditions",
                        "out-of-band integration must not add Agent-specific menus, buttons, panels, status indicators, dialogs, or notifications to the human GUI",
                    )
                if separation.get("activation") == "always-on":
                    report.warn(
                        "surfaceSeparation.activation",
                        "an always-on Agent adapter increases idle overhead; prefer on-demand or host-managed activation",
                    )
                if separation.get("idlePolicy") == "application-defined":
                    report.warn(
                        "surfaceSeparation.idlePolicy",
                        "declare dormant or minimal idle behavior so Agent integration does not burden ordinary GUI use",
                    )
                if separation.get("networkExposure") == "user-configured-remote" and separation_authorization.get("status") != "explicit":
                    report.error(
                        "surfaceSeparation.authorization",
                        "remote Agent exposure requires explicit user authorization and scope",
                    )

            if separation_mode == "approved-integrated":
                if (
                    separation_authorization.get("status") != "explicit"
                    or not separation_authorization.get("reference")
                    or not separation_authorization.get("approvedBy")
                    or not separation_authorization.get("scope")
                ):
                    report.error(
                        "surfaceSeparation.authorization",
                        "approved-integrated Agent UI requires explicit user authorization, approver, reference, and scope",
                    )
                if not additions:
                    report.error(
                        "surfaceSeparation.humanGuiAdditions",
                        "approved-integrated mode must enumerate every visible Agent-specific GUI addition",
                    )
                if mapping(manifest.get("interfaceContinuity")).get("mode") != "approved-redesign":
                    report.error(
                        "interfaceContinuity.mode",
                        "visible Agent integration changes an existing GUI and therefore also requires approved-redesign continuity mode",
                    )

    surface_ids = unique_ids(human_surfaces + agent_surfaces + sequence(surfaces.get("extension")), "surfaces", report)
    capability_map = unique_ids(sequence(manifest.get("capabilities")), "capabilities", report)
    resource_map = unique_ids(sequence(manifest.get("resourceTypes")), "resourceTypes", report)
    context_map = unique_ids(sequence(manifest.get("contexts")), "contexts", report)
    event_map = unique_ids(sequence(manifest.get("events")), "events", report)
    task_map = unique_ids(sequence(manifest.get("tasks")), "tasks", report)
    stream_map = unique_ids(sequence(manifest.get("streams")), "streams", report)
    extension_map = unique_ids(sequence(manifest.get("extensions")), "extensions", report)

    all_semantic_collections = {
        "surface": surface_ids,
        "capability": capability_map,
        "resource": resource_map,
        "context": context_map,
        "event": event_map,
        "task": task_map,
        "stream": stream_map,
    }
    global_seen: dict[str, str] = {}
    for category, values in all_semantic_collections.items():
        for item_id in values:
            if not SEMANTIC_ID.fullmatch(item_id):
                report.error(f"{category}.{item_id}", "ID must be lower-case dot-separated semantic name")
            previous = global_seen.get(item_id)
            if previous:
                report.warn(f"{category}.{item_id}", f"same ID is also used as a {previous}; prefer distinct namespaces")
            else:
                global_seen[item_id] = category

    bound_human = 0
    bound_agent = 0
    bound_both = 0
    for cap_id, cap in capability_map.items():
        loc = f"capabilities.{cap_id}"
        bindings = mapping(cap.get("bindings"))
        has_human = bool(sequence(bindings.get("human")))
        has_agent = isinstance(bindings.get("cli"), dict) or isinstance(bindings.get("mcp"), dict)
        bound_human += int(has_human)
        bound_agent += int(has_agent)
        bound_both += int(has_human and has_agent)
        if strict and not has_agent:
            report.error(f"{loc}.bindings", "every canonical capability must be operable through CLI or MCP in strict mode")

        effects = mapping(cap.get("effects"))
        effect_class = effects.get("class")
        reads = sequence(effects.get("reads"))
        writes = sequence(effects.get("writes"))
        if effect_class == "read" and writes:
            report.error(f"{loc}.effects.writes", "read-only capability must not declare writes")
        if effect_class in {"reversible-write", "irreversible-write", "external-effect"} and not writes:
            report.warn(f"{loc}.effects.writes", "mutating/external capability declares no written resources")

        safety = mapping(cap.get("safety"))
        risk = safety.get("risk")
        confirmation = safety.get("confirmation")
        if risk in {"high", "critical"} and confirmation == "never":
            report.error(f"{loc}.safety", "high/critical risk capability cannot declare confirmation 'never'")
        if effect_class in {"irreversible-write", "external-effect"} and confirmation == "never":
            report.warn(f"{loc}.safety.confirmation", "irreversible or external effect normally needs contextual or always confirmation")

        execution = mapping(cap.get("execution"))
        if execution.get("mode") == "task" and "async" not in profile_set:
            report.error(f"{loc}.execution.mode", "task execution requires the 'async' profile")

        transaction = cap.get("transaction")
        if effect_class == "reversible-write":
            if not isinstance(transaction, dict):
                report.error(f"{loc}.transaction", "reversible writes require transaction semantics")
            elif transaction.get("undoable") is not True:
                report.warn(f"{loc}.transaction.undoable", "reversible-write normally declares undoable true")
        if "transactional" in profile_set and effect_class != "read" and not isinstance(transaction, dict):
            report.error(f"{loc}.transaction", "transactional profile requires transaction metadata on writes")

        for ref in reads + writes:
            if not isinstance(ref, str):
                continue
            base = ref.split("/", 1)[0]
            if base not in resource_map and not ref.startswith(("file:", "external:", "network:", "system:")):
                report.warn(f"{loc}.effects", f"resource reference {ref!r} does not match a declared resource type ID")

    if strict and bound_both == 0:
        report.error("capabilities", "at least one capability must be bound to both human and Agent surfaces")
    if bound_human == 0:
        report.warn("capabilities", "no capability declares a human binding")
    if bound_agent == 0:
        report.error("capabilities", "no capability declares CLI or MCP binding")

    for resource_id, resource in resource_map.items():
        mutable = resource.get("mutable")
        revisioning = resource.get("revisioning")
        if mutable is True and revisioning == "none":
            level = report.error if "collaborative" in profile_set or strict else report.warn
            level(f"resourceTypes.{resource_id}.revisioning", "mutable resources should be revisioned")
        content = mapping(resource.get("content"))
        delivery = sequence(content.get("delivery"))
        if "inline" in delivery and not manifest.get("dataPlane"):
            report.note(f"resourceTypes.{resource_id}.content", "inline delivery is acceptable for small payloads; declare dataPlane for bulk data")

    for context_id, context in context_map.items():
        ref = context.get("resourceType")
        if isinstance(ref, str) and ref not in resource_map:
            report.error(f"contexts.{context_id}.resourceType", f"unknown resource type {ref!r}")

    for event_id, event in event_map.items():
        ref = event.get("subjectResourceType")
        if isinstance(ref, str) and ref not in resource_map:
            report.error(f"events.{event_id}.subjectResourceType", f"unknown resource type {ref!r}")

    for task_id, task in task_map.items():
        started_by = task.get("startedBy")
        resource_type = task.get("resourceType")
        if isinstance(started_by, str) and started_by not in capability_map:
            report.error(f"tasks.{task_id}.startedBy", f"unknown capability {started_by!r}")
        if isinstance(resource_type, str) and resource_type not in resource_map:
            report.error(f"tasks.{task_id}.resourceType", f"unknown resource type {resource_type!r}")
        for field in ("cancelCapability", "pauseCapability", "resumeCapability"):
            ref = task.get(field)
            if isinstance(ref, str) and ref not in capability_map:
                report.error(f"tasks.{task_id}.{field}", f"unknown capability {ref!r}")

    transactions = mapping(manifest.get("transactions"))
    if "transactional" in profile_set or "collaborative" in profile_set:
        if not transactions:
            report.error("transactions", "profile requires transaction configuration")
        elif transactions.get("revisionConflicts") == "last-writer-wins":
            report.warn("transactions.revisionConflicts", "last-writer-wins can silently erase concurrent human or Agent changes")

    if "interactive" in profile_set and (not context_map or not event_map):
        report.error("profiles.interactive", "interactive profile requires at least one context and event")
    if "collaborative" in profile_set:
        if not any(bool(c.get("sharedWithAgent")) for c in context_map.values()):
            report.error("profiles.collaborative", "at least one context must be shared with the Agent")
        if transactions.get("revisionConflicts") not in {"reject-stale", "merge", "custom"}:
            report.error("transactions.revisionConflicts", "collaborative profile requires explicit conflict-safe behavior")
    if "async" in profile_set and not task_map:
        report.error("profiles.async", "async profile requires at least one task type")
    if "streaming" in profile_set and not stream_map:
        report.error("profiles.streaming", "streaming profile requires at least one stream type")
    if "extensible" in profile_set and not extension_map:
        report.error("profiles.extensible", "extensible profile requires at least one extension declaration")

    data_plane = mapping(manifest.get("dataPlane"))
    if "streaming" in profile_set or "realtime" in profile_set:
        if not data_plane:
            report.error("dataPlane", "streaming/realtime profile requires a data plane declaration")
        else:
            max_inline = data_plane.get("maxInlineBytes")
            if isinstance(max_inline, int) and max_inline > 1024 * 1024:
                report.warn("dataPlane.maxInlineBytes", "inline payload limit above 1 MiB may cause serialization and model-context overhead")
            if "realtime" in profile_set and not any(
                t in {"in-process", "fd", "mmap", "shared-memory", "gpu-handle"}
                for t in sequence(data_plane.get("localTransports"))
            ):
                report.warn("dataPlane.localTransports", "realtime profile declares no low-copy local transport")

    for extension_id in extension_map:
        if len(extension_id.split(".")) < 3:
            report.error(f"extensions.{extension_id}.id", "extension IDs must use a reverse-DNS namespace")

    review = mapping(manifest.get("review"))
    if "reviewable" in profile_set or strict:
        if not review:
            report.error("review", "reviewable output is required")
        generators = sequence(review.get("generators"))
        generator_map = unique_ids(generators, "review.generators", report)
        semantic = [g for g in generators if isinstance(g, dict) and g.get("kind") == "semantic-snapshot"]
        if not semantic:
            report.error("review.generators", "must include a semantic-snapshot generator")
        elif strict and not any(g.get("required") is True and g.get("headless") is True for g in semantic):
            report.error("review.generators", "strict mode requires a required, headless semantic snapshot")
        visual_paths = [
            g for g in generators
            if isinstance(g, dict) and g.get("kind") in {"visual-snapshot", "screenshot", "accessibility-snapshot"}
        ]
        screenshots = [g for g in generators if isinstance(g, dict) and g.get("kind") == "screenshot"]
        if has_gui and not visual_paths:
            level = report.error if strict else report.warn
            level("review.generators", "GUI application must expose a visual, screenshot, or accessibility review path")
        if has_gui and not screenshots:
            report.warn("review.generators", "GUI application declares no native screenshot generator; a deterministic visual snapshot remains valid")
        if not isinstance(review.get("auditBundle"), dict):
            report.error("review.auditBundle", "audit bundle command is required")
        if not sequence(review.get("evidencePaths")):
            report.error("review.evidencePaths", "at least one evidence path is required")
        _ = generator_map

    performance = mapping(manifest.get("performance"))
    if "reviewable" in profile_set or strict:
        if not performance:
            report.error("performance", "performance baseline/current/report declarations are required")
        objectives = sequence(performance.get("objectives"))
        metrics: set[str] = set()
        for idx, objective in enumerate(objectives):
            if not isinstance(objective, dict):
                continue
            metric = objective.get("metric")
            if isinstance(metric, str):
                if metric in metrics:
                    report.error(f"performance.objectives[{idx}].metric", f"duplicate metric {metric!r}")
                metrics.add(metric)
        if strict and not objectives:
            report.error("performance.objectives", "strict mode requires at least one measured objective")

    if project_root:
        for path_location, value in [
            ("performance.baseline", performance.get("baseline")),
            ("performance.current", performance.get("current")),
        ]:
            if isinstance(value, str) and not (project_root / value).exists():
                report.warn(path_location, f"declared artifact does not currently exist under project root: {value}")
        for surface_group_name, group in (("human", human_surfaces), ("agent", agent_surfaces)):
            for idx, surface in enumerate(group):
                if not isinstance(surface, dict):
                    continue
                docs = surface.get("documentation")
                if isinstance(docs, str) and not (project_root / docs).exists():
                    report.warn(f"surfaces.{surface_group_name}[{idx}].documentation", f"path does not exist: {docs}")

        interface_paths: list[tuple[str, str]] = []
        baseline = mapping(interface.get("baseline"))
        for idx, value in enumerate(sequence(baseline.get("references"))):
            if isinstance(value, str):
                interface_paths.append((f"interfaceContinuity.baseline.references[{idx}]", value))
        for idx, deviation in enumerate(sequence(interface.get("deviations"))):
            if not isinstance(deviation, dict):
                continue
            for evidence_idx, value in enumerate(sequence(deviation.get("evidence"))):
                if isinstance(value, str):
                    interface_paths.append((f"interfaceContinuity.deviations[{idx}].evidence[{evidence_idx}]", value))
        for idx, comparison in enumerate(sequence(interface.get("comparisons"))):
            if not isinstance(comparison, dict):
                continue
            for field in ("baseline", "candidate", "report"):
                value = comparison.get(field)
                if isinstance(value, str):
                    interface_paths.append((f"interfaceContinuity.comparisons[{idx}].{field}", value))
        for location, value in interface_paths:
            if "://" in value or value.startswith(("urn:", "data:")):
                continue
            if not (project_root / value).exists():
                report.warn(location, f"declared GUI fidelity evidence does not currently exist: {value}")


def validate_manifest(
    manifest_path: Path,
    *,
    schema_path: Path | None = None,
    strict: bool = False,
    project_root: Path | None = None,
) -> dict[str, Any]:
    report = Report()
    try:
        data = load_structured(manifest_path)
    except Exception as exc:
        return {"ok": False, "errors": [f"manifest: {exc}"], "warnings": [], "notes": []}
    if not isinstance(data, dict):
        return {"ok": False, "errors": ["manifest: top-level value must be an object"], "warnings": [], "notes": []}

    schema_path = schema_path or Path(__file__).resolve().parents[1] / "assets" / "schemas" / "hai-app.schema.json"
    if not schema_path.exists():
        report.error("schema", f"schema file not found: {schema_path}")
    else:
        run_structural_validation(data, schema_path, report)
    validate_json_schema_fragments(data, report)
    validate_semantics(data, report, strict=strict, project_root=project_root)
    return {
        "ok": not report.errors,
        "manifest": str(manifest_path),
        "application": mapping(data.get("application")).get("id"),
        "profiles": sequence(data.get("profiles")),
        "errors": sorted(set(report.errors)),
        "warnings": sorted(set(report.warnings)),
        "notes": sorted(set(report.notes)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--schema", type=Path)
    parser.add_argument("--strict", action="store_true", help="Enforce the Universal Linux Port completion profile.")
    parser.add_argument("--project-root", type=Path, help="Resolve declared artifact/documentation paths and warn when missing.")
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--warnings-as-errors", action="store_true")
    args = parser.parse_args()

    result = validate_manifest(
        args.manifest.resolve(),
        schema_path=args.schema.resolve() if args.schema else None,
        strict=args.strict,
        project_root=args.project_root.resolve() if args.project_root else args.manifest.resolve().parent,
    )
    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"HAI-App: {result.get('application') or '<unknown>'}")
        print(f"Profiles: {', '.join(result.get('profiles') or [])}")
        for note in result["notes"]:
            print(f"NOTE: {note}")
        for warning in result["warnings"]:
            print(f"WARNING: {warning}")
        for error in result["errors"]:
            print(f"ERROR: {error}")
        print("PASS" if result["ok"] else "FAIL")
    if not result["ok"]:
        return 1
    if args.warnings_as_errors and result["warnings"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
