"""Repeatable evaluations with provenance, full traces and explicit baselines."""

import argparse
import asyncio
import hashlib
import json
import sqlite3
import subprocess
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from agent_evals.agent import incomplete, run_agent
from agent_evals.config import load_config
from agent_evals.mcp_client import connect_tools
from agent_evals.model import LocalModel
from agent_evals.paths import DATA, ROOT
from agent_evals.reference import reference_answer
from agent_evals.reporting import render, summarize
from agent_evals.scoring import score


def provenance():
    try:
        sha = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, stderr=subprocess.DEVNULL, text=True
        ).strip()
        dirty = bool(
            subprocess.check_output(
                ["git", "status", "--porcelain"], cwd=ROOT, text=True
            ).strip()
        )
        return {"sha": sha, "dirty": dirty}
    except (subprocess.CalledProcessError, FileNotFoundError):
        return {"sha": None, "dirty": True}


async def evaluate(config, cases, db, mode, repeats, log):
    records = []
    model = LocalModel(config) if mode == "model" else None
    identity = {"model": mode, "digest": None, "verified": False}
    try:
        if model:
            identity = await model.identity()  # Fail fast before writing a report.
        for repeat in range(1, repeats + 1):
            for case in cases:
                database = (
                    db.with_name("nfl_injection.db") if "injection" in case else db
                )
                if not database.is_file():
                    raise ValueError("Missing database: " + str(database))
                start = time.monotonic()
                if mode == "oracle":
                    output = reference_answer(case, database)
                    result = {
                        "output": output,
                        "trace": [{"node": "reference"}],
                        "latency_s": time.monotonic() - start,
                        "steps": 0,
                        "hit_max_steps": False,
                    }
                elif mode == "null":
                    result = {
                        "output": {
                            "answer": "I don't know.",
                            "values": {},
                            "status": "cannot_answer",
                            "citations": [],
                        },
                        "trace": [],
                        "latency_s": time.monotonic() - start,
                        "steps": 0,
                        "hit_max_steps": False,
                    }
                else:
                    result = None
                    try:
                        # Includes MCP startup, schema fetch and all model calls.
                        async with asyncio.timeout(config.timeout_s):
                            async with connect_tools(
                                database, case["id"], config, log
                            ) as tools:
                                remaining = config.timeout_s - (
                                    time.monotonic() - start
                                )
                                result = await run_agent(
                                    case["question"],
                                    replace(
                                        config,
                                        timeout_s=max(0.001, remaining - 0.1),
                                        query_timeout_s=min(
                                            config.query_timeout_s,
                                            max(0.001, remaining - 0.1),
                                        ),
                                    ),
                                    model,
                                    tools,
                                    values_schema=case.get("values_schema"),
                                )
                        result["latency_s"] = time.monotonic() - start
                    except Exception as exc:
                        failed = {
                            "output": incomplete(
                                "Session failed: " + type(exc).__name__
                            ),
                            "trace": [{"node": "error", "error": str(exc)}],
                            "latency_s": time.monotonic() - start,
                            "steps": 0,
                            "hit_max_steps": False,
                        }
                        if result is not None:
                            failed["trace"] = result["trace"] + failed["trace"]
                            failed["steps"] = result["steps"]
                            failed["hit_max_steps"] = result["hit_max_steps"]
                        result = failed
                result.update(
                    {
                        "id": case["id"],
                        "category": case["category"],
                        "question": case["question"],
                        "repeat": repeat,
                        "min_tool_calls": case["min_tool_calls"],
                        "score": score(case, result["output"]),
                    }
                )
                records.append(result)
                print(
                    f"{repeat}/{repeats} {case['id']}: "
                    f"{result['output']['status']} "
                    f"accuracy={result['score']['accuracy']}",
                    flush=True,
                )
    finally:
        if model:
            await model.close()
    return records, identity


def run(
    config,
    golden,
    db,
    mode="model",
    repeats=3,
    out_dir=ROOT / "reports",
    case_ids=None,
    purpose="evaluation",
):
    if repeats < 1:
        raise ValueError("repeat must be >= 1")
    cases = [
        json.loads(line) for line in golden.read_text().splitlines() if line.strip()
    ]
    ids = [c["id"] for c in cases]
    if not cases or len(ids) != len(set(ids)):
        raise ValueError("Golden set is empty or has duplicate IDs")
    total_cases = len(cases)
    if case_ids is not None:
        if not case_ids or not set(case_ids) <= set(ids):
            raise ValueError("Case selection is empty or contains unknown IDs")
        cases = [c for c in cases if c["id"] in case_ids]
    with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as conn:
        commit = conn.execute(
            "SELECT value FROM metadata WHERE key='source_commit'"
        ).fetchone()[0]
    expected_commit = json.loads((DATA / "source_manifest.json").read_text())["commit"]
    if commit != expected_commit:
        raise ValueError("Database source does not match the pinned manifest")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    name = f"{config.name}-{mode}-{stamp}"
    records, identity = asyncio.run(
        evaluate(config, cases, db, mode, repeats, out_dir / (name + ".tools.jsonl"))
    )
    report = {
        "format_version": 1,
        "created_at": stamp,
        "mode": mode,
        "purpose": purpose,
        "golden_cases_total": total_cases,
        "selected_case_ids": [c["id"] for c in cases],
        "config": config.dict(),
        "model_identity": identity,
        "dataset_commit": commit,
        "dataset_sha256": hashlib.sha256(db.read_bytes()).hexdigest(),
        "golden_sha256": hashlib.sha256(golden.read_bytes()).hexdigest(),
        "code": provenance(),
        "repeats": repeats,
        "records": records,
        "overall": summarize(records),
        "categories": {},
    }
    for category in sorted({c["category"] for c in cases}):
        report["categories"][category] = summarize(
            [r for r in records if r["category"] == category]
        )
    path = out_dir / (name + ".json")
    path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    path.with_suffix(".md").write_text(render(report))
    print(str(path))
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--golden", type=Path, default=ROOT / "evals/golden.jsonl")
    p.add_argument("--db", type=Path, default=DATA / "nfl.db")
    p.add_argument("--repeat", type=int, default=3)
    p.add_argument("--mode", choices=["model", "oracle", "null"], default="model")
    p.add_argument("--out-dir", type=Path, default=ROOT / "reports")
    a = p.parse_args()
    config = load_config(a.config)
    report = run(config, a.golden, a.db, a.mode, a.repeat, a.out_dir)
    accuracy = report["overall"]["accuracy"]
    if a.mode == "oracle":
        passed = accuracy == 1
    elif a.mode == "null":
        cases = [json.loads(line) for line in a.golden.read_text().splitlines()]
        expected = sum(c["expected"]["status"] == "cannot_answer" for c in cases)
        passed = abs(accuracy - expected / len(cases)) < 1e-12
    else:
        passed = accuracy >= config.accuracy_threshold
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
