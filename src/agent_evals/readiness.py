"""A small real-model probe before spending hours on a full matrix."""

import json
from collections import Counter

from agent_evals.scoring import valid_output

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
    """Individual diagnostics; matrix gating uses assess_reports, not these notes."""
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


def runtime_key(report):
    """Planning is the experiment variable; all runtime settings must agree."""
    config = {
        k: v
        for k, v in report["config"].items()
        if k not in {"name", "planning", "accuracy_threshold"}
    }
    digest = report["model_identity"].get("digest")
    if not digest:
        raise ValueError("Missing model digest")
    return json.dumps(
        {
            "config": config,
            "digest": digest,
            "code": report.get("code", {}),
            "source": report["dataset_commit"],
            "data": report["dataset_sha256"],
            "golden": report["golden_sha256"],
        },
        sort_keys=True,
    )


def has_anchor_proof(report):
    return any(
        r["id"] == "lookup-001"
        and r["score"]["accuracy"]
        and r["output"]["status"] == "answered"
        and any(
            t["node"] == "tool"
            and t.get("tool") == "query_stats"
            and t.get("result", {}).get("ok")
            for t in r["trace"]
        )
        for r in report["records"]
    )


def transport_failure(record):
    explained_model_error = False
    for event in record["trace"]:
        response = event.get("model_response", {})
        if response.get("http_status", 0) >= 400 and "error parsing tool call" not in (
            response.get("server_error", "").lower()
        ):
            return True
        if event["node"] == "error":
            model_output_error = event.get("type") == "JSONDecodeError" or any(
                text in event.get("error", "")
                for text in (
                    "Invalid planning response",
                    "Non-finite JSON number",
                    "Native tool call outside action phase",
                    "Text tool call outside action phase",
                )
            )
            if not model_output_error:
                return True
            explained_model_error = True
    reason = record["output"]["answer"]
    return record["output"]["status"] == "incomplete" and (
        reason.startswith("Session failed:")
        or (reason.startswith("Agent error:") and not explained_model_error)
    )


def assess_reports(reports, case_ids, evidence_reports=()):
    """Require capability per runtime, never preselect every config for accuracy.

    Wrong answers, abstentions and malformed model outputs remain quality results.
    Missing reports, transport failures or no successful runtime proof block work.
    """
    if not reports:
        return {
            "ready": False,
            "issues": {"matrix": ["no probe reports"]},
            "quality_failures": {},
            "supporting_configurations": {},
        }
    issues, quality, keys, proofs = {}, {}, {}, {}
    for report in evidence_reports:
        if (
            report.get("mode") == "model"
            and has_anchor_proof(report)
            and not any(transport_failure(r) for r in report["records"])
        ):
            proofs.setdefault(runtime_key(report), set()).add(report["config"]["name"])
    for report in reports:
        name = report["config"]["name"]
        issues[name] = []
        quality[name] = [
            r["id"] for r in report["records"] if not r["score"]["accuracy"]
        ]
        try:
            keys[name] = runtime_key(report)
        except (KeyError, ValueError):
            issues[name].append("missing runtime provenance")
        if report.get("mode") != "model" or Counter(
            r["id"] for r in report["records"]
        ) != Counter({i: 1 for i in case_ids}):
            issues[name].append("probe coverage or mode is invalid")
        if not all(valid_output(r["output"]) for r in report["records"]):
            issues[name].append("saved output contract is invalid")
        if any(transport_failure(r) for r in report["records"]):
            issues[name].append("transport/session failure")
        if not issues[name] and has_anchor_proof(report):
            proofs.setdefault(keys[name], set()).add(name)
    support = {}
    for name in issues:
        support[name] = sorted(proofs.get(keys.get(name), ()))
        if not support[name]:
            issues[name].append("no successful known-answer SQL proof for this runtime")
    return {
        "ready": not any(issues.values()),
        "issues": issues,
        "quality_failures": quality,
        "supporting_configurations": support,
    }
