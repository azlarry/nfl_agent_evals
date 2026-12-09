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
from agent_evals.readiness import SMOKE_CASES, assess_reports  # noqa: E402
from agent_evals.run import run  # noqa: E402


async def preflight(configs):
    for config in configs:
        model = LocalModel(config)
        try:
            await model.identity()
        finally:
            await model.close()


def probe(configs, out_dir, case_ids, purpose, evidence_reports=()):
    reports = []
    for config in configs:
        report = run(
            config,
            ROOT / "evals/golden.jsonl",
            ROOT / "data/nfl.db",
            repeats=1,
            out_dir=out_dir,
            case_ids=case_ids,
            purpose=purpose,
        )
        reports.append(report)
    return reports, assess_reports(reports, case_ids, evidence_reports)


def save_readiness(out_dir, reports, assessment, stage):
    path = out_dir / "smoke/readiness.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.with_suffix(".json.bak").write_text(path.read_text())
    path.write_text(
        json.dumps(
            {
                **assessment,
                "stage": stage,
                "report_stamps": [r["created_at"] for r in reports],
            },
            indent=2,
        )
        + "\n"
    )
    return path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--repeat", type=int, default=3)
    p.add_argument(
        "--smoke", action="store_true", help="Only run connection and probe checks"
    )
    p.add_argument(
        "--multi-hop", action="store_true", help="Only run the issue #1 experiment"
    )
    p.add_argument("--out-dir", type=Path, default=ROOT / "reports/local")
    p.add_argument("--poc", action="store_true", help="Issue #3 acceptance workflow")
    p.add_argument(
        "--retry", action="store_true", help="Record a new acceptance attempt"
    )
    a = p.parse_args()
    if a.poc:
        if a.smoke or a.multi_hop:
            p.error("--poc cannot be combined with other experiment modes")
        from agent_evals.poc import run_stages

        run_stages(a.out_dir / "poc", a.apply, a.retry)
        return
    if a.multi_hop:
        if a.smoke:
            p.error("--multi-hop and --smoke cannot be combined")
        from agent_evals.multihop import run_experiment

        run_experiment(a.out_dir / "multihop", a.apply, a.repeat)
        return
    configs = [
        load_config(ROOT / "configs" / f"{name}.yaml")
        for name in ("small-direct", "small-planning", "large-direct", "large-planning")
    ]
    if not a.apply:
        print("Dry run: first 1 lookup × 4 configs; require SQL proof per runtime.")
        print("Quality failures stay scored; transport/setup failures stop the run.")
        print("Then 8 cases × 4 configs as an integration probe.")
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
    connection, assessment = probe(
        configs, a.out_dir / "smoke/connection", {"lookup-001"}, "connection"
    )
    readiness_path = save_readiness(a.out_dir, connection, assessment, "connection")
    if not assessment["ready"]:
        print(
            "Known-answer connection check failed; broader tests were not started. "
            + str(readiness_path)
        )
        raise SystemExit(1)
    smoke_reports, assessment = probe(
        configs, a.out_dir / "smoke", SMOKE_CASES, "smoke", connection
    )
    readiness_path = save_readiness(
        a.out_dir, smoke_reports, assessment, "category_probe"
    )
    if not assessment["ready"]:
        print(
            "Integration probe failed; full matrix was not started. See "
            + str(readiness_path)
        )
        raise SystemExit(1)
    if a.smoke:
        print("Runtime readiness confirmed; quality failures remain in saved reports.")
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
        print(
            "All experiment reports are complete; one or more configurations "
            "missed the accuracy threshold. This is a quality-gate failure."
        )
        raise SystemExit(1)


if __name__ == "__main__":
    main()
