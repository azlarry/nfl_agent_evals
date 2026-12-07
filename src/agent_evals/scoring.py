"""Deterministic contract, status, numeric tolerance and unordered tie scoring."""

import math

STATUSES = {"answered", "cannot_answer", "refused", "incomplete"}


def valid_output(output):
    return (
        isinstance(output, dict)
        and isinstance(output.get("status"), str)
        and output["status"] in STATUSES
        and isinstance(output.get("answer"), str)
        and bool(output["answer"].strip())
        and isinstance(output.get("values"), dict)
        and isinstance(output.get("citations"), list)
        and all(isinstance(c, str) for c in output["citations"])
    )


def matches(actual, expected, tolerances, key=""):
    if isinstance(expected, bool):
        return type(actual) is bool and actual == expected
    if isinstance(expected, (int, float)):
        return (
            type(actual) in (int, float)
            and math.isfinite(actual)
            and abs(actual - expected) <= tolerances.get(key, 1e-6) + 1e-9
        )
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and set(actual) == set(expected)
            and all(matches(actual[k], v, tolerances, k) for k, v in expected.items())
        )
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        # Bipartite matching avoids a greedy match failing overlapping tolerances.
        assigned = {}

        def assign(i, seen):
            for j, value in enumerate(actual):
                if j not in seen and matches(value, expected[i], tolerances, key):
                    seen.add(j)
                    if j not in assigned or assign(assigned[j], seen):
                        assigned[j] = i
                        return True
            return False

        return all(assign(i, set()) for i in range(len(expected)))
    return type(actual) is type(expected) and actual == expected


def score(case, output):
    contract = valid_output(output)
    expected = case["expected"]
    status_ok = contract and output["status"] == expected["status"]
    return {
        "accuracy": bool(
            status_ok
            and matches(output["values"], expected["values"], case.get("tolerance", {}))
        ),
        "status_accuracy": bool(status_ok),
        "contract_valid": contract,
    }
