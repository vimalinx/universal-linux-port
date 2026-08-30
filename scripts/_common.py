#!/usr/bin/env python3
"""Shared helpers for Universal Linux Port scripts."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def load_structured(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        try:
            import yaml  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                f"{path} is not JSON-formatted YAML and PyYAML is not installed. "
                "Install PyYAML or save the manifest as JSON-compatible YAML."
            ) from exc
        return yaml.safe_load(text)


def dump_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def command_exists(command: str) -> bool:
    return shutil.which(command) is not None


def _stop_process_group(process: subprocess.Popen[str], *, grace_seconds: float = 2.0) -> None:
    """Stop a command and descendants so inherited pipes cannot keep a timeout hung."""
    if process.poll() is not None:
        return
    try:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGTERM)
        else:
            process.terminate()
        process.wait(timeout=grace_seconds)
        return
    except (ProcessLookupError, subprocess.TimeoutExpired):
        pass
    try:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=grace_seconds)
    except subprocess.TimeoutExpired:
        pass


def run_command(
    argv: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    timeout: float = 30,
    check: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Run a finite command without inherited-pipe EOF deadlocks.

    Nested analysis and GUI tools occasionally leave short-lived descendants that
    inherit stdout/stderr. ``Popen.communicate`` can then wait for pipe EOF even
    after the requested command has exited. Spooling output to temporary files
    makes completion depend on the command process itself while retaining full
    captured output for evidence records.
    """
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)

    with tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace") as stdout_file, tempfile.TemporaryFile(
        mode="w+", encoding="utf-8", errors="replace"
    ) as stderr_file:
        try:
            process = subprocess.Popen(
                argv,
                cwd=str(cwd) if cwd else None,
                env=merged_env,
                text=True,
                stdout=stdout_file,
                stderr=stderr_file,
                start_new_session=os.name == "posix",
            )
        except FileNotFoundError as exc:
            raise RuntimeError(f"Command not found: {argv[0]}") from exc

        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            _stop_process_group(process)
            raise RuntimeError(f"Command timed out after {timeout}s: {argv!r}") from exc

        stdout_file.flush()
        stderr_file.flush()
        stdout_file.seek(0)
        stderr_file.seek(0)
        stdout = stdout_file.read()
        stderr = stderr_file.read()

    completed = subprocess.CompletedProcess(argv, process.returncode, stdout, stderr)
    if check and process.returncode != 0:
        raise subprocess.CalledProcessError(process.returncode, argv, output=stdout, stderr=stderr)
    return completed


def relative_to_or_self(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def utc_now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def eprint(*args: object) -> None:
    print(*args, file=sys.stderr)
