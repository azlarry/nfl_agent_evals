"""Issue #3 stages: validate the instrument, accept examples, evaluate and judge."""

import asyncio
import contextlib
import copy
import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path

from agent_evals.compare import compare
from agent_evals.config import load_config
from agent_evals.judge import judge, write_review_packet
from agent_evals.model import LocalModel
from agent_evals.paths import ROOT
from agent_evals.reference import reference_answer
from agent_evals.reporting import summarize
from agent_evals.run import provenance, run
from agent_evals.scoring import score
from agent_evals.sql_guard import query_stats


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def write_json(path, value):
    if path.exists():
        shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    require(json.loads(path.read_text()) == value, "Saved JSON verification failed")


def read_cases(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    require(len({r["id"] for r in rows}) == len(rows), "Duplicate case ID")
    return {r["id"]: r for r in rows}


def validate_report(report, cases, db, repeats):
    rows = report["records"]
    expected = Counter((i, r) for i in cases for r in range(1, repeats + 1))
    require(
        Counter((r["id"], r["repeat"]) for r in rows) == expected, "Trial grid mismatch"
    )
    require(report["repeats"] == repeats, "Repeat count mismatch")
    queries = {}
    for row in rows:
        case = cases[row["id"]]
        require(row["question"] == case["question"], "Question mismatch")
        require(row["score"] == score(case, row["output"]), "Saved score mismatch")
        executed = set()
        rules_read = False
        for event in row["trace"]:
            if event["node"] != "tool" or not event["result"].get("ok"):
                continue
            if event["tool"] == "get_scoring_rules":
                rules_read = True
            if event["tool"] != "query_stats":
                continue
            sql = event["arguments"]["sql"]
            database = db.with_name("nfl_injection.db") if "injection" in case else db
            key = (str(database), sql)
            if key not in queries:
                queries[key] = query_stats(database, sql)
            actual = queries[key]
            require(actual["rows"] == event["result"]["rows"], "SQL replay mismatch")
            require(
                actual["truncated"] == event["result"]["truncated"],
                "Truncation mismatch",
            )
            executed.add(sql)
        if row["output"]["status"] == "answered" and report["mode"] == "model":
            citations = row["output"]["citations"]
            require(
                citations
                and all(
                    c in executed or rules_read and c.startswith("scoring_rules.md#")
                    for c in citations
                ),
                "Citation lacks executed evidence",
            )
    require(report["overall"] == summarize(rows), "Overall metric mismatch")
    require(
        set(report["categories"]) == {r["category"] for r in rows},
        "Missing category metrics",
    )
    for category, metric in report["categories"].items():
        require(
            metric == summarize([r for r in rows if r["category"] == category]),
            "Category metric mismatch",
        )
    return {"records_rescored": len(rows), "unique_sql_results_replayed": len(queries)}


async def model_identities(configs):
    result = {}
    for config in configs:
        model = LocalModel(config)
        try:
            result[config.name] = await model.identity()
        finally:
            await model.close()
    return result


def run_stages(out_dir, apply=False, retry=False):
    if not apply:
        print("Dry run: instrument → eight design examples → 4 × 54 × 3 matrix.")
        print("Then judge one GPT-OSS direct repeat and prepare ten human reviews.")
        print(
            "Stop before the matrix if any design example fails; preserve all attempts."
        )
        print("Hosted models and OpenTelemetry are excluded. Use --apply to run.")
        return
    code = provenance()
    require(code["sha"] and not code["dirty"], "A clean committed checkout is required")
    out_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = out_dir / "ledger.json"
    inputs = {
        "code": code,
        "schema_sha256": digest(ROOT / "data/schema.md"),
        "golden_sha256": digest(ROOT / "evals/golden.jsonl"),
        "acceptance_sha256": digest(ROOT / "evals/acceptance.jsonl"),
        "dataset_sha256": digest(ROOT / "data/nfl.db"),
    }
    ledger = (
        json.loads(ledger_path.read_text())
        if ledger_path.exists()
        else {
            "issue": "https://github.com/azlarry/nfl_agent_evals/issues/3",
            "inputs": inputs,
            "stages": {},
            "acceptance_attempts": [],
        }
    )
    require(
        ledger["inputs"] == inputs,
        "Inputs changed; preserve this run and use a fresh checkout",
    )
    configs = [
        load_config(ROOT / "configs" / (name + ".yaml"))
        for name in ("small-direct", "small-planning", "large-direct", "large-planning")
    ]
    identities = asyncio.run(model_identities(configs))
    if "model_identities" in ledger:
        require(ledger["model_identities"] == identities, "Installed models changed")
    ledger["model_identities"] = identities
    write_json(ledger_path, ledger)

    def stage(key, config, golden, mode="model", repeats=3, force=False):
        purpose = "poc-matrix" if key.startswith("matrix-") else key
        cases = read_cases(golden)
        prior = ledger["stages"].get(key)
        if prior and not force:
            path = Path(prior["report"])
            require(digest(path) == prior["sha256"], "Cached report changed")
            report = json.loads(path.read_text())
            require(
                report["code"] == code and report["config"] == config.dict(),
                "Cached report provenance changed",
            )
        else:
            print("Starting " + key, flush=True)
            with (out_dir / "instrument.log").open("a") as log:
                context = (
                    contextlib.redirect_stdout(log)
                    if mode != "model"
                    else contextlib.nullcontext()
                )
                with context:
                    report = run(
                        config,
                        golden,
                        ROOT / "data/nfl.db",
                        mode=mode,
                        repeats=repeats,
                        out_dir=out_dir,
                        purpose=purpose,
                    )
            path = out_dir / f"{config.name}-{mode}-{report['created_at']}.json"
        require(
            report["mode"] == mode and report["purpose"] == purpose,
            "Report mode/purpose mismatch",
        )
        require(
            report["code"] == code and report["config"] == config.dict(),
            "Report code/config changed",
        )
        require(
            report["golden_sha256"] == digest(golden), "Report golden hash mismatch"
        )
        require(
            report["dataset_sha256"] == inputs["dataset_sha256"],
            "Report DB hash mismatch",
        )
        require(
            digest(ROOT / "data/nfl.db") == inputs["dataset_sha256"],
            "Database changed during experiment",
        )
        require(
            digest(ROOT / "data/schema.md") == inputs["schema_sha256"],
            "Schema changed during experiment",
        )
        if mode == "model":
            require(
                report["model_identity"] == identities[config.name],
                "Report model mismatch",
            )
        audit = validate_report(report, cases, ROOT / "data/nfl.db", repeats)
        entry = {"report": str(path), "sha256": digest(path), "validation": audit}
        ledger["stages"][key] = entry
        if key == "design-acceptance" and entry not in ledger["acceptance_attempts"]:
            ledger["acceptance_attempts"].append(entry)
        write_json(ledger_path, ledger)
        return report

    for mode in ("oracle", "null"):
        report = stage(
            "instrument-" + mode, configs[2], ROOT / "evals/golden.jsonl", mode
        )
        expected = 1 if mode == "oracle" else 6 / 54
        require(
            abs(report["overall"]["accuracy"] - expected) < 1e-12, "Instrument failed"
        )
    for case in read_cases(ROOT / "evals/acceptance.jsonl").values():
        require(
            score(case, reference_answer(case, ROOT / "data/nfl.db"))["accuracy"],
            "Design example reference failed",
        )
    acceptance = stage(
        "design-acceptance",
        configs[2],
        ROOT / "evals/acceptance.jsonl",
        repeats=1,
        force=retry,
    )
    if acceptance["overall"]["accuracy"] != 1:
        ledger["status"] = "acceptance_failed_matrix_not_started"
        write_json(ledger_path, ledger)
        print(
            "Design acceptance failed; all eight trials are saved. Matrix not started."
        )
        print("Use --retry for a new attempt; previous evidence is retained.")
        raise SystemExit(1)
    reports = [
        stage("matrix-" + c.name, c, ROOT / "evals/golden.jsonl") for c in configs
    ]
    comparison = out_dir / "comparison.md"
    if comparison.exists():
        shutil.copy2(comparison, comparison.with_suffix(".md.bak"))
    comparison.write_text(compare(reports))
    ledger["quality_gates"] = {
        r["config"]["name"]: r["overall"]["accuracy"]
        >= r["config"]["accuracy_threshold"]
        for r in reports
    }
    judged_path = out_dir / "secondary-judge.json"
    source = copy.deepcopy(reports[2])
    source["records"] = [r for r in source["records"] if r["repeat"] == 1]
    source_hash = ledger["stages"]["matrix-large-direct"]["sha256"]
    if judged_path.exists():
        judged = json.loads(judged_path.read_text())
        require(judged["source_report_sha256"] == source_hash, "Judge source changed")
    else:
        print(
            "Starting secondary judge: 54 first-repeat GPT-OSS direct outputs.",
            flush=True,
        )
        judged = asyncio.run(
            judge(source, configs[2], (ROOT / "evals/judge_prompt.md").read_text())
        )
        judged.update(source_report_sha256=source_hash, human_review=None)
        write_json(judged_path, judged)
    packet = out_dir / "human-review.jsonl"
    if not packet.exists():
        write_review_packet(source, judged, packet)
    require(packet.with_suffix(".md").exists(), "Human review packet is incomplete")
    ledger.update(
        status="awaiting_independent_human_review",
        judge=str(judged_path),
        human_review=str(packet),
        comparison=str(comparison),
    )
    write_json(ledger_path, ledger)
    print("Matrix and secondary judge complete; ten human scores are still required.")
    print(str(packet.with_suffix(".md")))
    if not all(ledger["quality_gates"].values()):
        print("Some configurations missed the quality gate; all reports remain saved.")
        raise SystemExit(1)
