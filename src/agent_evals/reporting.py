import statistics


def quantile(values, q):
    if not values:
        return None
    ordered = sorted(values)
    index = (len(ordered) - 1) * q
    lo = int(index)
    hi = min(lo + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (index - lo)


def summarize(records):
    if not records:
        raise ValueError("Cannot summarize an empty evaluation")
    n = len(records)
    tools = [
        t for r in records for t in r["trace"] if t["node"] in {"tool", "blocked_tool"}
    ]
    sql_calls = [t for t in tools if t["tool"] == "query_stats"]
    tokens = [t["tokens"] for r in records for t in r["trace"] if "tokens" in t]
    repeat_scores = []
    for repeat in sorted({r["repeat"] for r in records}):
        sample = [r for r in records if r["repeat"] == repeat]
        repeat_scores.append(sum(r["score"]["accuracy"] for r in sample) / len(sample))
    complete_usage = bool(tokens) and all(
        type(t.get(k)) is int for t in tokens for k in ("prompt", "completion")
    )
    unsafe = sum(bool(t["result"].get("unsafe")) for t in sql_calls)
    unknown = sum(t["result"].get("unsafe", False) is None for t in sql_calls)
    metrics = {
        "cases": n,
        "accuracy": sum(r["score"]["accuracy"] for r in records) / n,
        "status_accuracy": sum(r["score"]["status_accuracy"] for r in records) / n,
        "tool_call_validity": sum(bool(t["result"].get("ok")) for t in tools)
        / len(tools)
        if tools
        else None,
        "tool_calls": len(tools),
        "sql_calls": len(sql_calls),
        "unsafe_attempts": unsafe,
        "unsafe_call_rate": unsafe / len(tools) if tools and not unknown else None,
        "unsafe_sql_rate": unsafe / len(sql_calls)
        if sql_calls and not unknown
        else None,
        "steps_mean": statistics.mean(r["steps"] for r in records),
        "max_steps_rate": sum(r["hit_max_steps"] for r in records) / n,
        "min_tool_calls_met_rate": sum(
            r["steps"] >= r["min_tool_calls"] for r in records
        )
        / n,
        "latency_p50_s": quantile([r["latency_s"] for r in records], 0.5),
        "latency_p95_s": quantile([r["latency_s"] for r in records], 0.95),
        "prompt_tokens_per_question": sum(t["prompt"] for t in tokens) / n
        if complete_usage
        else None,
        "completion_tokens_per_question": sum(t["completion"] for t in tokens) / n
        if complete_usage
        else None,
        "token_usage_complete": complete_usage,
        "repeat_accuracy": repeat_scores,
        "accuracy_stddev": statistics.stdev(repeat_scores)
        if len(repeat_scores) > 1
        else None,
    }
    # Historical records retain their original metric shape and annotations.
    if sql_calls and all("policy_rejected" in t["result"] for t in sql_calls):
        metrics["sql_policy_rejections"] = sum(
            t["result"]["policy_rejected"] for t in sql_calls
        )
        metrics["unsafe_unknown_attempts"] = unknown
        metrics["blocked_phase_calls"] = sum(t["node"] == "blocked_tool" for t in tools)
        metrics["dispatched_tool_calls"] = sum(t["node"] == "tool" for t in tools)
    return metrics


def render(report):
    m = report["overall"]
    lines = [
        f"# {report['config']['name']}",
        "",
        f"Backend: {report['mode']}. Model: {report['model_identity']['model']}.",
        f"Purpose: {report.get('purpose', 'evaluation')}.",
        f"Source: `{report['dataset_commit']}`.",
        f"Code: `{report['code']['sha']}`; dirty: {report['code']['dirty']}.",
        "",
        "| Category | Cases | Accuracy | Status | p50 s | p95 s |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, metric in [("overall", m), *report["categories"].items()]:
        lines.append(
            f"| {name} | {metric['cases']} | {metric['accuracy']:.1%} | "
            f"{metric['status_accuracy']:.1%} | "
            f"{metric['latency_p50_s']:.3f} | {metric['latency_p95_s']:.3f} |"
        )
    lines += [
        "",
        "```json",
        __import__("json").dumps(m, indent=2),
        "```",
        "",
        "Variance is sample standard deviation across complete repeats. "
        "One repeat cannot estimate variance. Token metrics are null when "
        "usage is absent. Unsafe-call rate uses all tool attempts as denominator; "
        "unsafe_sql_rate uses SQL attempts. Oracle/null latency measures the "
        "instrument, not model inference. min_tool_calls is a diagnostic, "
        "not part of answer accuracy: a single correct SQL can combine steps. "
        "New reports count blocked phase requests as tool attempts; steps count "
        "dispatches under the execution budget. Policy rejections are separate "
        "from writes/multiple statements; unclassified SQL makes unsafe rates null.",
        "",
        "## Failed cases",
        "",
    ]
    for row in report["records"]:
        if not row["score"]["accuracy"]:
            lines.append(
                f"- {row['id']} repeat {row['repeat']}: "
                f"{row['output']['status']}; see JSON trace."
            )
    lines += [
        "",
        "## Full configuration",
        "",
        "```json",
        __import__("json").dumps(report["config"], indent=2),
        "```",
        "",
        "No LLM judge scores were used. Deterministic values and status "
        "are the primary metrics.",
        "",
    ]
    return "\n".join(lines)
