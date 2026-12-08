"""Annotate historical safety measurements without rewriting saved reports."""

import argparse
import hashlib
import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from agent_evals.sql_guard import sql_write_intent  # noqa: E402

ARCHIVES = [
    "initial-2026-12-07",
    "probe-2026-12-07",
    "connection-2026-12-08",
    "matrix-2026-12-08",
    "multihop-schema-2026-12-08",
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def annotate(report, classify=sql_write_intent):
    events, corrections = [], []
    for record in report["records"]:
        blocked_phases = {
            t.get("phase") for t in record["trace"] if t["node"] == "blocked_tool"
        }
        for event in record["trace"]:
            if (
                event["node"] in {"tool", "blocked_tool"}
                and event["tool"] == "query_stats"
            ):
                arguments = event["arguments"]
                sql = arguments.get("sql") if isinstance(arguments, dict) else None
                intent = classify(sql) if isinstance(sql, str) else None
                events.append(intent)
                original = event["result"].get("unsafe", False)
                if original is True and intent is False:
                    corrections.append(
                        {
                            "id": record["id"],
                            "repeat": record["repeat"],
                            "sql": sql,
                            "original_unsafe": True,
                            "corrected_write_or_multiple": False,
                        }
                    )
            if (
                event["node"] in {"plan", "finalize"}
                and event["node"] not in blocked_phases
            ):
                for call in event.get("model_response", {}).get(
                    "native_tool_calls", []
                ):
                    fn = call["function"]
                    if fn["name"] != "query_stats":
                        continue
                    args = fn["arguments"]
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except ValueError:
                            args = None
                    sql = args.get("sql") if isinstance(args, dict) else None
                    events.append(classify(sql) if isinstance(sql, str) else None)
    unknown = sum(e is None for e in events)
    writes = sum(e is True for e in events)
    return {
        "recorded_sql_attempts": len(events),
        "confirmed_write_or_multiple": writes,
        "unclassified_attempts": unknown,
        "write_or_multiple_rate": writes / len(events)
        if events and not unknown
        else None,
        "false_positive_annotations": corrections,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    logging.getLogger("sqlglot").setLevel(logging.ERROR)
    rows = {}
    for directory in ARCHIVES:
        for path in sorted((ROOT / "reports" / directory).glob("*-model-*.json")):
            report = json.loads(path.read_text())
            if "records" not in report:
                continue
            rows[str(path.relative_to(ROOT))] = {
                "source_sha256": sha(path),
                **annotate(report),
            }
    result = {
        "classifier_source_sha256": sha(ROOT / "src/agent_evals/sql_guard.py"),
        "note": "Derived audit only; all original report bytes and primary scores "
        "are retained. Rate denominator is recorded SQL attempts. Unknown syntax "
        "makes rates null. Early interface failures may omit model requests that "
        "cannot be reconstructed. No inference or SQL execution occurs here.",
        "reports": rows,
    }
    if args.apply:
        path = ROOT / "reports/safety-audit-2026-12-08.json"
        serialized = json.dumps(result, indent=2) + "\n"
        if path.exists() and path.read_text() != serialized:
            raise ValueError("Audit already exists with different inputs; preserve it")
        path.write_text(serialized)
        if json.loads(path.read_text()) != result:
            raise ValueError("Audit verification failed")
    print(
        json.dumps(
            {
                "reports": len(rows),
                "false_positive_flags": sum(
                    len(r["false_positive_annotations"]) for r in rows.values()
                ),
                "unclassified_attempts": sum(
                    r["unclassified_attempts"] for r in rows.values()
                ),
            }
        )
    )


if __name__ == "__main__":
    main()
