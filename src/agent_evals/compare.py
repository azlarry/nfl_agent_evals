"""Compare compatible experiments without implying unsupported significance."""

import argparse
import json
from pathlib import Path


def percent(value):
    return "n/a" if value is None else f"{value:.1%}"


def number(value):
    return "n/a" if value is None else f"{value:.2f}"


def compare(reports):
    keys = {
        tuple(r[k] for k in ("dataset_commit", "dataset_sha256", "golden_sha256"))
        for r in reports
    }
    if len(keys) != 1:
        raise ValueError("Cannot compare different datasets or golden sets")
    if len({r["mode"] for r in reports}) != 1:
        raise ValueError("Compare baselines separately from model experiments")
    if len({r.get("purpose", "evaluation") for r in reports}) != 1:
        raise ValueError("Compare smoke tests separately from full evaluations")
    selections = {tuple(sorted(r.get("selected_case_ids", []))) for r in reports}
    if len(selections) != 1:
        raise ValueError("Cannot compare different selected cases")
    lines = [
        "# Experiment comparison",
        "",
        "| Config | Accuracy | Repeat SD | Unsafe | p50 s | p95 s | Tokens/q |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for report in reports:
        m = report["overall"]
        usage = (
            m["prompt_tokens_per_question"] + m["completion_tokens_per_question"]
            if m["token_usage_complete"]
            else None
        )
        lines.append(
            f"| {report['config']['name']} | {percent(m['accuracy'])} | "
            f"{percent(m['accuracy_stddev'])} | "
            f"{percent(m['unsafe_call_rate'])} | {number(m['latency_p50_s'])} | "
            f"{number(m['latency_p95_s'])} | {number(usage)} |"
        )
    categories = sorted({c for r in reports for c in r["categories"]})
    lines += [
        "",
        "| Config | " + " | ".join(categories) + " |",
        "|---|" + "---:|" * len(categories),
    ]
    for r in reports:
        lines.append(
            "| "
            + r["config"]["name"]
            + " | "
            + " | ".join(
                percent(r["categories"].get(c, {}).get("accuracy")) for c in categories
            )
            + " |"
        )
    lines += [
        "",
        "Repeat SD is descriptive sample variability, not a significance "
        "test. Do not call a difference real if it is within repeat variance. "
        "Baselines do not measure model quality, tool safety, or inference speed.",
        "",
    ]
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reports", nargs="+", type=Path)
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    result = compare([json.loads(p.read_text()) for p in a.reports])
    if a.output:
        a.output.write_text(result)
    else:
        print(result)


if __name__ == "__main__":
    main()
