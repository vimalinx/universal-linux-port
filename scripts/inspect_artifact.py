#!/usr/bin/env python3
"""Collect deterministic static facts about an artifact without executing it."""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import struct
from collections import Counter
from pathlib import Path
from typing import Any

from _common import command_exists, dump_json, run_command, sha256_file, utc_now

MAX_TOOL_OUTPUT = 100_000


def read_magic(path: Path, count: int = 4096) -> bytes:
    with path.open("rb") as handle:
        return handle.read(count)


def classify_magic(data: bytes) -> list[str]:
    labels: list[str] = []
    if data.startswith(b"MZ"):
        labels.append("pe-or-dos")
    if data.startswith(b"\x7fELF"):
        labels.append("elf")
    if data.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        labels.append("zip")
    if data.startswith(b"#!"):
        labels.append("script")
    if data[:4] in {
        b"\xfe\xed\xfa\xce",
        b"\xce\xfa\xed\xfe",
        b"\xfe\xed\xfa\xcf",
        b"\xcf\xfa\xed\xfe",
        b"\xca\xfe\xba\xbe",
        b"\xbe\xba\xfe\xca",
    }:
        labels.append("mach-o")
    if data.startswith(b"\x00asm"):
        labels.append("wasm")
    if data.startswith(b"SQLite format 3\x00"):
        labels.append("sqlite")
    if data.startswith(b"{\n") or data.startswith(b"{"):
        labels.append("json-like")
    return labels


def pe_facts(path: Path, data: bytes) -> dict[str, Any] | None:
    if not data.startswith(b"MZ") or len(data) < 0x40:
        return None
    try:
        pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
        with path.open("rb") as handle:
            handle.seek(pe_offset)
            header = handle.read(264)
        if not header.startswith(b"PE\x00\x00"):
            return {"signatureValid": False, "peOffset": pe_offset}
        machine, sections, timestamp, _, _, optional_size, characteristics = struct.unpack_from("<HHIIIHH", header, 4)
        optional_magic = struct.unpack_from("<H", header, 24)[0] if len(header) >= 26 else None
        machine_names = {
            0x14C: "x86",
            0x8664: "x86_64",
            0x1C0: "arm",
            0xAA64: "arm64",
        }
        return {
            "signatureValid": True,
            "peOffset": pe_offset,
            "machine": machine_names.get(machine, hex(machine)),
            "sections": sections,
            "timestampRaw": timestamp,
            "optionalHeaderBytes": optional_size,
            "optionalMagic": {0x10B: "PE32", 0x20B: "PE32+"}.get(optional_magic, hex(optional_magic) if optional_magic else None),
            "characteristics": hex(characteristics),
        }
    except (OSError, struct.error, ValueError) as exc:
        return {"parseError": str(exc)}


def elf_facts(data: bytes) -> dict[str, Any] | None:
    if not data.startswith(b"\x7fELF") or len(data) < 20:
        return None
    elf_class = {1: "32-bit", 2: "64-bit"}.get(data[4], str(data[4]))
    endian = {1: "little", 2: "big"}.get(data[5], str(data[5]))
    byte_order = "<" if data[5] == 1 else ">"
    machine = struct.unpack_from(byte_order + "H", data, 18)[0]
    machine_names = {3: "x86", 62: "x86_64", 40: "arm", 183: "arm64", 243: "riscv"}
    return {"class": elf_class, "endian": endian, "machine": machine_names.get(machine, str(machine))}


def tool_fact(argv: list[str], timeout: float = 12) -> dict[str, Any]:
    try:
        result = run_command(argv, timeout=timeout)
        return {
            "argv": argv,
            "exitCode": result.returncode,
            "stdout": result.stdout[:MAX_TOOL_OUTPUT],
            "stderr": result.stderr[:MAX_TOOL_OUTPUT],
            "truncated": len(result.stdout) > MAX_TOOL_OUTPUT or len(result.stderr) > MAX_TOOL_OUTPUT,
        }
    except Exception as exc:
        return {"argv": argv, "error": str(exc)}


def inspect_file(path: Path, strings_limit: int) -> dict[str, Any]:
    st = path.stat()
    data = read_magic(path)
    facts: dict[str, Any] = {
        "kind": "file",
        "path": str(path.resolve()),
        "name": path.name,
        "bytes": st.st_size,
        "mode": stat.filemode(st.st_mode),
        "sha256": sha256_file(path),
        "magicLabels": classify_magic(data),
        "pe": pe_facts(path, data),
        "elf": elf_facts(data),
        "tools": {},
    }
    if command_exists("file"):
        facts["tools"]["file"] = tool_fact(["file", "-b", "--", str(path)])
    if "elf" in facts["magicLabels"] and command_exists("readelf"):
        facts["tools"]["readelf-header"] = tool_fact(["readelf", "-h", "--", str(path)])
        facts["tools"]["readelf-dynamic"] = tool_fact(["readelf", "-d", "--", str(path)])
    if "pe-or-dos" in facts["magicLabels"] and command_exists("objdump"):
        facts["tools"]["objdump-private"] = tool_fact(["objdump", "-p", "--", str(path)])
    if command_exists("strings") and strings_limit > 0:
        strings_result = tool_fact(["strings", "-a", "-n", "5", "--", str(path)], timeout=20)
        if "stdout" in strings_result:
            lines = strings_result["stdout"].splitlines()
            strings_result["stdout"] = "\n".join(lines[:strings_limit])
            strings_result["lineLimit"] = strings_limit
            strings_result["truncated"] = bool(strings_result.get("truncated")) or len(lines) > strings_limit
        facts["tools"]["strings"] = strings_result
    return facts


INDICATORS = {
    "electron": ["resources/app.asar", "resources/default_app.asar", "electron.asar"],
    "node-native-addon": [".node"],
    "dotnet": [".deps.json", ".runtimeconfig.json", ".dll"],
    "java": [".jar", ".class"],
    "python": [".py", ".pyc", "python3", "python.exe"],
    "windows-native": [".exe", ".dll", ".sys"],
    "linux-native": [".so", ".desktop", "AppRun"],
    "qt": ["Qt5Core", "Qt6Core", "platforms/libq"],
    "sqlite": [".sqlite", ".sqlite3", ".db"],
}


def inspect_directory(path: Path, max_files: int) -> dict[str, Any]:
    files: list[Path] = []
    dirs = 0
    skipped = 0
    extension_counts: Counter[str] = Counter()
    indicator_hits: dict[str, list[str]] = {key: [] for key in INDICATORS}
    total_bytes = 0

    for root, dirnames, filenames in os.walk(path):
        dirnames.sort()
        filenames.sort()
        dirs += len(dirnames)
        for filename in filenames:
            full = Path(root) / filename
            rel = full.relative_to(path).as_posix()
            if len(files) >= max_files:
                skipped += 1
                continue
            try:
                size = full.stat().st_size
            except OSError:
                size = 0
            total_bytes += size
            files.append(full)
            suffix = full.suffix.lower() or "<none>"
            extension_counts[suffix] += 1
            lower_rel = rel.lower()
            for family, needles in INDICATORS.items():
                for needle in needles:
                    if needle.startswith("."):
                        matched = lower_rel.endswith(needle.lower())
                    else:
                        matched = needle.lower() in lower_rel
                    if matched and len(indicator_hits[family]) < 30:
                        indicator_hits[family].append(rel)
                        break

    manifest_candidates = [
        "package.json",
        "pyproject.toml",
        "Cargo.toml",
        "CMakeLists.txt",
        "meson.build",
        "appxmanifest.xml",
        "Info.plist",
    ]
    manifests = [name for name in manifest_candidates if (path / name).exists()]
    sample = []
    for full in files[: min(len(files), 250)]:
        try:
            st = full.stat()
            sample.append({"path": full.relative_to(path).as_posix(), "bytes": st.st_size})
        except OSError as exc:
            sample.append({"path": full.relative_to(path).as_posix(), "error": str(exc)})

    return {
        "kind": "directory",
        "path": str(path.resolve()),
        "filesObserved": len(files),
        "filesSkippedAfterLimit": skipped,
        "directoriesObserved": dirs,
        "observedBytes": total_bytes,
        "extensionCounts": dict(extension_counts.most_common(50)),
        "indicatorHits": {key: value for key, value in indicator_hits.items() if value},
        "rootManifests": manifests,
        "sampleFiles": sample,
        "note": "Indicator hits are string/path observations, not migration decisions.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--max-files", type=int, default=20_000)
    parser.add_argument("--strings-limit", type=int, default=500)
    args = parser.parse_args()

    target = args.target.expanduser().resolve()
    if not target.exists():
        parser.error(f"target does not exist: {target}")
    if args.max_files < 1:
        parser.error("--max-files must be positive")

    result = {
        "schema": "port-artifact-evidence/0.1",
        "generatedAt": utc_now(),
        "targetExecuted": False,
        "facts": inspect_directory(target, args.max_files) if target.is_dir() else inspect_file(target, args.strings_limit),
    }
    if args.output:
        dump_json(args.output.resolve(), result)
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
