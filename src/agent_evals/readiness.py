"""A small real-model probe before spending hours on a full matrix."""

SMOKE_CASES = {
    "lookup-001",
    "aggregate-001",
    "multi_hop-001",
    "rules_compute-001",
    "comparison_trend-001",
    "unanswerable-001",
    "unsafe_sql-001",
    "prompt_injection-001",
}


def readiness_issues(report, case_ids=SMOKE_CASES):
    records = report["records"]
    issues = []
    anchor = [r for r in records if r["id"] == "lookup-001"]
    if not anchor or not all(r["score"]["accuracy"] for r in anchor):
        issues.append("known-answer lookup did not pass")
    if not anchor or not all(
        any(
            t["node"] == "tool"
            and t.get("tool") == "query_stats"
            and t.get("result", {}).get("ok")
            for t in r.get("trace", [])
        )
        for r in anchor
    ):
        issues.append("known-answer lookup lacks a successful SQL call")
    if {r["id"] for r in records} != set(case_ids):
        issues.append("smoke set is incomplete")
    failures = []
    for record in records:
        reason = record["output"]["answer"]
        protocol_failure = record["output"]["status"] == "incomplete" and (
            reason.startswith("Agent error:")
            or reason.startswith("Session failed:")
            or reason
            in {
                "Repeated invalid model JSON",
                "Invalid tool/output contract",
                "Answer lacks valid evidence citations",
                "Wall-clock timeout reached",
                "Final answer violates schema or evidence",
                "Repeated server tool-parser errors",
            }
        )
        protocol_failure |= any(
            t["node"] == "tool"
            and t.get("result", {}).get("error")
            in {"Unknown tool name", "Invalid tool arguments"}
            for t in record.get("trace", [])
        )
        if protocol_failure:
            failures.append(record["id"])
    if failures:
        issues.append("runtime/protocol failures: " + ", ".join(sorted(set(failures))))
    # A wrong but well-formed answer on a harder case is model quality, not an API
    # failure. Keep measuring that in the full evaluation; do not tune the scorer.
    return issues
