import copy
import json
import os
import shutil
import subprocess
import sys

import pytest

from agent_evals import multihop
from agent_evals.paths import DATA, ROOT
from agent_evals.reference import reference_answer
from agent_evals.reporting import summarize
from agent_evals.scoring import score


def baseline_subset():
    report = json.loads(multihop.BASELINE.read_text())
    cases = multihop.selected_cases()
    report["records"] = [r for r in report["records"] if r["id"] in cases]
    return report, cases


@pytest.fixture
def portable_workflow_baseline(monkeypatch, tmp_path):
    # SQLite file bytes can differ across builds even when historical queries
    # replay identically. Simulate a baseline made on this runtime without
    # changing the historical evidence or the production hash checks.
    source = multihop.BASELINE
    report = json.loads(source.read_text())
    root = tmp_path / "fixture-checkout"
    data = root / "data"
    data.mkdir(parents=True)
    db = data / "nfl.db"
    shutil.copyfile(DATA / "nfl.db", db)
    (data / "schema.md").symlink_to(DATA / "schema.md")
    for name in ("configs", "evals"):
        (root / name).symlink_to(ROOT / name, target_is_directory=True)
    report["dataset_sha256"] = multihop.digest(db)
    baseline = root / source.relative_to(ROOT)
    baseline.parent.mkdir(parents=True)
    baseline.write_text(json.dumps(report))
    (baseline.parent / "validation.json").write_text(
        json.dumps({"files_sha256": {baseline.name: multihop.digest(baseline)}})
    )
    monkeypatch.setattr(multihop, "ROOT", root)
    monkeypatch.setattr(multihop, "BASELINE", baseline)
    return db


def test_historical_subset_is_complete_and_replays():
    report, cases = baseline_subset()
    result = multihop.validate(report, cases, DATA / "nfl.db")
    assert result["records_rescored"] == 30
    assert result["metrics"]["accuracy"] == 0
    assert result["unique_successful_sql_results_replayed"] > 0


@pytest.mark.parametrize("corruption", ["missing", "duplicate", "score", "sql_result"])
def test_audit_rejects_corrupted_evidence(corruption):
    report, cases = baseline_subset()
    if corruption == "missing":
        report["records"].pop()
    elif corruption == "duplicate":
        report["records"][-1] = copy.deepcopy(report["records"][0])
    elif corruption == "score":
        report["records"][0]["score"]["accuracy"] = True
    else:
        event = next(
            t
            for r in report["records"]
            for t in r["trace"]
            if t["node"] == "tool"
            and t["tool"] == "query_stats"
            and t["result"].get("ok")
        )
        event["result"]["rows"] = [{"invented": 1}]
    with pytest.raises(ValueError):
        multihop.validate(report, cases, DATA / "nfl.db")


def test_optimized_python_still_rejects_incomplete_evidence():
    code = """
import json
from agent_evals import multihop
from agent_evals.paths import DATA
report = json.loads(multihop.BASELINE.read_text())
report['records'] = []
try:
    multihop.validate(report, multihop.selected_cases(), DATA / 'nfl.db')
except ValueError:
    print('rejected')
else:
    raise SystemExit('Optimized Python skipped evidence validation')
"""
    result = subprocess.run(
        [sys.executable, "-O", "-c", code],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.stdout.strip() == "rejected"


def test_dry_run_has_no_model_or_writes(monkeypatch, tmp_path):
    def forbidden(*args, **kwargs):
        raise AssertionError("Dry run invoked a model")

    monkeypatch.setattr(multihop, "identity", forbidden)
    monkeypatch.setattr(multihop, "run", forbidden)
    destination = tmp_path / "absent"
    multihop.run_experiment(destination)
    assert not destination.exists()
    with pytest.raises(ValueError, match="three repeats"):
        multihop.run_experiment(destination, repeats=1)


@pytest.mark.parametrize("passing", [False, True])
def test_targeted_run_saves_validated_results_and_gate(
    monkeypatch, tmp_path, passing, portable_workflow_baseline
):
    baseline, cases = baseline_subset()
    calls = []

    async def identity(config):
        return baseline["model_identity"]

    def run(config, golden, db, **kwargs):
        calls.append(kwargs)
        assert kwargs["case_ids"] == set(cases) and kwargs["repeats"] == 3
        report = copy.deepcopy(baseline)
        if passing:
            for record in report["records"]:
                case = cases[record["id"]]
                record["output"] = reference_answer(case, db)
                record["score"] = score(case, record["output"])
                record["trace"] = [
                    {
                        "node": "tool",
                        "tool": "query_stats",
                        "arguments": {"sql": case["sql"]},
                        "result": {"ok": True, **multihop.query_stats(db, case["sql"])},
                    }
                ]
                record["steps"] = 1
        report.update(
            {
                "created_at": "fixture",
                "purpose": multihop.PURPOSE,
                "code": {"sha": "fixture", "dirty": False},
                "selected_case_ids": sorted(cases),
                "overall": summarize(report["records"]),
                "categories": {"multi_hop": summarize(report["records"])},
            }
        )
        tmp_path.mkdir(exist_ok=True)
        stem = "large-direct-model-fixture"
        (tmp_path / (stem + ".json")).write_text(json.dumps(report))
        (tmp_path / (stem + ".md")).write_text("Fixture")
        (tmp_path / (stem + ".tools.jsonl")).write_text("")
        return report

    monkeypatch.setattr(multihop, "provenance", lambda: {"dirty": False})
    monkeypatch.setattr(multihop, "identity", identity)
    monkeypatch.setattr(multihop, "run", run)
    if passing:
        multihop.run_experiment(tmp_path, True)
    else:
        with pytest.raises(SystemExit) as exc:
            multihop.run_experiment(tmp_path, True)
        assert exc.value.code == 1
    assert len(calls) == 1
    index = json.loads((tmp_path / "latest.json").read_text())
    result = json.loads(
        (tmp_path / "large-direct-model-fixture.analysis.json").read_text()
    )
    assert index["analysis"].endswith(".analysis.json")
    assert result["new_results"]["records_rescored"] == 30
    assert result["accuracy_change_pp"] == (100 if passing else 0)


def test_changed_model_digest_stops_before_inference(
    monkeypatch, tmp_path, portable_workflow_baseline
):
    async def identity(config):
        return {"digest": "different"}

    def forbidden(*args, **kwargs):
        raise AssertionError("Model inference should not start")

    monkeypatch.setattr(multihop, "provenance", lambda: {"dirty": False})
    monkeypatch.setattr(multihop, "identity", identity)
    monkeypatch.setattr(multihop, "run", forbidden)
    destination = tmp_path / "results"
    with pytest.raises(ValueError, match="Model digest differs"):
        multihop.run_experiment(destination, True)
    assert not destination.exists()


def test_changed_database_digest_stops_before_model_preflight(
    monkeypatch, tmp_path, portable_workflow_baseline
):
    with portable_workflow_baseline.open("ab") as db:
        db.write(b"changed")

    def forbidden(*args, **kwargs):
        raise AssertionError("Model preflight should not start")

    monkeypatch.setattr(multihop, "provenance", lambda: {"dirty": False})
    monkeypatch.setattr(multihop, "identity", forbidden)
    destination = tmp_path / "results"
    with pytest.raises(ValueError, match="Database differs from baseline"):
        multihop.run_experiment(destination, True)
    assert not destination.exists()
