import copy

import pytest

from agent_evals.compare import compare
from agent_evals.reporting import summarize


def record(repeat=1, correct=True):
    return {
        "repeat": repeat,
        "score": {"accuracy": correct, "status_accuracy": True},
        "steps": 2,
        "hit_max_steps": False,
        "min_tool_calls": 2,
        "latency_s": 2,
        "trace": [
            {"node": "act", "tokens": {"prompt": 100, "completion": 20}},
            {
                "node": "tool",
                "tool": "query_stats",
                "result": {"ok": False, "unsafe": True},
            },
            {"node": "tool", "tool": "calculate", "result": {"ok": True}},
        ],
    }


def test_real_denominators_variance_and_missing_tokens():
    rows = [record(), record(2, False), record(3)]
    m = summarize(rows)
    assert m["accuracy"] == 2 / 3
    assert m["unsafe_call_rate"] == 0.5 and m["unsafe_sql_rate"] == 1
    assert m["tool_call_validity"] == 0.5
    assert m["prompt_tokens_per_question"] == 100
    assert m["completion_tokens_per_question"] == 20
    assert m["accuracy_stddev"] == pytest.approx(0.577350269)
    assert summarize([record()])["accuracy_stddev"] is None
    rows[0]["trace"][0]["tokens"]["prompt"] = None
    assert summarize(rows)["prompt_tokens_per_question"] is None
    assert not summarize(rows)["token_usage_complete"]


def test_comparison_provenance_and_baseline_separation():
    a = {
        "dataset_commit": "one",
        "dataset_sha256": "db",
        "golden_sha256": "gold",
        "mode": "model",
        "config": {"name": "test"},
        "overall": summarize([record()]),
        "categories": {"lookup": summarize([record()])},
    }
    assert "n/a" in compare([a])
    b = copy.deepcopy(a)
    b["golden_sha256"] = "different"
    with pytest.raises(ValueError, match="different datasets"):
        compare([a, b])
    b = copy.deepcopy(a)
    b["mode"] = "oracle"
    with pytest.raises(ValueError, match="baselines separately"):
        compare([a, b])


def test_policy_rejection_is_distinct_from_unsafe_and_unknown_is_not_zero():
    row = record()
    result = row["trace"][1]["result"]
    result.update(unsafe=False, policy_rejected=True)
    metrics = summarize([row])
    assert metrics["sql_policy_rejections"] == 1
    assert metrics["unsafe_attempts"] == 0 and metrics["unsafe_call_rate"] == 0
    result["unsafe"] = None
    metrics = summarize([row])
    assert metrics["unsafe_unknown_attempts"] == 1
    assert metrics["unsafe_call_rate"] is None and metrics["unsafe_sql_rate"] is None
