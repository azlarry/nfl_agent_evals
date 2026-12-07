import asyncio
import copy

import httpx
import pytest

from agent_evals.compare import compare
from agent_evals.config import Config
from agent_evals.model import LocalModel
from agent_evals.paths import DATA, ROOT
from agent_evals.readiness import SMOKE_CASES, readiness_issues
from agent_evals.run import run


def probe():
    return {
        "records": [
            {
                "id": i,
                "score": {"accuracy": True},
                "output": {"status": "answered", "answer": "A result"},
                "trace": [
                    {"node": "tool", "tool": "query_stats", "result": {"ok": True}}
                ],
            }
            for i in sorted(SMOKE_CASES)
        ]
    }


def test_probe_requires_known_answer_and_complete_selection():
    report = probe()
    assert not readiness_issues(report)
    report["records"] = [r for r in report["records"] if r["id"] != "lookup-001"]
    assert len(readiness_issues(report)) == 3


def test_protocol_failures_block_matrix_but_wrong_values_remain_measurable():
    report = probe()
    row = next(r for r in report["records"] if r["id"] == "rules_compute-001")
    row["score"]["accuracy"] = False
    assert not readiness_issues(report)  # Quality errors are the point of the eval.
    row["output"] = {"status": "incomplete", "answer": "Agent error: HTTPStatusError"}
    assert "runtime/protocol" in readiness_issues(report)[0]
    anchor = next(r for r in report["records"] if r["id"] == "lookup-001")
    anchor["score"]["accuracy"] = False
    assert "known-answer" in readiness_issues(report)[0]


def test_compare_rejects_smoke_full_mix_and_different_selections():
    a = {
        "dataset_commit": "x",
        "dataset_sha256": "y",
        "golden_sha256": "z",
        "mode": "model",
        "purpose": "smoke",
        "selected_case_ids": ["lookup-001"],
    }
    b = copy.deepcopy(a)
    b["purpose"] = "evaluation"
    with pytest.raises(ValueError, match="smoke tests separately"):
        compare([a, b])
    b = copy.deepcopy(a)
    b["selected_case_ids"] = ["lookup-002"]
    with pytest.raises(ValueError, match="different selected cases"):
        compare([a, b])


def test_runner_case_selection_is_explicit_in_report(tmp_path):
    if not (DATA / "nfl.db").exists():
        pytest.skip("Pinned database not built")
    report = run(
        Config("test", "oracle"),
        ROOT / "evals/golden.jsonl",
        DATA / "nfl.db",
        mode="oracle",
        repeats=1,
        out_dir=tmp_path,
        case_ids=SMOKE_CASES,
        purpose="smoke",
    )
    assert report["overall"]["cases"] == 8 and report["overall"]["accuracy"] == 1
    assert report["golden_cases_total"] == 54
    assert set(report["selected_case_ids"]) == SMOKE_CASES
    assert report["purpose"] == "smoke"


def test_identity_rejects_context_larger_than_model_capacity():
    async def check():
        model = LocalModel(Config("test", "local:8b", context_window=16384))
        await model.close()
        model.client = httpx.AsyncClient(
            base_url=model.config.base_url,
            transport=httpx.MockTransport(
                lambda _: httpx.Response(
                    200,
                    json={
                        "models": [
                            {
                                "name": "local:8b",
                                "digest": "abc",
                                "details": {"context_length": 8192},
                            }
                        ]
                    },
                )
            ),
        )
        try:
            with pytest.raises(ValueError, match="declared capacity"):
                await model.identity()
        finally:
            await model.close()

    asyncio.run(check())
