#!/usr/bin/env python3
"""Validate the bundled Agent Skill shape without external dependencies."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


def parse_frontmatter(text: str) -> tuple[dict[str, object], str]:
    if not text.startswith("---\n"):
        raise ValueError("SKILL.md must start with YAML frontmatter delimiter '---'.")
    try:
        _, front, body = text.split("---", 2)
    except ValueError as exc:
        raise ValueError("SKILL.md frontmatter is not closed with '---'.") from exc

    try:
        import yaml  # type: ignore

        value = yaml.safe_load(front)
        if not isinstance(value, dict):
            raise ValueError("Frontmatter must be a mapping.")
        return value, body.lstrip("\n")
    except ImportError:
        result: dict[str, object] = {}
        current_map: dict[str, str] | None = None
        for raw in front.splitlines():
            if not raw.strip() or raw.lstrip().startswith("#"):
                continue
            if raw.startswith("  ") and current_map is not None:
                key, sep, value = raw.strip().partition(":")
                if not sep:
                    raise ValueError(f"Unsupported frontmatter line: {raw}")
                current_map[key.strip()] = value.strip().strip('"')
                continue
            key, sep, value = raw.partition(":")
            if not sep:
                raise ValueError(f"Unsupported frontmatter line: {raw}")
            key = key.strip()
            value = value.strip()
            if not value:
                nested: dict[str, str] = {}
                result[key] = nested
                current_map = nested
            else:
                result[key] = value.strip('"')
                current_map = None
        return result, body.lstrip("\n")


def validate(root: Path) -> dict[str, object]:
    errors: list[str] = []
    warnings: list[str] = []
    skill_file = root / "SKILL.md"
    if not skill_file.is_file():
        return {"ok": False, "errors": [f"Missing {skill_file}"], "warnings": []}

    text = skill_file.read_text(encoding="utf-8")
    try:
        meta, body = parse_frontmatter(text)
    except ValueError as exc:
        return {"ok": False, "errors": [str(exc)], "warnings": []}

    name = meta.get("name")
    description = meta.get("description")
    if not isinstance(name, str):
        errors.append("Frontmatter 'name' is required and must be a string.")
    else:
        if len(name) > 64 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            errors.append("'name' must be <=64 characters, lowercase alphanumeric with single hyphens.")
        if root.name != name:
            errors.append(f"Directory name {root.name!r} must match skill name {name!r}.")

    if not isinstance(description, str) or not description.strip():
        errors.append("Frontmatter 'description' is required and must be non-empty.")
    elif len(description) > 1024:
        errors.append("Frontmatter 'description' exceeds 1024 characters.")

    compatibility = meta.get("compatibility")
    if compatibility is not None and (not isinstance(compatibility, str) or len(compatibility) > 500):
        errors.append("'compatibility' must be a string of at most 500 characters.")

    metadata = meta.get("metadata")
    if metadata is not None:
        if not isinstance(metadata, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in metadata.items()):
            errors.append("'metadata' must map strings to strings.")

    lines = body.count("\n") + 1
    rough_tokens = len(re.findall(r"\w+|[^\w\s]", body))
    if lines > 500:
        warnings.append(f"SKILL.md body has {lines} lines; Agent Skills recommends <=500.")
    if rough_tokens > 5000:
        warnings.append(f"SKILL.md body is roughly {rough_tokens} tokens; recommended <=5000.")

    refs = re.findall(r"\]\(([^)]+)\)", body)
    for ref in refs:
        if "://" in ref or ref.startswith("#"):
            continue
        ref_path = (root / ref).resolve()
        try:
            ref_path.relative_to(root.resolve())
        except ValueError:
            errors.append(f"Reference leaves skill root: {ref}")
            continue
        if not ref_path.exists():
            errors.append(f"Referenced file does not exist: {ref}")
        if len(Path(ref).parts) > 2:
            warnings.append(f"Reference is more than one directory deep from SKILL.md: {ref}")

    for directory in ("scripts", "references", "assets"):
        if not (root / directory).exists():
            warnings.append(f"Optional directory absent: {directory}/")

    return {
        "ok": not errors,
        "skill": name,
        "version": metadata.get("version") if isinstance(metadata, dict) else None,
        "lines": lines,
        "roughTokens": rough_tokens,
        "errors": errors,
        "warnings": sorted(set(warnings)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    result = validate(args.root.resolve())
    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"Agent Skill: {result.get('skill') or '<unknown>'}")
        for warning in result["warnings"]:
            print(f"WARNING: {warning}")
        for error in result["errors"]:
            print(f"ERROR: {error}")
        print("PASS" if result["ok"] else "FAIL")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
