#!/usr/bin/env python3
"""Capture a Linux GUI screenshot using available compositor/desktop tools."""

from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path
from typing import Any

from _common import dump_json, run_command, utc_now


def probes() -> dict[str, Any]:
    return {
        "display": os.environ.get("DISPLAY"),
        "waylandDisplay": os.environ.get("WAYLAND_DISPLAY"),
        "desktop": os.environ.get("XDG_CURRENT_DESKTOP"),
        "sessionType": os.environ.get("XDG_SESSION_TYPE"),
        "tools": {name: shutil.which(name) for name in ("hyprctl", "grim", "gnome-screenshot", "spectacle", "scrot", "import", "xdotool")},
    }


def capture_hyprland(output: Path, title: str | None, class_name: str | None) -> dict[str, Any] | None:
    if not shutil.which("hyprctl") or not shutil.which("grim"):
        return None
    result = run_command(["hyprctl", "clients", "-j"], timeout=5)
    if result.returncode != 0:
        return None
    clients = json.loads(result.stdout)
    selected = None
    for client in clients:
        candidate_title = str(client.get("title", ""))
        candidate_class = str(client.get("class", ""))
        if title and title.lower() not in candidate_title.lower():
            continue
        if class_name and class_name.lower() not in candidate_class.lower():
            continue
        selected = client
        break
    if not selected:
        raise RuntimeError("No Hyprland window matched the requested title/class.")
    at = selected.get("at", [0, 0])
    size = selected.get("size", [0, 0])
    geometry = f"{int(at[0])},{int(at[1])} {int(size[0])}x{int(size[1])}"
    shot = run_command(["grim", "-g", geometry, str(output)], timeout=15)
    if shot.returncode != 0:
        raise RuntimeError(shot.stderr.strip() or "grim failed")
    return {"backend": "hyprland+grim", "window": selected, "geometry": geometry}


def capture_generic(output: Path, full: bool) -> dict[str, Any]:
    if shutil.which("gnome-screenshot"):
        argv = ["gnome-screenshot", "-f", str(output)] if full else ["gnome-screenshot", "-w", "-f", str(output)]
        result = run_command(argv, timeout=20)
        if result.returncode == 0:
            return {"backend": "gnome-screenshot", "argv": argv}
    if shutil.which("spectacle"):
        argv = ["spectacle", "-b", "-n", "-o", str(output)]
        if not full:
            argv.insert(1, "-a")
        result = run_command(argv, timeout=20)
        if result.returncode == 0:
            return {"backend": "spectacle", "argv": argv}
    if shutil.which("scrot"):
        argv = ["scrot", str(output)] if full else ["scrot", "-u", str(output)]
        result = run_command(argv, timeout=20)
        if result.returncode == 0:
            return {"backend": "scrot", "argv": argv}
    if shutil.which("import"):
        argv = ["import", "-window", "root" if full else "$(xdotool getactivewindow)", str(output)]
        if full:
            result = run_command(["import", "-window", "root", str(output)], timeout=20)
        elif shutil.which("xdotool"):
            window = run_command(["xdotool", "getactivewindow"], timeout=5).stdout.strip()
            result = run_command(["import", "-window", window, str(output)], timeout=20)
            argv = ["import", "-window", window, str(output)]
        else:
            result = None
        if result and result.returncode == 0:
            return {"backend": "imagemagick-import", "argv": argv}
    raise RuntimeError("No supported screenshot backend succeeded. Use --probe to inspect available tools.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("review/screenshot.png"))
    parser.add_argument("--title", help="Window title substring; Hyprland path supports deterministic matching.")
    parser.add_argument("--class", dest="class_name", help="Window class substring; Hyprland path supports deterministic matching.")
    parser.add_argument("--full", action="store_true", help="Capture the full display instead of a window.")
    parser.add_argument("--probe", action="store_true", help="Print environment/backend availability without capturing.")
    args = parser.parse_args()

    info = probes()
    if args.probe:
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return 0

    output = args.output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if args.full:
        capture = capture_generic(output, True)
    else:
        capture = capture_hyprland(output, args.title, args.class_name)
        if capture is None:
            capture = capture_generic(output, False)
    metadata = {
        "schema": "hai-visual-capture/0.1",
        "generatedAt": utc_now(),
        "output": str(output),
        "environment": info,
        "capture": capture,
    }
    dump_json(output.with_suffix(output.suffix + ".json"), metadata)
    print(json.dumps(metadata, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
