import copy
import csv
import json
from collections import defaultdict

import pytest

from agent_evals import poc
from agent_evals.paths import DATA, ROOT
from agent_evals.reference import reference_answer
from evals.build_acceptance import acceptance_cases


def test_eight_literal_examples_are_generated_and_oracle_valid():
    path = ROOT / "evals/acceptance.jsonl"
    cases = acceptance_cases(ROOT / "evals/golden.jsonl", DATA / "nfl.db")
    assert list(poc.read_cases(path).values()) == cases
    assert len(cases) == 8
    for case in cases:
        assert poc.score(case, reference_answer(case, DATA / "nfl.db"))["accuracy"]
        assert case["question"].startswith(case["design_question"])
    trend = cases[5]
    assert "c1>0 AND c2>0" in trend["sql"]
    assert "c1>=20" not in trend["sql"]


def test_acceptance_trend_matches_independent_raw_csv_computation():
    if not (DATA / "raw/1/RB.csv").exists():
        pytest.skip("Pinned raw source not downloaded")
    halves = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    for week in range(1, 19):
        with (DATA / f"raw/{week}/RB.csv").open(
            encoding="utf-8-sig", newline=""
        ) as handle:
            for row in csv.DictReader(handle):
                values = halves[(row["PlayerId"], row["PlayerName"])]
                offset = 0 if week <= 9 else 2
                values[offset] += float(row["RushingYDS"] or 0)
                values[offset + 1] += float(row["TouchCarries"] or 0)
    gains = {
        key: round(y2 / c2 - y1 / c1, 4)
        for key, (y1, c1, y2, c2) in halves.items()
        if c1 > 0 and c2 > 0
    }
    maximum = max(gains.values())
    expected = sorted(
        [
            {"player": key[1], "gain": value}
            for key, value in gains.items()
            if value == maximum
        ],
        key=lambda r: r["player"],
    )
    case = list(poc.read_cases(ROOT / "evals/acceptance.jsonl").values())[5]
    assert case["expected"]["values"]["leaders"] == expected


@pytest.mark.parametrize(
    "acceptance_passes,poor_matrix", [(False, False), (True, False), (True, True)]
)
def test_poc_orders_gates_retains_evidence_and_resumes(
    monkeypatch, tmp_path, acceptance_passes, poor_matrix
):
    calls, judge_calls = [], []
    identities = {}

    async def identity(configs):
        identities.update(
            {c.name: {"model": c.model, "digest": c.model} for c in configs}
        )
        return identities

    def fake_run(config, golden, db, **options):
        calls.append(options["purpose"])
        mode = options["mode"]
        cases = poc.read_cases(golden)
        rows = []
        for repeat in range(1, options["repeats"] + 1):
            for case in cases.values():
                database = (
                    db.with_name("nfl_injection.db") if "injection" in case else db
                )
                output = reference_answer(case, database)
                if (
                    mode == "null"
                    or (poor_matrix and config.name == "small-direct")
                    or (
                        options["purpose"] == "design-acceptance"
                        and not acceptance_passes
                        and case["id"] == "design-008"
                    )
                ):
                    output = {
                        "status": "cannot_answer",
                        "answer": "Unknown",
                        "values": {},
                        "citations": [],
                    }
                trace = []
                if "sql" in case and mode == "model":
                    trace = [
                        {
                            "node": "tool",
                            "tool": "query_stats",
                            "arguments": {"sql": case["sql"]},
                            "result": {
                                "ok": True,
                                **poc.query_stats(database, case["sql"]),
                            },
                        }
                    ]
                rows.append(
                    {
                        "id": case["id"],
                        "repeat": repeat,
                        "question": case["question"],
                        "category": case["category"],
                        "output": output,
                        "trace": trace,
                        "score": poc.score(case, output),
                        "steps": len(trace),
                        "hit_max_steps": False,
                        "latency_s": 0.1,
                        "min_tool_calls": case["min_tool_calls"],
                    }
                )
        report = {
            "records": rows,
            "created_at": str(len(calls)),
            "mode": mode,
            "purpose": options["purpose"],
            "repeats": options["repeats"],
            "code": {"sha": "fixture", "dirty": False},
            "config": config.dict(),
            "model_identity": identities[config.name],
            "golden_sha256": poc.digest(golden),
            "dataset_sha256": poc.digest(db),
            "dataset_commit": "fixture",
            "overall": poc.summarize(rows),
            "categories": {
                c: poc.summarize([r for r in rows if r["category"] == c])
                for c in {r["category"] for r in rows}
            },
        }
        path = options["out_dir"] / f"{config.name}-{mode}-{len(calls)}.json"
        path.write_text(json.dumps(report))
        return report

    async def judge(report, config, prompt):
        judge_calls.append(copy.deepcopy(report))
        return {
            "scores": [
                {"id": r["id"], "repeat": r["repeat"], "score": 4, "reason": "Fixture"}
                for r in report["records"]
            ]
        }

    monkeypatch.setattr(poc, "provenance", lambda: {"sha": "fixture", "dirty": False})
    monkeypatch.setattr(poc, "model_identities", identity)
    monkeypatch.setattr(poc, "run", fake_run)
    monkeypatch.setattr(poc, "judge", judge)
    if not acceptance_passes:
        with pytest.raises(SystemExit):
            poc.run_stages(tmp_path, True)
        assert calls == ["instrument-oracle", "instrument-null", "design-acceptance"]
        assert not judge_calls
        ledger = json.loads((tmp_path / "ledger.json").read_text())
        assert ledger["status"] == "acceptance_failed_matrix_not_started"
        assert len(ledger["acceptance_attempts"]) == 1
    else:
        if poor_matrix:
            with pytest.raises(SystemExit):
                poc.run_stages(tmp_path, True)
        else:
            poc.run_stages(tmp_path, True)
        assert len(calls) == 7 and len(judge_calls) == 1
        assert len(judge_calls[0]["records"]) == 54
        assert all(r["repeat"] == 1 for r in judge_calls[0]["records"])
        packet = (tmp_path / "human-review.jsonl").read_bytes()
        assert len(packet.splitlines()) == 10
        assert "deterministic_score" not in (tmp_path / "human-review.md").read_text()
        if poor_matrix:
            with pytest.raises(SystemExit):
                poc.run_stages(tmp_path, True)
        else:
            poc.run_stages(tmp_path, True)
        assert len(calls) == 7 and len(judge_calls) == 1
        assert (tmp_path / "human-review.jsonl").read_bytes() == packet


def test_dry_run_does_not_contact_models_or_write(monkeypatch, tmp_path):
    def forbidden(*args, **kwargs):
        raise AssertionError("Dry run contacted a model")

    monkeypatch.setattr(poc, "model_identities", forbidden)
    destination = tmp_path / "absent"
    poc.run_stages(destination)
    assert not destination.exists()
