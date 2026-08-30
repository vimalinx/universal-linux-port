from __future__ import annotations

import hashlib
import html
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any

from .contract import catalog
from .core import NotesApp, utc_now


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def render_snapshot_svg(snapshot: dict[str, Any], output: Path) -> None:
    resources = snapshot.get("resources", [])
    receipts = snapshot.get("recentReceipts", [])
    width = 1080
    row_height = 46
    height = max(620, 310 + len(resources[:8]) * row_height + len(receipts[:5]) * 34)
    active = snapshot.get("context", {}).get("activeNote") or "none"
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" rx="22" fill="#f6f7f9"/>',
        '<rect x="28" y="28" width="1024" height="84" rx="16" fill="#ffffff" stroke="#d7dce2"/>',
        '<text x="58" y="72" font-family="sans-serif" font-size="28" font-weight="700" fill="#1d2430">HAI Notes · Review Snapshot</text>',
        f'<text x="58" y="96" font-family="monospace" font-size="14" fill="#5d6675">state r{snapshot.get("state", {}).get("revision")} · {snapshot.get("state", {}).get("count")} notes · active {html.escape(str(active))}</text>',
        '<text x="48" y="154" font-family="sans-serif" font-size="20" font-weight="700" fill="#1d2430">Semantic resources</text>',
    ]
    y = 180
    for item in resources[:8]:
        uri = html.escape(str(item.get("uri")))
        title = html.escape(str(item.get("title")))
        lines.extend(
            [
                f'<rect x="42" y="{y}" width="996" height="38" rx="9" fill="#ffffff" stroke="#e0e4e9"/>',
                f'<text x="58" y="{y + 25}" font-family="sans-serif" font-size="16" fill="#222b38">{title}</text>',
                f'<text x="430" y="{y + 25}" font-family="monospace" font-size="12" fill="#687386">r{item.get("revision")} · {item.get("bodyCharacters")} chars · {uri}</text>',
            ]
        )
        y += row_height
    if not resources:
        lines.append(f'<text x="58" y="{y + 20}" font-family="sans-serif" font-size="16" fill="#687386">No notes yet.</text>')
        y += 46
    y += 20
    lines.append(f'<text x="48" y="{y}" font-family="sans-serif" font-size="20" font-weight="700" fill="#1d2430">Recent capability receipts</text>')
    y += 26
    for receipt in receipts[-5:]:
        capability = html.escape(str(receipt.get("capability")))
        actor = html.escape(str(receipt.get("actor", {}).get("type")))
        status = html.escape(str(receipt.get("status")))
        tx = html.escape(str(receipt.get("id")))
        lines.append(f'<text x="58" y="{y}" font-family="monospace" font-size="13" fill="#3c4655">{capability} · {actor} · {status} · {tx}</text>')
        y += 32
    if not receipts:
        lines.append(f'<text x="58" y="{y}" font-family="sans-serif" font-size="16" fill="#687386">No transactions yet.</text>')
    lines.extend(
        [
            f'<text x="48" y="{height - 48}" font-family="monospace" font-size="12" fill="#7b8492">Generated {html.escape(str(snapshot.get("generatedAt")))}</text>',
            '</svg>',
        ]
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def generate_snapshot(app: NotesApp, json_output: Path, svg_output: Path) -> dict[str, Any]:
    snapshot = app.semantic_snapshot()
    write_json(json_output, snapshot)
    render_snapshot_svg(snapshot, svg_output)
    return {"snapshot": str(json_output), "visual": str(svg_output), "stateRevision": snapshot["state"]["revision"]}


def write_capabilities(output: Path) -> dict[str, Any]:
    value = catalog()
    write_json(output, value)
    return value


def _source_size_kb(project: Path) -> float:
    total = sum(path.stat().st_size for path in (project / "src").rglob("*.py"))
    return total / 1024


def benchmark(project: Path, output: Path, iterations: int = 25) -> dict[str, Any]:
    startup_samples: list[float] = []
    operation_samples: list[float] = []
    with tempfile.TemporaryDirectory(prefix="hai-notes-bench-") as temp:
        temp_root = Path(temp)
        for index in range(iterations):
            state = temp_root / f"state-{index}.json"
            start = time.perf_counter_ns()
            app = NotesApp(state)
            app.list_notes()
            startup_samples.append((time.perf_counter_ns() - start) / 1_000_000)

            start = time.perf_counter_ns()
            created = app.create_note("Benchmark", "content", actor="system")
            note = created["resource"]
            updated = app.update_note(note["id"], note["revision"], body="updated", actor="system")
            app.delete_note(note["id"], updated["resource"]["revision"], actor="system")
            operation_samples.append((time.perf_counter_ns() - start) / 1_000_000)

    result = {
        "schema": "hai-benchmark/0.1",
        "application": "org.vimalinx.HAINotes",
        "version": "0.1.0",
        "generatedAt": utc_now(),
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "machine": platform.machine(),
            "iterations": iterations,
        },
        "metrics": {
            "startup.core_init_ms": {
                "value": statistics.median(startup_samples),
                "unit": "ms",
                "samples": startup_samples,
            },
            "operations.roundtrip_ms": {
                "value": statistics.median(operation_samples),
                "unit": "ms",
                "samples": operation_samples,
            },
            "package.source_kb": {
                "value": _source_size_kb(project),
                "unit": "KiB",
            },
        },
    }
    write_json(output, result)
    return result


def compare_performance(baseline_path: Path, current: dict[str, Any], report_path: Path) -> dict[str, Any]:
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    objectives = [
        ("startup.core_init_ms", "lower", 25.0),
        ("operations.roundtrip_ms", "lower", 25.0),
        ("package.source_kb", "lower", 100.0),
    ]
    rows = []
    passed = True
    for metric, direction, limit in objectives:
        old = float(baseline["metrics"][metric]["value"])
        now = float(current["metrics"][metric]["value"])
        unit = current["metrics"][metric]["unit"]
        improvement = ((old - now) / abs(old) * 100) if direction == "lower" and old else 0.0
        metric_passed = improvement >= -limit
        passed = passed and metric_passed
        rows.append({"metric": metric, "baseline": old, "current": now, "unit": unit, "improvementPercent": improvement, "passed": metric_passed})
    report = {
        "schema": "hai-benchmark-comparison/0.1",
        "generatedAt": utc_now(),
        "passed": passed,
        "metrics": rows,
    }
    lines = [
        "# HAI Notes Performance Report",
        "",
        f"Overall: **{'PASS' if passed else 'FAIL'}**",
        "",
        "| Metric | Baseline | Current | Improvement | Result |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for row in rows:
        lines.append(
            f"| `{row['metric']}` | {row['baseline']:.3f} {row['unit']} | {row['current']:.3f} {row['unit']} | "
            f"{row['improvementPercent']:+.2f}% | {'PASS' if row['passed'] else 'FAIL'} |"
        )
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_json(report_path.with_suffix(".json"), report)
    return report


def run_self_test(project: Path, output: Path) -> dict[str, Any]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(project / "src") + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    result = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=project,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=120,
    )
    record = {
        "schema": "hai-test-report/0.1",
        "generatedAt": utc_now(),
        "exitCode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "passed": result.returncode == 0,
    }
    write_json(output, record)
    return record


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_review_bundle(project: Path, app: NotesApp, output: Path) -> dict[str, Any]:
    review = project / "review"
    benchmarks = project / "benchmarks"
    generate_snapshot(app, review / "snapshot.json", review / "snapshot.svg")
    write_capabilities(review / "capabilities.json")
    current = benchmark(project, benchmarks / "current.json")
    compare_performance(benchmarks / "baseline.json", current, review / "performance-report.md")
    run_self_test(project, review / "test-report.json")

    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    declared = [
        project / "hai-app.yaml",
        project / "docs" / "AGENT.md",
        project / "packaging" / "org.vimalinx.HAINotes.desktop",
        review,
        benchmarks,
        app.events_path,
        app.receipts_path,
        app.state_path,
    ]
    files: list[dict[str, Any]] = []
    for candidate in declared:
        if not candidate.exists():
            continue
        sources = [candidate] if candidate.is_file() else [path for path in candidate.rglob("*") if path.is_file()]
        for source in sources:
            try:
                relative = source.relative_to(project)
            except ValueError:
                relative = Path("runtime") / source.name
            destination = output / "evidence" / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            files.append({"path": destination.relative_to(output).as_posix(), "bytes": destination.stat().st_size, "sha256": _sha(destination)})

    index = {
        "schema": "hai-review-bundle/0.1",
        "application": "org.vimalinx.HAINotes",
        "generatedAt": utc_now(),
        "manifest": "evidence/hai-app.yaml",
        "files": sorted(files, key=lambda item: item["path"]),
    }
    write_json(output / "index.json", index)
    lines = ["# HAI Notes Review Bundle", "", f"Generated: `{index['generatedAt']}`", "", "| File | Bytes | SHA-256 |", "| --- | ---: | --- |"]
    lines.extend(f"| `{item['path']}` | {item['bytes']} | `{item['sha256']}` |" for item in index["files"])
    (output / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    archive = output.with_suffix(".zip")
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as handle:
        for path in sorted(p for p in output.rglob("*") if p.is_file()):
            handle.write(path, path.relative_to(output.parent))
    return {"output": str(output), "archive": str(archive), "files": len(files)}
