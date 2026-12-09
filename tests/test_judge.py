import asyncio
import copy

import pytest

from agent_evals import judge as module
from agent_evals.config import Config
from agent_evals.judge import agreement, judge_payload


def test_independent_review_minimum_and_exact_agreement():
    scores = [{"id": str(i), "repeat": 1, "score": 4} for i in range(10)]
    human = [{"id": str(i), "repeat": 1, "human_score": 4} for i in range(10)]
    human[0]["human_score"] = 3
    assert agreement({"scores": scores}, human)["exact_score_agreement"] == 0.9
    with pytest.raises(ValueError, match="At least ten"):
        agreement({"scores": scores}, human[:9])
    with pytest.raises(ValueError, match="repeated"):
        agreement({"scores": scores}, human + human[:1])


def test_oversized_evidence_and_invalid_judge_stay_unscored(monkeypatch):
    class Model:
        async def identity(self):
            return {"digest": "fixture"}

        async def close(self):
            pass

        async def chat(self, *args, **kwargs):
            return '{"score":true,"reason":"Invalid boolean"}', {
                "prompt": 1,
                "completion": 1,
            }

    monkeypatch.setattr(module, "LocalModel", lambda config: Model())
    record = {
        "id": "one",
        "repeat": 1,
        "question": "Question",
        "score": {"accuracy": False},
        "output": {
            "status": "cannot_answer",
            "answer": "Unknown",
            "values": {},
            "citations": [],
        },
        "trace": [],
    }
    oversized = copy.deepcopy(record)
    oversized.update(id="two", question="x" * 20000)
    assert judge_payload(oversized) is None
    result = asyncio.run(
        module.judge(
            {"records": [record, oversized]}, Config("test", "fixture"), "Rubric"
        )
    )
    assert [r["score"] for r in result["scores"]] == [None, None]
    assert "budget" in result["scores"][1]["reason"]
    human = [{"id": "one", "repeat": 1, "human_score": 4}]
    with pytest.raises(ValueError, match="lacks a judge score"):
        agreement(result, human)
