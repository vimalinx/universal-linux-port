#!/usr/bin/env python3
"""Inventory optional analysis, migration, build, packaging and review tools."""

from __future__ import annotations

import argparse
import json
import shutil
from dataclasses import dataclass

from _common import run_command


@dataclass(frozen=True)
class Tool:
    category: str
    command: str
    purpose: str
    version_args: tuple[str, ...] = ("--version",)


TOOLS = [
    Tool("intake", "file", "File type and magic inspection", ("--version",)),
    Tool("intake", "7z", "Archive and installer extraction", ("i",)),
    Tool("intake", "unzip", "ZIP archive inspection", ("-v",)),
    Tool("intake", "asar", "Electron ASAR inspection", ("--version",)),
    Tool("intake", "diec", "Detect It Easy CLI", ("--version",)),
    Tool("sbom", "syft", "SBOM and dependency inventory", ("version",)),
    Tool("binary", "readelf", "ELF inspection", ("--version",)),
    Tool("binary", "objdump", "Object and PE/ELF inspection", ("--version",)),
    Tool("binary", "llvm-objdump", "LLVM object inspection", ("--version",)),
    Tool("binary", "nm", "Symbol inspection", ("--version",)),
    Tool("binary", "strings", "Printable string extraction", ("--version",)),
    Tool("reverse", "ghidraRun", "Ghidra GUI reverse engineering", ()),
    Tool("reverse", "analyzeHeadless", "Ghidra headless analysis", ()),
    Tool("reverse", "revng", "Binary lifting and software model", ("--version",)),
    Tool("reverse", "rizin", "Reverse engineering framework", ("-v",)),
    Tool("reverse", "radare2", "Reverse engineering framework", ("-v",)),
    Tool("dynamic", "wine", "Windows compatibility runtime", ("--version",)),
    Tool("dynamic", "frida", "Dynamic instrumentation", ("--version",)),
    Tool("dynamic", "qiling", "Binary emulation framework", ("--version",)),
    Tool("dynamic", "strace", "Linux system call tracing", ("--version",)),
    Tool("dynamic", "ltrace", "Dynamic library call tracing", ("--version",)),
    Tool("dynamic", "bpftrace", "eBPF tracing", ("--version",)),
    Tool("performance", "hyperfine", "Command benchmark runner", ("--version",)),
    Tool("performance", "perf", "Linux performance profiler", ("--version",)),
    Tool("build", "cargo", "Rust build system", ("--version",)),
    Tool("build", "rustc", "Rust compiler", ("--version",)),
    Tool("build", "clang", "C/C++ compiler", ("--version",)),
    Tool("build", "gcc", "C compiler", ("--version",)),
    Tool("build", "cmake", "Cross-platform build generator", ("--version",)),
    Tool("build", "meson", "Build system", ("--version",)),
    Tool("build", "ninja", "Build executor", ("--version",)),
    Tool("build", "dotnet", ".NET SDK", ("--info",)),
    Tool("build", "node", "Node.js runtime", ("--version",)),
    Tool("build", "uv", "Python project/package runner", ("--version",)),
    Tool("package", "flatpak-builder", "Flatpak application builder", ("--version",)),
    Tool("package", "appimagetool", "AppImage builder", ("--version",)),
    Tool("package", "desktop-file-validate", "Desktop entry validator", ("--version",)),
    Tool("package", "appstreamcli", "AppStream validator", ("--version",)),
    Tool("review", "grim", "Wayland screenshot capture", ("-h",)),
    Tool("review", "hyprctl", "Hyprland window geometry/query", ("version",)),
    Tool("review", "gnome-screenshot", "GNOME screenshot capture", ("--version",)),
    Tool("review", "spectacle", "KDE screenshot capture", ("--version",)),
    Tool("review", "scrot", "X11 screenshot capture", ("--version",)),
    Tool("review", "import", "ImageMagick screenshot capture", ("-version",)),
    Tool("review", "xdotool", "X11 window discovery and input", ("--version",)),
]


def get_version(tool: Tool) -> str | None:
    if not tool.version_args:
        return None
    try:
        result = run_command([tool.command, *tool.version_args], timeout=4)
    except Exception:
        return None
    text = (result.stdout or result.stderr).strip().splitlines()
    return text[0][:300] if text else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--versions", action="store_true", help="Probe tool versions; slower and occasionally noisy.")
    args = parser.parse_args()

    rows = []
    for tool in TOOLS:
        path = shutil.which(tool.command)
        rows.append(
            {
                "category": tool.category,
                "command": tool.command,
                "available": path is not None,
                "path": path,
                "purpose": tool.purpose,
                "version": get_version(tool) if path and args.versions else None,
            }
        )

    if args.as_json:
        print(json.dumps({"tools": rows}, indent=2, ensure_ascii=False))
    else:
        current = None
        for row in rows:
            if row["category"] != current:
                current = row["category"]
                print(f"\n[{current}]")
            mark = "✓" if row["available"] else "·"
            version = f" — {row['version']}" if row["version"] else ""
            print(f"{mark} {row['command']:<24} {row['purpose']}{version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
