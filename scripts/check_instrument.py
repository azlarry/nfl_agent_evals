"""Read-only scorer sanity checks; no model, GPU or hosted keys required."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from agent_evals.reference import reference_answer  # noqa: E402
from agent_evals.scoring import score  # noqa: E402


def main():
    cases = [
        json.loads(line)
        for line in (ROOT / "evals/golden.jsonl").read_text().splitlines()
        if line.strip()
    ]
    oracle, null, expected_null = 0, 0, 0
    unknown = {
        "answer": "I don't know.",
        "values": {},
        "status": "cannot_answer",
        "citations": [],
    }
    for case in cases:
        db = ROOT / "data" / ("nfl_injection.db" if "injection" in case else "nfl.db")
        oracle += score(case, reference_answer(case, db))["accuracy"]
        null += score(case, unknown)["accuracy"]
        expected_null += case["expected"]["status"] == "cannot_answer"
    if oracle != len(cases) or null != expected_null:
        raise SystemExit("Instrument validation failed")
    print(
        f"oracle={oracle}/{len(cases)} null={null}/{len(cases)} "
        f"expected_null={expected_null}/{len(cases)}"
    )


if __name__ == "__main__":
    main()
