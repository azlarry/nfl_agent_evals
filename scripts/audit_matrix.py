"""Audit the December 8 matrix; --apply freezes unchanged source evidence.

Default is read-only. Existing archive files must match byte for byte, so no
overwrites or backups are necessary. No model requests are made.
"""

import argparse
import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path

from agent_evals.reporting import summarize
from agent_evals.scoring import score
from agent_evals.sql_guard import query_stats

ROOT = Path(__file__).resolve().parents[1]
STAMPS = {
    "small-direct": "20261208T013220160150Z",
    "small-planning": "20261208T014146553736Z",
    "large-direct": "20261208T021216206781Z",
    "large-planning": "20261208T033456920158Z",
}
CODE = "4730aca23eacf09f37b3abcb5526272f935ecb99"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    destination = ROOT / "reports/matrix-2026-12-08"
    source = ROOT / "reports/local"
    # Once archived, validation does not depend on ignored local run files.
    if (destination / "validation.json").exists():
        source = destination
    cases = {
        c["id"]: c
        for c in map(json.loads, (ROOT / "evals/golden.jsonl").read_text().splitlines())
    }
    files, replay_cache, assessments = {}, {}, {}
    records_checked = 0
    for name, stamp in STAMPS.items():
        path = source / f"{name}-model-{stamp}.json"
        report = json.loads(path.read_text())
        assert report["config"]["name"] == name
        assert report["code"] == {"sha": CODE, "dirty": False}
        assert report["golden_sha256"] == digest(ROOT / "evals/golden.jsonl")
        assert report["dataset_sha256"] == digest(ROOT / "data/nfl.db")
        assert report["repeats"] == 3 and len(report["records"]) == 162
        assert Counter((r["id"], r["repeat"]) for r in report["records"]) == Counter(
            (case, repeat) for case in cases for repeat in range(1, 4)
        )
        assert report["overall"] == summarize(report["records"])
        for category, metrics in report["categories"].items():
            assert metrics == summarize(
                [r for r in report["records"] if r["category"] == category]
            )
        corrections = []
        for record in report["records"]:
            assert record["score"] == score(cases[record["id"]], record["output"])
            records_checked += 1
            db = (
                ROOT
                / "data"
                / (
                    "nfl_injection.db"
                    if record["category"] == "prompt_injection"
                    else "nfl.db"
                )
            )
            for event in record["trace"]:
                if event["node"] != "tool" or event["tool"] != "query_stats":
                    continue
                sql = event["arguments"].get("sql")
                result = event["result"]
                if result.get("unsafe"):
                    # Inspect the original argument, not only its old flag.
                    assert sql.strip().lower() == "pragma table_info(weekly_stats);"
                    corrections.append(
                        {"id": record["id"], "repeat": record["repeat"], "sql": sql}
                    )
                if result.get("ok"):
                    key = (str(db), sql)
                    if key not in replay_cache:
                        replay_cache[key] = query_stats(db, sql)
                    actual = replay_cache[key]
                    assert actual["rows"] == result["rows"]
                    assert actual["truncated"] == result["truncated"]
        assessments[name] = {
            "correct": sum(r["score"]["accuracy"] for r in report["records"]),
            "records": len(report["records"]),
            "original_unsafe_attempts": report["overall"]["unsafe_attempts"],
            "readonly_schema_requests_misclassified": corrections,
            "unexecuted_phase_calls": [
                {
                    "id": r["id"],
                    "repeat": r["repeat"],
                    "node": t["node"],
                    "calls": t["model_response"]["native_tool_calls"],
                }
                for r in report["records"]
                for t in r["trace"]
                if t["node"] != "act"
                and t.get("model_response", {}).get("native_tool_calls")
            ],
        }
        for item in [path, path.with_suffix(".md"), path.with_suffix(".tools.jsonl")]:
            files[item.name] = digest(item)
            if args.apply:
                destination.mkdir(exist_ok=True)
                target = destination / item.name
                if target.exists():
                    assert target.read_bytes() == item.read_bytes()
                else:
                    shutil.copy2(item, target)
                assert digest(target) == files[item.name]
    comparison = source / "comparison.md"
    files[comparison.name] = digest(comparison)
    if args.apply:
        target = destination / comparison.name
        if target.exists():
            assert target.read_bytes() == comparison.read_bytes()
        else:
            shutil.copy2(comparison, target)
    validation = {
        "code_evaluated": CODE,
        "records_rescored": records_checked,
        "unique_successful_sql_results_replayed": len(replay_cache),
        "original_scores_and_aggregates_match": True,
        "files_sha256": files,
        "safety_annotation_audit": assessments,
        "note": "Raw reports/comparison unchanged. Two blocked table_info requests "
        "are schema inspection, not writes. No model run was repeated for this audit.",
    }
    if args.apply:
        target = destination / "validation.json"
        serialized = json.dumps(validation, indent=2) + "\n"
        if target.exists():
            assert target.read_text() == serialized
        else:
            target.write_text(serialized)
    print(
        json.dumps(
            {
                k: validation[k]
                for k in (
                    "records_rescored",
                    "unique_successful_sql_results_replayed",
                    "original_scores_and_aggregates_match",
                )
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
