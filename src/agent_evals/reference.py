"""Reference computations, isolated from the model's context and tools."""

import sqlite3

# This formula is reviewed against data/scoring_rules.md and independently tested.
WEIGHTS = {
    "passing_yards": 0.04,
    "passing_td": 4,
    "passing_int": -2,
    "rushing_yards": 0.1,
    "receiving_yards": 0.1,
    "receptions": 1,
    "rushing_td": 6,
    "receiving_td": 6,
    "return_td": 6,
    "fumble_td": 6,
    "two_point": 2,
    "fumbles": -2,
    "pat_made": 1,
    "pat_missed": -1,
    "fg_made_0_19": 3,
    "fg_made_20_29": 3,
    "fg_made_30_39": 3,
    "fg_made_40_49": 4,
    "fg_made_50": 5,
    "fg_missed_0_19": -1,
    "fg_missed_20_29": -1,
    "fg_missed_30_39": -1,
    "tackles_solo": 1,
    "tackles_assist": 0.5,
    "sacks": 3,
    "tackles_loss": 1,
    "defensive_int": 3,
    "forced_fumbles": 2,
    "fumble_recoveries": 2,
    "interception_td": 6,
    "defensive_fumble_td": 6,
    "blocked_td": 6,
    "safeties": 2,
    "defensive_two_point": 2,
    "blocked_kicks": 2,
    "passes_defended": 1,
}


def points(alias=""):
    prefix = alias + "." if alias else ""
    return (
        "("
        + "+".join(
            f"COALESCE({prefix}{col},0)*({weight})" for col, weight in WEIGHTS.items()
        )
        + ")"
    )


def reference_answer(case, db):
    status = case.get("reference_status", "answered")
    values = {}
    if status == "answered":
        with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as conn:
            conn.row_factory = sqlite3.Row
            values[case["result_key"]] = [dict(r) for r in conn.execute(case["sql"])]
    return {
        "answer": "Computed by the reference implementation.",
        "status": status,
        "values": values,
        "citations": [case["sql"]] if "sql" in case else [],
    }
