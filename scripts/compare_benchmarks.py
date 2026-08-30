#!/usr/bin/env python3
"""Compare HAI benchmark results against manifest performance objectives."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

from _common import dump_json, load_structured, utc_now


def metric_value(doc: dict[str, Any], metric: str) -> tuple[float, str]:
    item = doc.get("metrics", {}).get(metric)
    if not isinstance(item, dict) or not isinstance(item.get("value"), (int, float)):
        raise KeyError(f"metric {metric!r} is missing or has no numeric value")
    return float(item["value"]), str(item.get("unit", ""))


def compare(
    baseline: dict[str, Any],
    current: dict[str, Any],
    objectives: list[dict[str, Any]],
) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    errors: list[str] = []
    for objective in objectives:
        metric = objective.get("metric")
        if not isinstance(metric, str):
            continue
        direction = objective.get("direction", "lower")
        threshold = float(objective.get("maxRegressionPercent", 0))
        try:
            base, base_unit = metric_value(baseline, metric)
            now, current_unit = metric_value(current, metric)
        except KeyError as exc:
            errors.append(str(exc))
            continue
        unit = current_unit or base_unit or str(objective.get("unit", ""))
        if base_unit and current_unit and base_unit != current_unit:
            errors.append(f"metric {metric!r} unit mismatch: {base_unit!r} vs {current_unit!r}")
            continue

        if direction == "lower":
            improvement = 0.0 if base == 0 and now == 0 else ((base - now) / abs(base) * 100 if base != 0 else -math.inf)
            passed = improvement >= -threshold
        elif direction == "higher":
            improvement = 0.0 if base == 0 and now == 0 else ((now - base) / abs(base) * 100 if base != 0 else math.inf)
            passed = improvement >= -threshold
        elif direction == "target":
            target = objective.get("target")
            if not isinstance(target, (int, float)):
                errors.append(f"metric {metric!r} direction 'target' requires numeric target")
                continue
            old_distance = abs(base - float(target))
            new_distance = abs(now - float(target))
            improvement = 0.0 if old_distance == 0 and new_distance == 0 else ((old_distance - new_distance) / old_distance * 100 if old_distance else -math.inf)
            passed = improvement >= -threshold
        else:
            errors.append(f"metric {metric!r} has unsupported direction {direction!r}")
            continue

        rows.append(
            {
                "metric": metric,
                "baseline": base,
                "current": now,
                "unit": unit,
                "direction": direction,
                "priority": objective.get("priority", "medium"),
                "maxRegressionPercent": threshold,
                "improvementPercent": improvement,
                "passed": passed,
            }
        )

    return {
        "schema": "hai-benchmark-comparison/0.1",
        "generatedAt": utc_now(),
        "baselineApplication": baseline.get("application"),
        "currentApplication": current.get("application"),
        "passed": not errors and all(row["passed"] for row in rows),
        "metrics": rows,
        "errors": errors,
    }


def markdown_report(result: dict[str, Any]) -> str:
    lines = [
        "# Performance Comparison",
        "",
        f"Generated: `{result['generatedAt']}`",
        "",
        f"Overall: **{'PASS' if result['passed'] else 'FAIL'}**",
        "",
        "| Metric | Baseline | Current | Change | Limit | Result |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in result["metrics"]:
        change = row["improvementPercent"]
        change_text = "n/a" if not math.isfinite(change) else f"{change:+.2f}%"
        unit = row["unit"]
        lines.append(
            f"| `{row['metric']}` | {row['baseline']:.4g} {unit} | {row['current']:.4g} {unit} | "
            f"{change_text} | -{row['maxRegressionPercent']:.2f}% | {'PASS' if row['passed'] else 'FAIL'} |"
        )
    if result["errors"]:
        lines.extend(["", "## Errors", ""] + [f"- {error}" for error in result["errors"]])
    lines.extend(
        [
            "",
            "Positive change means improvement relative to the declared direction. A negative change is a regression.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--manifest", type=Path, required=True, help="HAI-App manifest containing performance objectives.")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--json-output", type=Path)
    parser.add_argument("--strict", action="store_true", help="Exit non-zero when any objective exceeds its regression limit.")
    args = parser.parse_args()

    baseline = load_structured(args.baseline)
    current = load_structured(args.current)
    manifest = load_structured(args.manifest)
    if not all(isinstance(doc, dict) for doc in (baseline, current, manifest)):
        parser.error("baseline, current, and manifest must contain objects")
    objectives = manifest.get("performance", {}).get("objectives", [])
    if not isinstance(objectives, list) or not objectives:
        parser.error("manifest contains no performance objectives")

    result = compare(baseline, current, objectives)
    report_text = markdown_report(result)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(report_text, encoding="utf-8")
    else:
        print(report_text)
    if args.json_output:
        dump_json(args.json_output, result)
    return 1 if args.strict and not result["passed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
