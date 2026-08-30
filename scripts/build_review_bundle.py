#!/usr/bin/env python3
"""Generate a reproducible HAI-App review bundle from declared evidence outputs."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Any

from _common import dump_json, load_structured, relative_to_or_self, run_command, sha256_file, utc_now
from validate_hai_app import validate_manifest


def substitute(value: str, project: Path) -> str:
    return value.replace("{python}", sys.executable).replace("{project}", str(project))


def execute_generator(
    generator: dict[str, Any],
    project: Path,
    log_dir: Path,
    *,
    allow_interactive: bool = False,
) -> dict[str, Any]:
    if generator.get("headless") is False and not allow_interactive:
        record = {
            "id": generator.get("id"),
            "kind": generator.get("kind"),
            "status": "skipped",
            "reason": "non-headless generator was not authorized; pass --run-interactive to execute it",
            "startedAt": utc_now(),
            "completedAt": utc_now(),
        }
        safe_id = str(generator.get("id", "generator")).replace("/", "_").replace("..", "_")
        dump_json(log_dir / f"{safe_id}.json", record)
        return record
    if generator.get("headless") is False and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        record = {
            "id": generator.get("id"),
            "kind": generator.get("kind"),
            "status": "skipped",
            "reason": "non-headless generator has no DISPLAY or WAYLAND_DISPLAY",
            "startedAt": utc_now(),
            "completedAt": utc_now(),
        }
        safe_id = str(generator.get("id", "generator")).replace("/", "_").replace("..", "_")
        dump_json(log_dir / f"{safe_id}.json", record)
        return record

    command = generator.get("command", {})
    argv = [substitute(str(item), project) for item in command.get("argv", [])]
    cwd_value = command.get("cwd")
    cwd = project / substitute(str(cwd_value), project) if cwd_value and not Path(str(cwd_value)).is_absolute() else Path(substitute(str(cwd_value), project)) if cwd_value else project
    env = {str(k): substitute(str(v), project) for k, v in command.get("env", {}).items()}
    src = project / "src"
    if src.exists():
        env["PYTHONPATH"] = str(src) + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else "")
    timeout = float(command.get("timeoutSeconds", 120))
    record: dict[str, Any] = {
        "id": generator.get("id"),
        "kind": generator.get("kind"),
        "argv": argv,
        "cwd": str(cwd),
        "startedAt": utc_now(),
        "status": "running",
    }
    if not argv:
        record.update({"exitCode": None, "error": "empty command argv", "completedAt": utc_now(), "status": "failed"})
    else:
        try:
            result = run_command(argv, cwd=cwd, env=env, timeout=timeout)
            record.update(
                {
                    "exitCode": result.returncode,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "completedAt": utc_now(),
                    "status": "passed" if result.returncode == 0 else "failed",
                }
            )
        except Exception as exc:
            record.update({"exitCode": None, "error": str(exc), "completedAt": utc_now(), "status": "failed"})
    safe_id = str(generator.get("id", "generator")).replace("/", "_").replace("..", "_")
    dump_json(log_dir / f"{safe_id}.json", record)
    return record


def iter_project_files(project: Path, declared: list[str], output: Path, max_file_bytes: int) -> tuple[list[Path], list[str]]:
    files: list[Path] = []
    warnings: list[str] = []
    project_real = project.resolve()
    output_real = output.resolve()
    seen: set[Path] = set()
    for raw in declared:
        candidate = (project / raw).resolve() if not Path(raw).is_absolute() else Path(raw).resolve()
        try:
            candidate.relative_to(project_real)
        except ValueError:
            warnings.append(f"Skipped evidence path outside project root: {raw}")
            continue
        if candidate == output_real or output_real in candidate.parents or candidate in output_real.parents:
            warnings.append(f"Skipped recursive bundle/output path: {raw}")
            continue
        if not candidate.exists():
            warnings.append(f"Declared evidence path does not exist: {raw}")
            continue
        candidates = [candidate] if candidate.is_file() else [p for p in candidate.rglob("*") if p.is_file()]
        for file_path in candidates:
            try:
                resolved = file_path.resolve(strict=True)
                resolved.relative_to(project_real)
            except (OSError, ValueError):
                warnings.append(f"Skipped unsafe/unresolved file: {file_path}")
                continue
            if resolved in seen:
                continue
            seen.add(resolved)
            try:
                size = resolved.stat().st_size
            except OSError as exc:
                warnings.append(f"Could not stat {resolved}: {exc}")
                continue
            if size > max_file_bytes:
                warnings.append(f"Skipped {relative_to_or_self(resolved, project)}: {size} bytes exceeds limit")
                continue
            files.append(resolved)
    files.sort(key=lambda p: p.as_posix())
    return files, warnings


def write_markdown(index: dict[str, Any]) -> str:
    lines = [
        "# HAI-App Review Bundle",
        "",
        f"Application: `{index['application']}`",
        f"Generated: `{index['generatedAt']}`",
        f"Manifest: `{index['manifest']}`",
        f"Conformance: **{'PASS' if index['validation'].get('ok') else 'FAIL'}**",
        f"Agent surface mode: `{index.get('surfaceSeparation', {}).get('mode', 'undeclared')}`",
        f"Human-GUI Agent additions: `{len(index.get('surfaceSeparation', {}).get('humanGuiAdditions', []))}`",
        "",
        "## Declared generators",
        "",
        "| ID | Kind | Status |",
        "| --- | --- | --- |",
    ]
    for command in index["commands"]:
        exit_value = command.get("exitCode")
        result = command.get("status") or (str(exit_value) if exit_value is not None else "error")
        lines.append(f"| `{command.get('id')}` | `{command.get('kind')}` | {result} |")
    lines.extend(["", "## Evidence files", "", "| Path | Bytes | SHA-256 |", "| --- | ---: | --- |"])
    for file in index["files"]:
        lines.append(f"| `{file['path']}` | {file['bytes']} | `{file['sha256']}` |")
    if index["warnings"]:
        lines.extend(["", "## Warnings", ""] + [f"- {warning}" for warning in index["warnings"]])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--manifest", default="hai-app.yaml")
    parser.add_argument("--output", type=Path, default=Path("review-bundle"))
    parser.add_argument("--run-declared", action="store_true", help="Execute declared headless review generators before collecting outputs.")
    parser.add_argument("--run-interactive", action="store_true", help="Also execute non-headless GUI/screenshot generators. May open windows.")
    parser.add_argument("--strict", action="store_true", help="Use strict Universal Linux Port conformance rules.")
    parser.add_argument("--max-file-mb", type=float, default=50)
    parser.add_argument("--no-zip", action="store_true")
    args = parser.parse_args()

    project = args.project.expanduser().resolve()
    manifest_path = (project / args.manifest).resolve() if not Path(args.manifest).is_absolute() else Path(args.manifest).resolve()
    if not project.is_dir():
        parser.error(f"project is not a directory: {project}")
    if not manifest_path.is_file():
        parser.error(f"manifest not found: {manifest_path}")

    manifest = load_structured(manifest_path)
    if not isinstance(manifest, dict):
        parser.error("manifest top level must be an object")
    output = args.output.expanduser()
    if not output.is_absolute():
        output = project / output
    output = output.resolve()
    if output.exists():
        shutil.rmtree(output)
    (output / "commands").mkdir(parents=True)
    (output / "evidence").mkdir(parents=True)

    validation = validate_manifest(manifest_path, strict=args.strict, project_root=project)
    dump_json(output / "validation.json", validation)
    shutil.copy2(manifest_path, output / "hai-app.yaml")

    review = manifest.get("review", {}) if isinstance(manifest.get("review"), dict) else {}
    generators = review.get("generators", []) if isinstance(review.get("generators"), list) else []
    command_records: list[dict[str, Any]] = []
    warnings: list[str] = []
    required_generators_ok = True
    if args.run_declared:
        for generator in generators:
            if not isinstance(generator, dict):
                continue
            record = execute_generator(generator, project, output / "commands", allow_interactive=args.run_interactive)
            command_records.append(record)
            if record.get("status") == "skipped":
                if generator.get("required") is True:
                    required_generators_ok = False
                    warnings.append(f"Required generator {generator.get('id')} was skipped")
                continue
            if record.get("exitCode") not in (0,):
                required = generator.get("required") is True
                if required:
                    required_generators_ok = False
                    warnings.append(f"Required generator {generator.get('id')} did not complete successfully")
                else:
                    warnings.append(f"Optional generator {generator.get('id')} did not complete successfully")
    else:
        warnings.append("Declared generators were not executed; bundle may contain stale evidence")

    declared: list[str] = [str(p) for p in review.get("evidencePaths", []) if isinstance(p, str)]
    for generator in generators:
        if isinstance(generator, dict):
            declared.extend(str(p) for p in generator.get("outputs", []) if isinstance(p, str))
    performance = manifest.get("performance", {}) if isinstance(manifest.get("performance"), dict) else {}
    declared.extend(str(performance.get(key)) for key in ("baseline", "current", "report") if isinstance(performance.get(key), str))

    interface = manifest.get("interfaceContinuity", {}) if isinstance(manifest.get("interfaceContinuity"), dict) else {}
    baseline = interface.get("baseline", {}) if isinstance(interface.get("baseline"), dict) else {}
    declared.extend(str(value) for value in baseline.get("references", []) if isinstance(value, str) and "://" not in value)
    for deviation in interface.get("deviations", []) if isinstance(interface.get("deviations"), list) else []:
        if isinstance(deviation, dict):
            declared.extend(str(value) for value in deviation.get("evidence", []) if isinstance(value, str) and "://" not in value)
    for comparison in interface.get("comparisons", []) if isinstance(interface.get("comparisons"), list) else []:
        if not isinstance(comparison, dict):
            continue
        for key in ("baseline", "candidate", "report"):
            value = comparison.get(key)
            if isinstance(value, str) and "://" not in value:
                declared.append(value)

    for group in (manifest.get("surfaces", {}).get("human", []), manifest.get("surfaces", {}).get("agent", [])):
        if isinstance(group, list):
            for surface in group:
                if isinstance(surface, dict) and isinstance(surface.get("documentation"), str):
                    declared.append(surface["documentation"])

    files, file_warnings = iter_project_files(project, declared, output, int(args.max_file_mb * 1024 * 1024))
    warnings.extend(file_warnings)
    file_index: list[dict[str, Any]] = []
    for source in files:
        relative = source.relative_to(project).as_posix()
        destination = output / "evidence" / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        file_index.append({"path": f"evidence/{relative}", "bytes": destination.stat().st_size, "sha256": sha256_file(destination)})

    app_id = manifest.get("application", {}).get("id", "unknown") if isinstance(manifest.get("application"), dict) else "unknown"
    index = {
        "schema": "hai-review-bundle/0.1",
        "application": app_id,
        "generatedAt": utc_now(),
        "manifest": "hai-app.yaml",
        "validation": validation,
        "surfaceSeparation": manifest.get("surfaceSeparation", {}),
        "generatorsOk": required_generators_ok if args.run_declared else None,
        "commands": command_records,
        "files": file_index,
        "warnings": sorted(set(warnings)),
    }
    dump_json(output / "index.json", index)
    (output / "REPORT.md").write_text(write_markdown(index), encoding="utf-8")

    archive_path = None
    if not args.no_zip:
        archive_path = output.with_suffix(".zip")
        if archive_path.exists():
            archive_path.unlink()
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in sorted(p for p in output.rglob("*") if p.is_file()):
                archive.write(path, path.relative_to(output.parent))

    overall_ok = bool(validation["ok"]) and (required_generators_ok if args.run_declared else True)
    print(json.dumps({"output": str(output), "archive": str(archive_path) if archive_path else None, "validationOk": validation["ok"], "generatorsOk": index["generatorsOk"], "ok": overall_ok, "warnings": index["warnings"]}, indent=2))
    return 0 if overall_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
