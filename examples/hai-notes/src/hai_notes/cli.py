from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .contract import catalog
from .core import NotesApp
from .errors import HAINotesError
from .review import benchmark, build_review_bundle, compare_performance, generate_snapshot, run_self_test, write_capabilities


def emit(value: Any, *, as_json: bool = False) -> None:
    if as_json or isinstance(value, (dict, list)):
        print(json.dumps(value, indent=2, ensure_ascii=False))
    else:
        print(value)


def add_json_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true", dest="as_json")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hai-notes", description="Human/AI co-native notes reference application.")
    parser.add_argument("--state", type=Path, help="Override state path. Defaults to $HAI_NOTES_STATE or XDG data directory.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("gui", help="Launch the Tk GUI human surface.")
    p.add_argument("--title", default="HAI Notes")

    sub.add_parser("mcp", help="Run the MCP stdio Agent surface.")

    p = sub.add_parser("capabilities", help="Discover canonical capabilities and bindings.")
    add_json_flag(p)
    p.add_argument("--output", type=Path)

    p = sub.add_parser("resources", help="List resource URIs and revisions.")
    add_json_flag(p)

    p = sub.add_parser("context", help="Read shared semantic context.")
    add_json_flag(p)

    p = sub.add_parser("list", help="List notes.")
    add_json_flag(p)

    p = sub.add_parser("get", help="Read one note.")
    p.add_argument("note_id")
    add_json_flag(p)

    p = sub.add_parser("create", help="Create a note and return a receipt.")
    p.add_argument("--title", required=True)
    p.add_argument("--body", default="")
    p.add_argument("--actor", default="agent", choices=["human", "agent", "system"])
    add_json_flag(p)

    p = sub.add_parser("update", help="Revision-aware note update.")
    p.add_argument("note_id")
    p.add_argument("--expected-revision", type=int, required=True)
    p.add_argument("--title")
    p.add_argument("--body")
    p.add_argument("--actor", default="agent", choices=["human", "agent", "system"])
    add_json_flag(p)

    p = sub.add_parser("delete", help="Revision-aware note deletion.")
    p.add_argument("note_id")
    p.add_argument("--expected-revision", type=int, required=True)
    p.add_argument("--actor", default="agent", choices=["human", "agent", "system"])
    add_json_flag(p)

    p = sub.add_parser("activate", help="Set the shared active-note context.")
    p.add_argument("note_id", nargs="?", help="Omit to clear active note.")
    p.add_argument("--actor", default="agent", choices=["human", "agent", "system"])
    add_json_flag(p)

    p = sub.add_parser("undo", help="Undo a transaction when its resource has not diverged.")
    p.add_argument("transaction_id")
    p.add_argument("--actor", default="agent", choices=["human", "agent", "system"])
    add_json_flag(p)

    p = sub.add_parser("review-snapshot", help="Generate semantic JSON and deterministic visual SVG review outputs.")
    p.add_argument("--json-output", type=Path, default=Path("review/snapshot.json"))
    p.add_argument("--svg-output", type=Path, default=Path("review/snapshot.svg"))
    add_json_flag(p)

    p = sub.add_parser("benchmark", help="Measure the reference core and optionally compare to baseline.")
    p.add_argument("--output", type=Path, default=Path("benchmarks/current.json"))
    p.add_argument("--iterations", type=int, default=25)
    p.add_argument("--compare", type=Path)
    p.add_argument("--report", type=Path, default=Path("review/performance-report.md"))
    add_json_flag(p)

    p = sub.add_parser("self-test", help="Run the bundled integration tests and emit a structured report.")
    p.add_argument("--output", type=Path, default=Path("review/test-report.json"))
    add_json_flag(p)

    p = sub.add_parser("review-bundle", help="Regenerate semantic, visual, test and performance evidence as one ZIP.")
    p.add_argument("--output", type=Path, default=Path("review-bundle"))
    add_json_flag(p)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    app = NotesApp(args.state)
    project = Path.cwd().resolve()

    try:
        match args.command:
            case "gui":
                from .gui import run_gui

                run_gui(app, title=args.title)
                return 0
            case "mcp":
                from .mcp_server import run

                run()
                return 0
            case "capabilities":
                result = catalog()
                if args.output:
                    write_capabilities(args.output.resolve())
                emit(result, as_json=args.as_json)
            case "resources":
                emit(app.list_notes(), as_json=args.as_json)
            case "context":
                emit(app.get_context(), as_json=args.as_json)
            case "list":
                emit(app.list_notes(), as_json=args.as_json)
            case "get":
                emit(app.get_note(args.note_id), as_json=args.as_json)
            case "create":
                emit(app.create_note(args.title, args.body, actor=args.actor), as_json=args.as_json)
            case "update":
                emit(
                    app.update_note(
                        args.note_id,
                        args.expected_revision,
                        title=args.title,
                        body=args.body,
                        actor=args.actor,
                    ),
                    as_json=args.as_json,
                )
            case "delete":
                emit(app.delete_note(args.note_id, args.expected_revision, actor=args.actor), as_json=args.as_json)
            case "activate":
                emit(app.activate_note(args.note_id, actor=args.actor), as_json=args.as_json)
            case "undo":
                emit(app.undo(args.transaction_id, actor=args.actor), as_json=args.as_json)
            case "review-snapshot":
                emit(generate_snapshot(app, args.json_output.resolve(), args.svg_output.resolve()), as_json=args.as_json)
            case "benchmark":
                if args.iterations < 3:
                    parser.error("--iterations must be at least 3")
                current = benchmark(project, args.output.resolve(), iterations=args.iterations)
                result: dict[str, Any] = {"benchmark": current, "output": str(args.output.resolve())}
                if args.compare:
                    result["comparison"] = compare_performance(args.compare.resolve(), current, args.report.resolve())
                    result["report"] = str(args.report.resolve())
                emit(result, as_json=args.as_json)
            case "self-test":
                emit(run_self_test(project, args.output.resolve()), as_json=args.as_json)
            case "review-bundle":
                emit(build_review_bundle(project, app, args.output.resolve()), as_json=args.as_json)
            case _:
                parser.error(f"unknown command {args.command}")
    except HAINotesError as exc:
        payload = exc.as_dict()
        print(json.dumps(payload, ensure_ascii=False), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Interrupted", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
