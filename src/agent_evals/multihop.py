"""Targeted issue #1 experiment, retaining the historical baseline unchanged."""

import asyncio
import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path

from agent_evals.config import load_config
from agent_evals.model import LocalModel
from agent_evals.paths import ROOT
from agent_evals.reporting import summarize
from agent_evals.run import provenance, run
from agent_evals.scoring import score
from agent_evals.sql_guard import query_stats

BASELINE = (
    ROOT
    / "reports/matrix-2026-12-08"
    / ("large-direct-model-20261208T021216206781Z.json")
)
ISSUE = "https://github.com/azlarry/nfl_agent_evals/issues/1"
PURPOSE = "multihop-schema-guidance"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def selected_cases():
    cases = [
        json.loads(line)
        for line in (ROOT / "evals/golden.jsonl").read_text().splitlines()
    ]
    return {c["id"]: c for c in cases if c["category"] == "multi_hop"}


def validate(report, cases, db):
    """Check every trial and replay successful SQL; never change model outputs."""
    records = report["records"]
    expected = Counter((ident, repeat) for ident in cases for repeat in range(1, 4))
    assert Counter((r["id"], r["repeat"]) for r in records) == expected
    assert report["repeats"] == 3
    for record in records:
        case = cases[record["id"]]
        assert record["category"] == "multi_hop"
        assert record["question"] == case["question"]
        assert record["score"] == score(case, record["output"])
        if record["output"]["status"] == "answered":
            executed = {
                t["arguments"]["sql"]
                for t in record["trace"]
                if t["node"] == "tool"
                and t["tool"] == "query_stats"
                and t["result"].get("ok")
            }
            citations = set(record["output"]["citations"])
            assert citations and citations <= executed
    successful, empty = {}, 0
    for record in records:
        for event in record["trace"]:
            if event["node"] != "tool" or event["tool"] != "query_stats":
                continue
            result = event["result"]
            if not result.get("ok"):
                continue
            sql = event["arguments"]["sql"]
            if sql not in successful:
                successful[sql] = query_stats(db, sql)
            actual = successful[sql]
            assert actual["rows"] == result["rows"]
            assert actual["truncated"] == result["truncated"]
            empty += result["rows"] == []
    return {
        "records_rescored": len(records),
        "unique_successful_sql_results_replayed": len(successful),
        "empty_sql_results": empty,
        "metrics": summarize(records),
    }


async def identity(config):
    model = LocalModel(config)
    try:
        return await model.identity()
    finally:
        await model.close()


def run_experiment(out_dir: Path, apply=False, repeats=3):
    if repeats != 3:
        raise ValueError("This experiment requires exactly three repeats")
    if not apply:
        print("Dry run: issue #1; GPT-OSS direct, ten multi-hop cases × three repeats.")
        print("Keep model/config/golden/database unchanged; change schema guidance.")
        print(
            "Save full reports and validate scores/SQL against the historical subset."
        )
        print("Historical comparison is not a randomized causal experiment.")
        print("Use --apply to run; no full matrix or model downloads.")
        return
    if provenance()["dirty"]:
        raise ValueError("Commit or preserve work first: a clean checkout is required")
    baseline = json.loads(BASELINE.read_text())
    hashes = json.loads((BASELINE.parent / "validation.json").read_text())[
        "files_sha256"
    ]
    assert digest(BASELINE) == hashes[BASELINE.name]
    config = load_config(ROOT / "configs/large-direct.yaml")
    assert config.dict() == baseline["config"]
    assert digest(ROOT / "evals/golden.jsonl") == baseline["golden_sha256"]
    db = ROOT / "data/nfl.db"
    assert digest(db) == baseline["dataset_sha256"]
    cases = selected_cases()
    assert len(cases) == 10
    subset = {
        **baseline,
        "records": [r for r in baseline["records"] if r["id"] in cases],
    }
    before = validate(subset, cases, db)
    installed = asyncio.run(identity(config))
    if installed["digest"] != baseline["model_identity"]["digest"]:
        raise ValueError("Model digest differs from baseline; no experiment started")
    schema_sha = digest(ROOT / "data/schema.md")
    report = run(
        config,
        ROOT / "evals/golden.jsonl",
        db,
        repeats=3,
        out_dir=out_dir,
        case_ids=set(cases),
        purpose=PURPOSE,
    )
    assert report["config"] == baseline["config"]
    assert report["model_identity"]["digest"] == installed["digest"]
    assert not report["code"]["dirty"]
    assert digest(db) == baseline["dataset_sha256"] == report["dataset_sha256"]
    assert digest(ROOT / "evals/golden.jsonl") == report["golden_sha256"]
    assert digest(ROOT / "data/schema.md") == schema_sha
    assert report["purpose"] == PURPOSE
    assert set(report["selected_case_ids"]) == set(cases)
    after = validate(report, cases, db)
    assert report["overall"] == after["metrics"]
    assert report["categories"] == {"multi_hop": after["metrics"]}
    stem = f"{config.name}-model-{report['created_at']}"
    paths = [out_dir / (stem + suffix) for suffix in (".json", ".md", ".tools.jsonl")]
    assessment = {
        "issue": ISSUE,
        "intervention": "Table-specific schema guidance; "
        "no agent/config/scorer changes",
        "comparison_limit": "Historical baseline, not randomized or held out. "
        "Cases are development regressions. Later SQL guard validation differs "
        "from baseline code; successful baseline SQL was replayed with it. "
        "Hardware load and server version were not controlled.",
        "baseline_report": str(BASELINE.relative_to(ROOT)),
        "baseline_sha256": digest(BASELINE),
        "baseline_code": baseline["code"],
        "evaluated_code": report["code"],
        "schema_sha256": schema_sha,
        "baseline_subset": before,
        "new_results": after,
        "accuracy_change_pp": 100
        * (after["metrics"]["accuracy"] - before["metrics"]["accuracy"]),
        "files_sha256": {p.name: digest(p) for p in paths},
    }
    target = out_dir / (stem + ".analysis.json")
    if target.exists():
        raise ValueError("Analysis already exists; preserve evidence")
    target.write_text(json.dumps(assessment, indent=2) + "\n")
    latest = out_dir / "latest.json"
    if latest.exists():
        shutil.copy2(latest, latest.with_suffix(".json.bak"))
    latest.write_text(
        json.dumps({"report": str(paths[0]), "analysis": str(target)}, indent=2) + "\n"
    )
    assert json.loads(latest.read_text())["analysis"] == str(target)
    print(
        f"Validated baseline {before['metrics']['accuracy']:.1%}; "
        f"new {after['metrics']['accuracy']:.1%}."
    )
    print(str(target))
    if after["metrics"]["accuracy"] < config.accuracy_threshold:
        print(
            "All 30 trials saved and validated; accuracy is below the 50% quality gate."
        )
        raise SystemExit(1)
