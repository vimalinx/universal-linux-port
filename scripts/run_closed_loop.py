#!/usr/bin/env python3
"""Run the Universal Linux Port Skill and reference HAI-App through a complete local loop."""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path
from typing import Any

from _common import dump_json, run_command, sha256_file, utc_now


SKILL_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = SKILL_ROOT / "examples" / "hai-notes"


def trim(value: str, limit: int = 40_000) -> str:
    if len(value) <= limit:
        return value
    return value[:limit] + f"\n... <truncated {len(value) - limit} characters>\n"


def run_command_step(
    step_id: str,
    argv: list[str],
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
    expected_codes: set[int] | None = None,
    mandatory: bool = True,
    timeout: float = 180,
) -> dict[str, Any]:
    expected_codes = expected_codes or {0}
    print(f"[closed-loop] START {step_id}", flush=True)
    started = utc_now()
    try:
        result = run_command(argv, cwd=cwd, env=env, timeout=timeout)
        ok = result.returncode in expected_codes
        record = {
            "id": step_id,
            "mandatory": mandatory,
            "ok": ok,
            "status": "passed" if ok else "failed",
            "argv": argv,
            "cwd": str(cwd),
            "exitCode": result.returncode,
            "expectedCodes": sorted(expected_codes),
            "stdout": trim(result.stdout),
            "stderr": trim(result.stderr),
            "startedAt": started,
            "completedAt": utc_now(),
        }
        print(f"[closed-loop] {record['status'].upper()} {step_id} (exit {result.returncode})", flush=True)
        return record
    except Exception as exc:
        print(f"[closed-loop] FAILED {step_id}: {exc}", flush=True)
        return {
            "id": step_id,
            "mandatory": mandatory,
            "ok": False,
            "status": "failed",
            "argv": argv,
            "cwd": str(cwd),
            "error": str(exc),
            "traceback": traceback.format_exc(),
            "startedAt": started,
            "completedAt": utc_now(),
        }



def start_xvfb() -> tuple[subprocess.Popen[bytes], str]:
    executable = shutil.which("Xvfb")
    if not executable:
        raise RuntimeError("Xvfb is not installed")
    for number in range(90, 180):
        socket = Path(f"/tmp/.X11-unix/X{number}")
        if socket.exists():
            continue
        display = f":{number}"
        process = subprocess.Popen(
            [executable, display, "-screen", "0", "1280x800x24", "-nolisten", "tcp"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        for _ in range(50):
            if process.poll() is not None:
                break
            if socket.exists():
                return process, display
            time.sleep(0.05)
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=5)
    raise RuntimeError("Could not start an Xvfb display")


def stop_xvfb(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=5)
    except Exception:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=5)
        except Exception:
            pass

def skipped(step_id: str, reason: str, *, mandatory: bool = False) -> dict[str, Any]:
    return {
        "id": step_id,
        "mandatory": mandatory,
        "ok": not mandatory,
        "status": "skipped",
        "reason": reason,
        "startedAt": utc_now(),
        "completedAt": utc_now(),
    }


def parse_json_output(step: dict[str, Any]) -> Any:
    try:
        return json.loads(step.get("stdout", ""))
    except json.JSONDecodeError as exc:
        step["ok"] = False
        step["status"] = "failed"
        step["parseError"] = str(exc)
        return None


def mcp_v2_api_available() -> bool:
    """Detect the optional SDK by API shape, not only by package name."""
    if importlib.util.find_spec("mcp") is None:
        return False
    try:
        module = importlib.import_module("mcp")
        server = importlib.import_module("mcp.server")
    except ImportError:
        return False
    return hasattr(module, "Client") and hasattr(server, "MCPServer")


def copy_reference(source: Path, destination: Path) -> None:
    def ignore(directory: str, names: list[str]) -> set[str]:
        ignored = {name for name in names if name in {".venv", "__pycache__", ".pytest_cache", "runtime", "review"}}
        ignored.update(name for name in names if name.startswith("review-bundle"))
        if Path(directory).name == "benchmarks":
            ignored.add("current.json")
        return ignored

    shutil.copytree(source, destination, ignore=ignore)


def markdown_report(report: dict[str, Any]) -> str:
    lines = [
        "# Universal Linux Port v0.1.2 Closed-Loop Report",
        "",
        f"Generated: `{report['generatedAt']}`",
        f"Overall: **{'PASS' if report['ok'] else 'FAIL'}**",
        "",
        "| Step | Mandatory | Status |",
        "| --- | --- | --- |",
    ]
    for step in report["steps"]:
        lines.append(f"| `{step['id']}` | {'yes' if step['mandatory'] else 'no'} | **{step['status'].upper()}** |")
    lines.extend(["", "## Verified behavior", ""])
    for item in report.get("verifiedBehavior", []):
        lines.append(f"- {item}")
    if report.get("limitations"):
        lines.extend(["", "## Environment limitations", ""])
        for item in report["limitations"]:
            lines.append(f"- {item}")
    if report.get("artifacts"):
        lines.extend(["", "## Artifacts", "", "| File | SHA-256 |", "| --- | --- |"])
        for item in report["artifacts"]:
            lines.append(f"| `{item['path']}` | `{item['sha256']}` |")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=SKILL_ROOT / "artifacts" / "closed-loop")
    parser.add_argument("--require-mcp", action="store_true", help="Fail when the optional official MCP SDK v2 is not installed.")
    args = parser.parse_args()

    output = args.output.expanduser().resolve()
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    steps: list[dict[str, Any]] = []
    limitations: list[str] = []

    steps.append(
        run_command_step(
            "skill.validate",
            [sys.executable, "scripts/validate_skill.py", ".", "--json"],
            cwd=SKILL_ROOT,
        )
    )
    steps.append(
        run_command_step(
            "contract.validate",
            [
                sys.executable,
                "scripts/validate_hai_app.py",
                "examples/hai-notes/hai-app.yaml",
                "--strict",
                "--warnings-as-errors",
                "--json",
            ],
            cwd=SKILL_ROOT,
        )
    )
    steps.append(
        run_command_step(
            "gui-continuity.guardrails",
            [sys.executable, "scripts/test_gui_continuity.py"],
            cwd=SKILL_ROOT,
        )
    )
    steps.append(
        run_command_step(
            "mcp.surface.static",
            [
                sys.executable,
                "scripts/check_mcp_surface.py",
                "examples/hai-notes/hai-app.yaml",
                "examples/hai-notes/src/hai_notes/mcp_server.py",
                "--require-all-resources",
                "--json",
            ],
            cwd=SKILL_ROOT,
        )
    )
    steps.append(
        run_command_step(
            "python.compile",
            [sys.executable, "-m", "compileall", "-q", "scripts", "examples/hai-notes/src", "examples/hai-notes/tests"],
            cwd=SKILL_ROOT,
        )
    )

    test_env = {"PYTHONPATH": str(EXAMPLE / "src")}
    steps.append(
        run_command_step(
            "reference.tests",
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
            cwd=EXAMPLE,
            env=test_env,
        )
    )
    steps.append(
        run_command_step(
            "toolbox.inventory",
            [sys.executable, "scripts/toolbox_status.py", "--json"],
            cwd=SKILL_ROOT,
            mandatory=False,
        )
    )
    screenshot_probe = run_command_step(
        "review.capture.probe",
        [sys.executable, "scripts/capture_window.py", "--probe"],
        cwd=SKILL_ROOT,
        mandatory=False,
    )
    steps.append(screenshot_probe)
    if screenshot_probe["ok"]:
        (output / "capture-probe.json").write_text(screenshot_probe["stdout"], encoding="utf-8")

    with tempfile.TemporaryDirectory(prefix="universal-linux-port-loop-") as temp:
        work = Path(temp) / "hai-notes"
        copy_reference(EXAMPLE, work)
        runtime = work / "runtime"
        runtime.mkdir(parents=True)
        state = runtime / "state.json"
        env = {"PYTHONPATH": str(work / "src")}
        prefix = [sys.executable, "-m", "hai_notes.cli", "--state", str(state)]

        wheel_dir = work / "dist-validation"
        wheel_dir.mkdir()
        wheel_build = run_command_step(
            "reference.wheel.build",
            [
                sys.executable,
                "-m",
                "pip",
                "wheel",
                "--no-deps",
                "--no-build-isolation",
                "--wheel-dir",
                str(wheel_dir),
                str(work),
            ],
            cwd=work,
            timeout=120,
        )
        steps.append(wheel_build)
        wheel_paths = sorted(wheel_dir.glob("*.whl")) if wheel_build["ok"] else []
        install_venv = work / ".install-validation"
        if wheel_paths:
            venv_step = run_command_step(
                "reference.venv.create",
                [sys.executable, "-m", "venv", str(install_venv)],
                cwd=work,
                timeout=120,
            )
            steps.append(venv_step)
            venv_python = install_venv / "bin" / "python"
            installed_cli = install_venv / "bin" / "hai-notes"
            if venv_step["ok"]:
                install_step = run_command_step(
                    "reference.wheel.install",
                    [str(venv_python), "-m", "pip", "install", "--no-deps", str(wheel_paths[0])],
                    cwd=work,
                    timeout=120,
                )
                steps.append(install_step)
                if install_step["ok"]:
                    installed_step = run_command_step(
                        "reference.installed-cli",
                        [str(installed_cli), "--state", str(runtime / "installed-state.json"), "capabilities", "--json"],
                        cwd=work,
                    )
                    steps.append(installed_step)
                    if installed_step["ok"]:
                        parse_json_output(installed_step)
                else:
                    steps.append(skipped("reference.installed-cli", "wheel installation failed", mandatory=True))
            else:
                steps.extend(
                    [
                        skipped("reference.wheel.install", "validation virtual environment was not created", mandatory=True),
                        skipped("reference.installed-cli", "validation virtual environment was not created", mandatory=True),
                    ]
                )
        else:
            steps.extend(
                [
                    skipped("reference.venv.create", "reference wheel was not produced", mandatory=True),
                    skipped("reference.wheel.install", "reference wheel was not produced", mandatory=True),
                    skipped("reference.installed-cli", "reference wheel was not produced", mandatory=True),
                ]
            )

        create = run_command_step(
            "cli.create",
            [*prefix, "create", "--title", "Closed-loop note", "--body", "Created through the Agent CLI surface.", "--actor", "agent", "--json"],
            cwd=work,
            env=env,
        )
        steps.append(create)
        created = parse_json_output(create) if create["ok"] else None
        note_id = created.get("resource", {}).get("id") if isinstance(created, dict) else None
        note_revision = created.get("resource", {}).get("revision") if isinstance(created, dict) else None
        create_tx = created.get("receipt", {}).get("id") if isinstance(created, dict) else None

        if note_id and isinstance(note_revision, int):
            update = run_command_step(
                "cli.update",
                [*prefix, "update", note_id, "--expected-revision", str(note_revision), "--body", "Updated with an explicit revision token.", "--actor", "human", "--json"],
                cwd=work,
                env=env,
            )
            steps.append(update)
            updated = parse_json_output(update) if update["ok"] else None
            updated_revision = updated.get("resource", {}).get("revision") if isinstance(updated, dict) else None
            update_tx = updated.get("receipt", {}).get("id") if isinstance(updated, dict) else None

            stale = run_command_step(
                "cli.reject-stale",
                [*prefix, "update", note_id, "--expected-revision", str(note_revision), "--body", "This must not overwrite the human edit.", "--actor", "agent", "--json"],
                cwd=work,
                env=env,
                expected_codes={2},
            )
            if stale["ok"]:
                try:
                    stale_payload = json.loads(stale.get("stderr", ""))
                    stale["ok"] = stale_payload.get("error") == "STALE_RESOURCE" and stale_payload.get("currentRevision") == updated_revision
                    stale["status"] = "passed" if stale["ok"] else "failed"
                    stale["errorPayload"] = stale_payload
                except json.JSONDecodeError as exc:
                    stale["ok"] = False
                    stale["status"] = "failed"
                    stale["parseError"] = str(exc)
            steps.append(stale)

            if update_tx:
                undo = run_command_step(
                    "cli.undo",
                    [*prefix, "undo", update_tx, "--actor", "agent", "--json"],
                    cwd=work,
                    env=env,
                )
                steps.append(undo)
                if undo["ok"]:
                    parse_json_output(undo)
        else:
            steps.extend(
                [
                    skipped("cli.update", "create step did not return a note ID", mandatory=True),
                    skipped("cli.reject-stale", "create step did not return a note ID", mandatory=True),
                    skipped("cli.undo", "create step did not return a transaction", mandatory=True),
                ]
            )

        context = run_command_step("cli.context", [*prefix, "context", "--json"], cwd=work, env=env)
        steps.append(context)
        if context["ok"]:
            parse_json_output(context)

        semantic = run_command_step(
            "review.semantic-visual",
            [*prefix, "review-snapshot", "--json-output", "review/snapshot.json", "--svg-output", "review/snapshot.svg", "--json"],
            cwd=work,
            env=env,
        )
        steps.append(semantic)
        if semantic["ok"]:
            parse_json_output(semantic)

        if not os.environ.get("ULP_SKIP_GUI_CAPTURE") and shutil.which("Xvfb") and shutil.which("scrot"):
            xvfb_process: subprocess.Popen[bytes] | None = None
            try:
                xvfb_process, display = start_xvfb()
                gui_env = {**env, "DISPLAY": display, "WAYLAND_DISPLAY": ""}
                gui_capture = run_command_step(
                    "gui.launch-and-capture",
                    [
                        sys.executable,
                        "-m",
                        "hai_notes.gui_capture",
                        "--state",
                        str(state),
                        "--output",
                        "review/gui-screenshot.png",
                        "--delay-ms",
                        "500",
                    ],
                    cwd=work,
                    env=gui_env,
                    timeout=45,
                )
                gui_capture["display"] = display
            except Exception as exc:
                gui_capture = {
                    "id": "gui.launch-and-capture",
                    "mandatory": False,
                    "ok": True,
                    "status": "skipped",
                    "reason": f"Xvfb capture setup failed: {exc}",
                    "startedAt": utc_now(),
                    "completedAt": utc_now(),
                }
                limitations.append(f"A native GUI screenshot was not exercised: {exc}")
            finally:
                if xvfb_process is not None:
                    stop_xvfb(xvfb_process)
        else:
            disabled = bool(os.environ.get("ULP_SKIP_GUI_CAPTURE"))
            reason = (
                "GUI capture was disabled with ULP_SKIP_GUI_CAPTURE"
                if disabled
                else "Xvfb and scrot are not both available; deterministic SVG and compositor capture hooks remain available"
            )
            gui_capture = skipped("gui.launch-and-capture", reason, mandatory=False)
            limitations.append(
                "A native GUI screenshot was not exercised because capture was explicitly disabled."
                if disabled
                else "A native GUI screenshot was not exercised because the local Xvfb/scrot tools were unavailable."
            )
        steps.append(gui_capture)

        bundle = run_command_step(
            "review.bundle",
            [
                sys.executable,
                str(SKILL_ROOT / "scripts" / "build_review_bundle.py"),
                str(work),
                "--output",
                "review-bundle",
                "--run-declared",
                "--strict",
            ],
            cwd=SKILL_ROOT,
            # The declared review generators may legitimately consume their full
            # individual budgets. Keep the enclosing step above their combined
            # worst-case budget so the validator does not kill a healthy bundle.
            timeout=420,
        )
        steps.append(bundle)
        if bundle["ok"]:
            parse_json_output(bundle)

        # The official SDK is optional for the source-only reference application.
        if mcp_v2_api_available():
            mcp_live = run_command_step(
                "mcp.live.in-memory",
                [sys.executable, "-m", "unittest", "tests.test_mcp_optional", "-v"],
                cwd=work,
                env=env,
            )
        else:
            mcp_live = skipped(
                "mcp.live.in-memory",
                "Official MCP Python SDK v2 API is unavailable in this execution environment; static surface parity was verified.",
                mandatory=args.require_mcp,
            )
            limitations.append("Live MCP transport was not exercised locally because the optional `mcp>=2,<3` API was unavailable or incompatible.")
        steps.append(mcp_live)

        copies = {
            work / "review" / "snapshot.json": output / "reference-snapshot.json",
            work / "review" / "snapshot.svg": output / "reference-snapshot.svg",
            work / "review" / "gui-screenshot.png": output / "reference-gui-screenshot.png",
            work / "review" / "gui-screenshot.png.json": output / "reference-gui-screenshot.png.json",
            work / "review" / "test-report.json": output / "reference-test-report.json",
            work / "review" / "performance-report.md": output / "reference-performance-report.md",
            work / "review" / "performance-report.json": output / "reference-performance-report.json",
            work / "benchmarks" / "current.json": output / "reference-current-benchmark.json",
            work / "review-bundle.zip": output / "reference-review-bundle.zip",
            runtime / "events.jsonl": output / "reference-events.jsonl",
            runtime / "receipts.jsonl": output / "reference-receipts.jsonl",
        }
        if wheel_paths:
            copies[wheel_paths[0]] = output / wheel_paths[0].name
        for source, destination in copies.items():
            if source.exists():
                shutil.copy2(source, destination)

        if create_tx:
            (output / "example-transaction.txt").write_text(str(create_tx) + "\n", encoding="utf-8")

    mandatory_failures = [step["id"] for step in steps if step["mandatory"] and not step["ok"]]
    artifacts = []
    for path in sorted(p for p in output.rglob("*") if p.is_file()):
        if path.name in {"closed-loop-report.json", "closed-loop-report.md"}:
            continue
        artifacts.append(
            {
                "path": path.relative_to(output).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
        )

    report = {
        "schema": "universal-linux-port-closed-loop/0.1",
        "generatedAt": utc_now(),
        "skill": "universal-linux-port",
        "version": "0.1.2",
        "ok": not mandatory_failures,
        "mandatoryFailures": mandatory_failures,
        "steps": steps,
        "verifiedBehavior": [
            "Agent Skill metadata and progressive-disclosure references validate.",
            "HAI-App 0.1 strict output contract validates with no warnings.",
            "GUI continuity and surface-separation guardrails reject missing declarations, migration bypasses, embedded Agent chrome, human-GUI review/control placement, unauthorized visible integration, and pending parity comparisons.",
            "The reference application builds as a wheel, installs into a clean virtual environment, and exposes its installed CLI.",
            "The human GUI contains no Agent/review controls, while GUI, CLI and MCP bindings map to one canonical capability model.",
            "A CLI Agent can create and update shared state using structured output.",
            "A stale Agent write is rejected after a concurrent human revision.",
            "A capability transaction produces a receipt and can be undone safely.",
            "Semantic JSON, deterministic visual SVG, logs, tests and performance evidence regenerate headlessly.",
            "The unchanged human-facing Tk GUI launches and is captured externally under Xvfb when the environment provides it.",
            "A hashed review ZIP collects declared evidence and generator logs.",
        ],
        "limitations": limitations,
        "artifacts": artifacts,
    }
    dump_json(output / "closed-loop-report.json", report)
    (output / "closed-loop-report.md").write_text(markdown_report(report), encoding="utf-8")

    print(json.dumps({"ok": report["ok"], "output": str(output), "mandatoryFailures": mandatory_failures}, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
