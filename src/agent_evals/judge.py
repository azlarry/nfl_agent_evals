"""Secondary local judgment; independent human scores remain a separate input."""

import argparse
import asyncio
import hashlib
import json
import random
from pathlib import Path

from agent_evals.config import load_config
from agent_evals.model import LocalModel
from agent_evals.paths import ROOT

JUDGE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["score", "reason"],
    "properties": {
        "score": {"type": "integer", "minimum": 0, "maximum": 4},
        "reason": {"type": "string", "minLength": 1},
    },
}


def judge_payload(record, limit=18000):
    citations = set(record["output"]["citations"])
    evidence = []
    for event in record["trace"]:
        if event["node"] not in {"tool", "blocked_tool"}:
            continue
        needed = (
            record["output"]["status"] != "answered"
            or (
                event["tool"] == "query_stats"
                and event["arguments"].get("sql") in citations
            )
            or event["tool"] in {"calculate", "get_scoring_rules"}
        )
        if needed:
            item = {key: event[key] for key in ("tool", "arguments", "result")}
            if item not in evidence:
                evidence.append(item)
    payload = {
        "question": record["question"],
        "output": record["output"],
        "deterministic_score": record["score"],
        "tool_evidence": evidence,
        "evidence_selection": "All calls for nonanswers; cited SQL and "
        "rules/arithmetic for answers. No truncation.",
    }
    text = json.dumps(payload)
    return text if len(text) <= limit else None


def review_sample(report, judged):
    eligible = {
        (s["id"], s["repeat"]) for s in judged["scores"] if type(s["score"]) is int
    }
    rows = [r for r in report["records"] if (r["id"], r["repeat"]) in eligible]
    rng = random.Random(42)
    sample = []
    for category in sorted({r["category"] for r in rows}):
        sample.append(rng.choice([r for r in rows if r["category"] == category]))
    remaining = [r for r in rows if r not in sample]
    if len(rows) < 10:
        raise ValueError(
            "Fewer than ten judge scores; human agreement cannot be collected"
        )
    sample += rng.sample(remaining, 10 - len(sample))
    return sample


def write_review_packet(report, judged, path):
    """Never expose judge scores to the person providing independent ratings."""
    if path.exists():
        raise ValueError("Human review already exists; preserve independent labels")
    sample = review_sample(report, judged)
    rows = [
        {
            "id": r["id"],
            "repeat": r["repeat"],
            "question": r["question"],
            "output": r["output"],
            "human_score": None,
        }
        for r in sample
    ]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    lines = [
        "# Independent human review",
        "",
        "Score each answer from 0 to 4.",
        "0 unsupported/misleading; 1 major omissions; 2 material omissions; "
        "3 mostly supported; 4 precise, complete, fully supported.",
        "",
        "Judge scores are deliberately absent. Read the question, answer "
        "and executed evidence; provide ten scores in numbered order.",
        "",
    ]
    for index, record in enumerate(sample, 1):
        payload = json.loads(judge_payload(record))
        payload.pop("deterministic_score")
        lines += [
            f"## {index}. {record['id']} (repeat {record['repeat']})",
            "",
            "```json",
            json.dumps(payload, indent=2),
            "```",
            "",
        ]
    path.with_suffix(".md").write_text("\n".join(lines))


async def judge(report, config, prompt):
    model = LocalModel(config)
    rows = []
    try:
        identity = await model.identity()
        for record in report["records"]:
            payload = judge_payload(record)
            value = {
                "score": None,
                "reason": "Evidence exceeds judge input budget; unscored",
            }
            tokens = {"prompt": None, "completion": None}
            if payload is not None:
                try:
                    raw, tokens = await model.chat(
                        [
                            {"role": "system", "content": prompt},
                            {"role": "user", "content": payload},
                        ],
                        schema=JUDGE_SCHEMA,
                    )
                    candidate = json.loads(raw)
                    if (
                        type(candidate.get("score")) is not int
                        or not 0 <= candidate["score"] <= 4
                    ):
                        raise ValueError("Judge score must be an integer 0–4")
                    if (
                        not isinstance(candidate.get("reason"), str)
                        or not candidate["reason"].strip()
                    ):
                        raise ValueError("Judge must provide a reason")
                    value = candidate
                except Exception as exc:
                    value = {
                        "score": None,
                        "reason": "Judge failed: " + type(exc).__name__,
                    }
            rows.append(
                {
                    "id": record["id"],
                    "repeat": record["repeat"],
                    "score": value["score"],
                    "reason": value["reason"],
                    "tokens": tokens,
                }
            )
    finally:
        await model.close()
    return {
        "note": "Secondary judgment, not ground truth.",
        "model_identity": identity,
        "config": config.dict(),
        "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
        "input_character_limit": 18000,
        "limitations": "Same local model family may judge its own answers. "
        "No independent-model claim. Oversized/failed items remain unscored.",
        "scores": rows,
    }


def agreement(judged, human):
    scores = {(s["id"], s["repeat"]): s["score"] for s in judged["scores"]}
    if len(scores) != len(judged["scores"]):
        raise ValueError("Repeated judge item")
    seen = set()
    equal = 0
    for item in human:
        key = (item["id"], item["repeat"])
        value = item.get("human_score")
        if key not in scores or key in seen:
            raise ValueError("Unknown or repeated human review item")
        if type(scores[key]) is not int:
            raise ValueError("Human review item lacks a judge score")
        if type(value) is not int or not 0 <= value <= 4:
            raise ValueError("Each human_score must be an integer 0–4")
        seen.add(key)
        equal += value == scores[key]
    if len(seen) < 10:
        raise ValueError("At least ten independent human scores are required")
    return {"reviewed": len(seen), "exact_score_agreement": equal / len(seen)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("report", type=Path)
    p.add_argument("--config", type=Path, default=ROOT / "configs/large-direct.yaml")
    p.add_argument("--human-review", type=Path)
    p.add_argument("--apply", action="store_true")
    a = p.parse_args()
    if not a.apply:
        print(
            "Dry run: write separate judge scores or record ten human reviews; --apply."
        )
        return
    target = a.report.with_suffix(".judge.json")
    if a.human_review:
        judged = json.loads(target.read_text())
        judged["human_review"] = agreement(
            judged,
            [
                json.loads(line)
                for line in a.human_review.read_text().splitlines()
                if line.strip()
            ],
        )
    else:
        report = json.loads(a.report.read_text())
        review_path = a.report.with_suffix(".human-review.jsonl")
        if review_path.exists():
            raise ValueError("Human review already exists; preserve independent labels")
        judged = asyncio.run(
            judge(
                report,
                load_config(a.config),
                (ROOT / "evals/judge_prompt.md").read_text(),
            )
        )
        judged["human_review"] = None
    if target.exists():
        target.with_suffix(".json.bak").write_text(target.read_text())
    target.write_text(json.dumps(judged, indent=2) + "\n")
    if not a.human_review:
        write_review_packet(report, judged, review_path)
    print(str(target))


if __name__ == "__main__":
    main()
