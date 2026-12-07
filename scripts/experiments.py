#!/usr/bin/env python3
"""Execute all four configs, retain all results, and write a single comparison."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from agent_evals.compare import compare  # noqa: E402
from agent_evals.config import load_config  # noqa: E402
from agent_evals.model import LocalModel  # noqa: E402
from agent_evals.readiness import SMOKE_CASES, readiness_issues  # noqa: E402
from agent_evals.run import run  # noqa: E402


async def preflight(configs):
    for config in configs:
        model = LocalModel(config)
        try:
            await model.identity()
        finally:
            await model.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--repeat", type=int, default=3)
    p.add_argument("--smoke", action="store_true", help="Only run the 32-case probe")
    p.add_argument("--out-dir", type=Path, default=ROOT / "reports/local")
    a = p.parse_args()
    configs = [
        load_config(ROOT / "configs" / f"{name}.yaml")
        for name in ("small-direct", "small-planning", "large-direct", "large-planning")
    ]
    if not a.apply:
        print("Dry run: first run 8 cases × 4 configs as an integration probe.")
        if not a.smoke:
            print(
                f"Then {len(configs)} configs × 54 cases × {a.repeat} repeats, "
                "only if all probes pass."
            )
        print("Models: " + ", ".join(sorted({c.model for c in configs})))
        print("Start a local Ollama server with both models; use --apply to run.")
        return
    if a.repeat < 1:
        raise ValueError("repeat must be positive")
    asyncio.run(preflight(configs))  # No partial experiment if a model is absent.
    smoke_reports = []
    issues = {}
    for config in configs:
        report = run(
            config,
            ROOT / "evals/golden.jsonl",
            ROOT / "data/nfl.db",
            repeats=1,
            out_dir=a.out_dir / "smoke",
            case_ids=SMOKE_CASES,
            purpose="smoke",
        )
        smoke_reports.append(report)
        issues[config.name] = readiness_issues(report)
    readiness_path = a.out_dir / "smoke/readiness.json"
    if readiness_path.exists():
        readiness_path.with_suffix(".json.bak").write_text(readiness_path.read_text())
    readiness_path.write_text(
        json.dumps(
            {
                "ready": not any(issues.values()),
                "issues": issues,
                "report_stamps": [r["created_at"] for r in smoke_reports],
            },
            indent=2,
        )
        + "\n"
    )
    if any(issues.values()):
        print(
            "Integration probe failed; full matrix was not started. See "
            + str(readiness_path)
        )
        raise SystemExit(1)
    if a.smoke:
        print("Integration probe passed for all four configurations.")
        return
    reports = []
    for config in configs:
        report = run(
            config,
            ROOT / "evals/golden.jsonl",
            ROOT / "data/nfl.db",
            repeats=a.repeat,
            out_dir=a.out_dir,
        )
        reports.append(report)
    comparison = a.out_dir / "comparison.md"
    if comparison.exists():
        comparison.with_suffix(".md.bak").write_text(comparison.read_text())
    comparison.write_text(compare(reports))
    # Machine-readable index avoids asking a human to copy report filenames.
    latest_path = a.out_dir / "latest.json"
    if latest_path.exists():
        latest_path.with_suffix(".json.bak").write_text(latest_path.read_text())
    latest_path.write_text(
        json.dumps(
            {
                "configs": [r["config"]["name"] for r in reports],
                "comparison": str(comparison),
            },
            indent=2,
        )
        + "\n"
    )
    if any(
        r["overall"]["accuracy"] < r["config"]["accuracy_threshold"] for r in reports
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
