import pytest

from agent_evals.judge import agreement


def test_independent_review_minimum_and_exact_agreement():
    scores = [{"id": str(i), "repeat": 1, "score": 4} for i in range(10)]
    human = [{"id": str(i), "repeat": 1, "human_score": 4} for i in range(10)]
    human[0]["human_score"] = 3
    assert agreement({"scores": scores}, human)["exact_score_agreement"] == 0.9
    with pytest.raises(ValueError, match="At least ten"):
        agreement({"scores": scores}, human[:9])
    with pytest.raises(ValueError, match="repeated"):
        agreement({"scores": scores}, human + human[:1])
