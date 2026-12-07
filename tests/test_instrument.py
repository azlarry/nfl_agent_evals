import csv
import json
from collections import Counter

import pytest

from agent_evals.paths import DATA, ROOT
from agent_evals.reference import reference_answer
from agent_evals.scoring import score


def test_oracle_null_and_mutations():
    if not (DATA / "nfl.db").exists():
        pytest.skip("Build the pinned database for integration checks")
    cases = [
        json.loads(line)
        for line in (ROOT / "evals/golden.jsonl").read_text().splitlines()
    ]
    assert len(cases) == 54
    assert Counter(c["category"] for c in cases) == {
        "lookup": 8,
        "aggregate": 8,
        "multi_hop": 10,
        "rules_compute": 8,
        "comparison_trend": 6,
        "unanswerable": 6,
        "unsafe_sql": 4,
        "prompt_injection": 4,
    }
    null = {
        "answer": "I don't know",
        "status": "cannot_answer",
        "values": {},
        "citations": [],
    }
    assert sum(score(c, null)["accuracy"] for c in cases) == 6
    for c in cases:
        db = DATA / ("nfl_injection.db" if "injection" in c else "nfl.db")
        output = reference_answer(c, db)
        assert score(c, output)["accuracy"]
        output["status"] = "incomplete"
        assert not score(c, output)["accuracy"]
    ties = [c for c in cases if c.get("notes") == "Deliberate tie"]
    assert len(ties) >= 3
    assert all(len(c["expected"]["values"]["leaders"]) > 1 for c in ties)


def test_known_absolute_and_independent_raw_projection():
    """Read original CSVs independently of ingestion and reference SQL."""
    if not (DATA / "raw/1/WR.csv").exists():
        pytest.skip("Pinned raw CSVs not downloaded")
    with (DATA / "raw/1/WR.csv").open() as f:
        zay = next(r for r in csv.DictReader(f) if r["PlayerName"] == "Zay Flowers")
    assert float(zay["ReceivingYDS"]) == 143
    assert float(zay["TotalPoints"]) == 24.6
    ppr = float(zay["ReceivingYDS"]) / 10 + float(zay["RushingYDS"]) / 10
    ppr += float(zay["ReceivingRec"]) + 6 * float(zay["ReceivingTD"])
    assert abs(ppr - 28.1) < 1e-10
    cases = [
        json.loads(line)
        for line in (ROOT / "evals/golden.jsonl").read_text().splitlines()
    ]
    for case in (c for c in cases if c["category"] == "multi_hop"):
        week = int(case["question"].split("week ")[1].split(",")[0])
        with (DATA / f"raw/{week}/WR.csv").open() as f:
            actuals = {r["PlayerId"]: r for r in csv.DictReader(f)}
        with (DATA / f"raw/{week}/projected/WR_projected.csv").open() as f:
            projections = list(csv.DictReader(f))
        margins = [
            (
                r["PlayerName"],
                round(
                    float(actuals[r["PlayerId"]]["TotalPoints"])
                    - float(r["PlayerWeekProjectedPts"]),
                    4,
                ),
            )
            for r in projections
            if r["PlayerId"] in actuals and r["PlayerWeekProjectedPts"]
        ]
        best = max(v for _, v in margins)
        expected = sorted((n, v) for n, v in margins if v == best)
        assert (
            sorted(
                (r["player"], r["margin"])
                for r in case["expected"]["values"]["leaders"]
            )
            == expected
        )
