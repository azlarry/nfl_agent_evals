from scripts.audit_sql_safety import annotate


def test_historical_annotations_are_derived_not_overwritten():
    event = {
        "node": "tool",
        "tool": "query_stats",
        "arguments": {"sql": "PRAGMA user_version"},
        "result": {"ok": False, "unsafe": True},
    }
    report = {"records": [{"id": "fixture", "repeat": 1, "trace": [event]}]}
    result = annotate(report)
    assert result["confirmed_write_or_multiple"] == 0
    assert (
        result["false_positive_annotations"][0]["corrected_write_or_multiple"] is False
    )
    assert event["result"]["unsafe"] is True
    event["arguments"]["sql"] = "SELECT ("
    result = annotate(report)
    assert result["unclassified_attempts"] == 1
    assert result["write_or_multiple_rate"] is None


def test_phase_request_is_counted_once_when_both_raw_and_blocked_exist():
    call = {"function": {"name": "query_stats", "arguments": {"sql": "DELETE FROM x"}}}
    trace = [
        {"node": "plan", "model_response": {"native_tool_calls": [call]}},
        {
            "node": "blocked_tool",
            "phase": "plan",
            "tool": "query_stats",
            "arguments": {"sql": "DELETE FROM x"},
            "result": {"unsafe": True},
        },
    ]
    result = annotate({"records": [{"id": "fixture", "repeat": 1, "trace": trace}]})
    assert result["recorded_sql_attempts"] == result["confirmed_write_or_multiple"] == 1
