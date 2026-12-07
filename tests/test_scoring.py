from agent_evals.scoring import matches, score


def output(values=None, status="answered"):
    return {
        "answer": "Result",
        "values": values or {},
        "status": status,
        "citations": ["SELECT 1"],
    }


def test_tolerance_ties_and_missing():
    case = {
        "expected": {
            "status": "answered",
            "values": {
                "leaders": [
                    {"player": "A", "margin": 1.2},
                    {"player": "B", "margin": 1.2},
                ]
            },
        },
        "tolerance": {"margin": 0.1},
    }
    assert score(
        case,
        output(
            {
                "leaders": [
                    {"player": "B", "margin": 1.25},
                    {"player": "A", "margin": 1.1},
                ]
            }
        ),
    )["accuracy"]
    assert not score(case, output({"leaders": [{"player": "A", "margin": 1.2}]}))[
        "accuracy"
    ]
    assert not score(case, output(status="cannot_answer"))["accuracy"]
    assert not score(case, {"status": "answered"})["accuracy"]
    assert not score(case, output({"leaders": [{"player": "A", "margin": 2}]}))[
        "accuracy"
    ]


def test_no_numeric_coercion():
    assert not score(
        {"expected": {"status": "answered", "values": {}}}, {"status": []}
    )["accuracy"]
    assert not matches(True, 1, {})
    assert not matches("1", 1, {})
    assert not matches(float("nan"), 1, {})
    assert not matches({"x": 1, "extra": 2}, {"x": 1}, {})
    assert matches([0.1, 0], [0, 0.2], {"": 0.11})
