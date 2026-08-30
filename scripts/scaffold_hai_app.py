#!/usr/bin/env python3
"""Create a runnable HAI-App Python reference skeleton from the bundled example."""

from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--app-id", required=True, help="Reverse-DNS ID, e.g. org.example.MyApp")
    parser.add_argument("--name", required=True)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    if not re.fullmatch(r"[a-z][a-z0-9]*(?:\.[A-Za-z][A-Za-z0-9]*){2,}", args.app_id):
        parser.error("--app-id must be a reverse-DNS ID with at least three components")
    destination = args.destination.expanduser().resolve()
    if destination.exists():
        if not args.force:
            parser.error(f"destination exists: {destination}; pass --force to replace it")
        shutil.rmtree(destination)

    skill_root = Path(__file__).resolve().parents[1]
    template = skill_root / "examples" / "hai-notes"
    shutil.copytree(template, destination, ignore=shutil.ignore_patterns(".venv", "__pycache__", ".pytest_cache", "runtime", "review", "review-bundle*"))

    replacements = {
        "org.vimalinx.HAINotes": args.app_id,
        "HAI Notes": args.name,
        "HAI Notes Reference Application": f"{args.name} HAI-App Skeleton",
    }
    for path in destination.rglob("*"):
        if not path.is_file() or path.suffix.lower() in {".png", ".jpg", ".jpeg", ".zip"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        new_text = text
        for old, new in replacements.items():
            new_text = new_text.replace(old, new)
        if new_text != text:
            path.write_text(new_text, encoding="utf-8")

    print(f"Created HAI-App skeleton at {destination}")
    print("The sample package/module name remains 'hai_notes'; rename it only if that improves the real project.")
    print(f"Validate: python {skill_root / 'scripts' / 'validate_hai_app.py'} {destination / 'hai-app.yaml'} --strict")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
