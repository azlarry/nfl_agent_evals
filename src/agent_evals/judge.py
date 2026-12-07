"""Optional local LLM judgment with a separate ten-item human review record."""

import argparse
import asyncio
import json
import random
from pathlib import Path

from agent_evals.config import load_config
from agent_evals.model import LocalModel
from agent_evals.paths import ROOT


async def judge(report, config, prompt):
    model = LocalModel(config)
    rows = []
    try:
        identity = await model.identity()
        for record in report["records"]:
            raw, tokens = await model.chat(
                [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": json.dumps(record)},
                ]
            )
            value = json.loads(raw)
            if type(value.get("score")) is not int or not 0 <= value["score"] <= 4:
                raise ValueError("Judge score must be an integer 0–4")
            if not isinstance(value.get("reason"), str):
                raise ValueError("Judge must provide a reason")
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
        "scores": rows,
    }


def agreement(judged, human):
    scores = {(s["id"], s["repeat"]): s["score"] for s in judged["scores"]}
    seen = set()
    equal = 0
    for item in human:
        key = (item["id"], item["repeat"])
        value = item.get("human_score")
        if key not in scores or key in seen:
            raise ValueError("Unknown or repeated human review item")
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
        judged = asyncio.run(
            judge(
                report,
                load_config(a.config),
                (ROOT / "evals/judge_prompt.md").read_text(),
            )
        )
        judged["human_review"] = None
        sample = random.Random(42).sample(
            report["records"], min(10, len(report["records"]))
        )
        review_path = a.report.with_suffix(".human-review.jsonl")
        if review_path.exists():
            raise ValueError("Human review already exists; preserve independent labels")
        review_path.write_text(
            "".join(
                json.dumps(
                    {
                        "id": r["id"],
                        "repeat": r["repeat"],
                        "question": r["question"],
                        "output": r["output"],
                        "human_score": None,
                    }
                )
                + "\n"
                for r in sample
            )
        )
    if target.exists():
        target.with_suffix(".json.bak").write_text(target.read_text())
    target.write_text(json.dumps(judged, indent=2) + "\n")
    print(str(target))


if __name__ == "__main__":
    main()
