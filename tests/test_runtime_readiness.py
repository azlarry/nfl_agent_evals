import copy
import json

import pytest

from agent_evals.config import Config
from agent_evals.paths import ROOT
from agent_evals.readiness import assess_reports
from agent_evals.scoring import score


def report(name, model, planning, correct):
    return {
        "config": Config(name, model, planning=planning).dict(),
        "model_identity": {"digest": "digest-" + model},
        "mode": "model",
        "code": {"sha": "code", "dirty": False},
        "dataset_commit": "source",
        "dataset_sha256": "data",
        "golden_sha256": "golden",
        "records": [
            {
                "id": "lookup-001",
                "score": {"accuracy": correct},
                "output": {
                    "answer": "Result" if correct else "Cannot answer",
                    "status": "answered" if correct else "cannot_answer",
                    "values": {"rows": [{"value": 143}]} if correct else {},
                    "citations": ["SELECT value"] if correct else [],
                },
                "trace": [
                    {
                        "node": "tool",
                        "tool": "query_stats",
                        "result": {"ok": True, "rows": [{"value": 143}]},
                    }
                ]
                if correct
                else [],
            }
        ],
    }


def matrix(small_planning=True):
    return [
        report("small-direct", "small", False, False),
        report("small-planning", "small", True, small_planning),
        report("large-direct", "large", False, True),
        report("large-planning", "large", True, True),
    ]


def test_false_abstention_is_measured_when_same_runtime_has_proof():
    reports = matrix()
    result = assess_reports(reports, {"lookup-001"})
    assert result["ready"]
    assert result["quality_failures"]["small-direct"] == ["lookup-001"]
    assert result["supporting_configurations"]["small-direct"] == ["small-planning"]
    assert not reports[0]["records"][0]["score"]["accuracy"]


def test_empty_probe_cannot_be_ready():
    assert not assess_reports([], {"lookup-001"})["ready"]


def test_one_model_cannot_supply_proof_for_another():
    result = assess_reports(matrix(False), {"lookup-001"})
    assert not result["ready"]
    assert not result["supporting_configurations"]["small-direct"]


def test_runtime_settings_and_source_revision_must_match():
    reports = matrix()
    reports[1]["config"]["context_window"] *= 2
    assert not assess_reports(reports, {"lookup-001"})["ready"]
    reports = matrix()
    reports[1]["code"]["sha"] = "another-code-version"
    assert not assess_reports(reports, {"lookup-001"})["ready"]


@pytest.mark.parametrize("status", [500, 503])
def test_transport_failure_still_blocks_despite_other_config_proof(status):
    reports = matrix()
    reports[0]["records"][0]["trace"] = [
        {
            "node": "act",
            "model_response": {
                "http_status": status,
                "server_error": "backend unavailable",
            },
        }
    ]
    result = assess_reports(reports, {"lookup-001"})
    assert not result["ready"]
    assert "transport/session failure" in result["issues"]["small-direct"]


@pytest.mark.parametrize("kind", ["parser", "json"])
def test_model_output_failures_remain_scored_quality_results(kind):
    reports = matrix()
    record = reports[0]["records"][0]
    record["output"]["status"] = "incomplete"
    if kind == "parser":
        record["output"]["answer"] = "Repeated server tool-parser errors"
        record["trace"] = [
            {
                "node": "act",
                "model_response": {
                    "http_status": 500,
                    "server_error": "error parsing tool call: invalid JSON",
                },
            }
        ]
    else:
        record["output"]["answer"] = "Agent error: JSONDecodeError"
        record["trace"] = [
            {"node": "error", "type": "JSONDecodeError", "error": "invalid JSON"}
        ]
    result = assess_reports(reports, {"lookup-001"})
    assert result["ready"] and result["quality_failures"]["small-direct"]
    assert not record["score"]["accuracy"]


def test_prior_connection_evidence_can_support_later_quality_failures():
    current = report("small-direct", "small", False, False)
    prior = report("small-planning", "small", True, True)
    assert assess_reports([current], {"lookup-001"}, [prior])["ready"]
    prior["golden_sha256"] = "different-golden"
    assert not assess_reports([current], {"lookup-001"}, [prior])["ready"]


def test_missing_rows_or_no_sql_proof_are_not_quality_only_failures():
    reports = matrix()
    reports[1]["records"][0]["trace"] = []
    assert not assess_reports(reports, {"lookup-001"})["ready"]
    reports = matrix()
    reports[0]["records"] += copy.deepcopy(reports[0]["records"])
    assert not assess_reports(reports, {"lookup-001"})["ready"]


def test_saved_connection_results_keep_their_original_scores():
    folder = ROOT / "reports/connection-2026-12-08"
    paths = sorted(folder.glob("*-model-*.json"))
    reports = [json.loads(p.read_text()) for p in paths]
    assert len(reports) == 4
    cases = {
        c["id"]: c
        for c in map(json.loads, (ROOT / "evals/golden.jsonl").read_text().splitlines())
    }
    for saved in reports:
        for record in saved["records"]:
            assert record["score"] == score(cases[record["id"]], record["output"])
    result = assess_reports(reports, {"lookup-001"})
    assert result["ready"]
    assert result["quality_failures"]["small-direct"] == ["lookup-001"]
    assert not json.loads((folder / "readiness.json").read_text())["ready"]
