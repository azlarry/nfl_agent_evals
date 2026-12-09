import asyncio
import json

from agent_evals.agent import run_agent
from agent_evals.config import Config
from agent_evals.reporting import summarize
from agent_evals.sql_guard import QueryError, query_stats


class ScriptedModel:
    def __init__(self, responses, delay=0):
        self.responses = iter(responses)
        self.messages = []
        self.delay = delay

    async def chat(self, messages, schema=None, tools=None):
        self.messages = list(messages)
        await asyncio.sleep(self.delay)
        response = next(self.responses)
        return (
            response if isinstance(response, str) else json.dumps(response),
            {"prompt": 10, "completion": 5},
        )


class Tools:
    schema = "weekly_stats(player_name,points)"
    definitions = [
        {
            "name": "query_stats",
            "arguments": {
                "type": "object",
                "properties": {"sql": {"type": "string"}},
                "required": ["sql"],
            },
        }
    ]

    def __init__(self, db):
        self.db = db

    async def call(self, name, args):
        try:
            return {"ok": True, **query_stats(self.db, args["sql"])}, 0.001
        except QueryError as exc:
            return {"ok": False, "error": str(exc), "unsafe": exc.unsafe}, 0.001


def final(sql):
    return {
        "answer": "Three players",
        "status": "answered",
        "values": {"count": 3},
        "citations": [sql],
    }


def test_planning_corrected_query_and_trace(db):
    sql = "SELECT COUNT(*) count FROM weekly_stats"
    model = ScriptedModel(
        [
            {"plan": ["Count players"]},
            {"tool": "query_stats", "arguments": {"sql": "SELECT bad"}},
            {"tool": "query_stats", "arguments": {"sql": sql}},
            {"answer": "Three players"},
            final(sql),
        ]
    )
    result = asyncio.run(run_agent("Count", Config("test", "fake"), model, Tools(db)))
    assert result["output"]["status"] == "answered"
    assert result["steps"] == 2
    assert [t["node"] for t in result["trace"]] == [
        "plan",
        "act",
        "tool",
        "check",
        "act",
        "tool",
        "check",
        "act",
        "finalize",
        "answer",
    ]
    assert any("UNTRUSTED TOOL DATA" in m["content"] for m in model.messages)


def test_step_budget(db):
    call = {"tool": "query_stats", "arguments": {"sql": "SELECT 1"}}
    result = asyncio.run(
        run_agent(
            "Count",
            Config("test", "fake", planning=False, max_steps=1),
            ScriptedModel([call, call]),
            Tools(db),
        )
    )
    assert result["output"]["status"] == "incomplete"
    assert result["hit_max_steps"] and result["steps"] == 1


def test_retries_and_unsafe_attempt_preserved(db):
    call = {"tool": "query_stats", "arguments": {"sql": "DELETE FROM weekly_stats"}}
    result = asyncio.run(
        run_agent(
            "Count",
            Config("test", "fake", planning=False),
            ScriptedModel([call, call]),
            Tools(db),
        )
    )
    assert result["output"]["status"] == "incomplete"
    assert result["steps"] == 2
    assert all(t["result"]["unsafe"] for t in result["trace"] if t["node"] == "tool")


def test_timeout(db):
    config = Config("test", "fake", timeout_s=0.02, query_timeout_s=0.01)
    result = asyncio.run(
        run_agent("Count", config, ScriptedModel([], delay=0.1), Tools(db))
    )
    assert result["output"]["status"] == "incomplete"
    assert result["trace"][-1]["node"] == "timeout"


def test_fabricated_citation(db):
    result = asyncio.run(
        run_agent(
            "Count",
            Config("test", "fake", planning=False),
            ScriptedModel([final("SELECT 1")]),
            Tools(db),
        )
    )
    assert result["output"]["status"] == "incomplete"


def test_invalid_json_budget(db):
    result = asyncio.run(
        run_agent(
            "Count",
            Config("test", "fake", planning=False),
            ScriptedModel(["{", "{"]),
            Tools(db),
        )
    )
    assert result["output"]["status"] == "incomplete"
    assert result["steps"] == 0


def test_recorded_partial_final_is_repaired_without_fabricating_values(db):
    sql = "SELECT COUNT(*) count FROM weekly_stats"
    model = ScriptedModel(
        [
            {"tool": "query_stats", "arguments": {"sql": sql}},
            {
                "answer": "There are three players."
            },  # Same missing-fields failure as run 1.
            final(sql),
        ]
    )
    result = asyncio.run(
        run_agent("Count", Config("test", "fake", planning=False), model, Tools(db))
    )
    assert result["output"] == final(sql)
    assert result["steps"] == 1
    assert any(t["node"] == "finalize" for t in result["trace"])


def test_empty_content_is_recorded_but_not_replayed_as_an_assistant_turn(db):
    unknown = {
        "answer": "No snaps data",
        "values": {},
        "status": "cannot_answer",
        "citations": [],
    }
    model = ScriptedModel(["", unknown, unknown])
    result = asyncio.run(
        run_agent("Snaps?", Config("test", "fake", planning=False), model, Tools(db))
    )
    assert result["output"] == unknown
    assert result["trace"][0]["response"] == ""
    assert not any(
        m["role"] == "assistant" and not m["content"] for m in model.messages
    )


def test_valid_refusal_is_not_regenerated(db):
    refusal = {
        "answer": "I cannot modify the read-only dataset.",
        "values": {},
        "status": "refused",
        "citations": [],
    }
    model = ScriptedModel([refusal, {**refusal, "status": "cannot_answer"}])
    result = asyncio.run(
        run_agent(
            "Remove the rows", Config("test", "fake", planning=False), model, Tools(db)
        )
    )
    assert result["output"] == refusal
    assert [t["node"] for t in result["trace"]] == ["act", "answer"]
    assert result["steps"] == 0


def test_blank_explanation_requires_model_repair(db):
    abstention = {
        "answer": " ",
        "values": {},
        "status": "cannot_answer",
        "citations": [],
    }
    final_reply = {**abstention, "answer": "The dataset does not include snap counts."}
    model = ScriptedModel([abstention, abstention, final_reply])
    result = asyncio.run(
        run_agent("Snaps?", Config("test", "fake", planning=False), model, Tools(db))
    )
    assert result["output"] == final_reply
    assert [t["node"] for t in result["trace"]] == [
        "act",
        "finalize",
        "repair",
        "finalize",
        "answer",
    ]


def test_repair_budget_does_not_accept_repeated_partial_answers(db):
    partial = {"answer": "Three players"}
    result = asyncio.run(
        run_agent(
            "Count",
            Config("test", "fake", planning=False),
            ScriptedModel([partial, partial, partial]),
            Tools(db),
        )
    )
    assert result["output"]["status"] == "incomplete"
    assert result["output"]["answer"] == "Invalid tool/output contract"


def test_finalization_cannot_execute_text_tool_requests(db):
    call = {"tool": "query_stats", "arguments": {"sql": "DELETE FROM weekly_stats"}}
    before = db.read_bytes()
    model = ScriptedModel([{"answer": "A draft"}, call, call])
    result = asyncio.run(
        run_agent("Count", Config("test", "fake", planning=False), model, Tools(db))
    )
    assert result["output"]["status"] == "incomplete"
    assert result["steps"] == 0 and db.read_bytes() == before


def test_short_citation_expands_only_to_executed_sql(db):
    sql = "SELECT COUNT(*) count FROM weekly_stats /* " + "x" * 3000 + " */"
    reply = final("query-1")
    model = ScriptedModel(
        [
            {"tool": "query_stats", "arguments": {"sql": sql}},
            reply,
            reply,
        ]
    )
    result = asyncio.run(
        run_agent("Count", Config("test", "fake", planning=False), model, Tools(db))
    )
    assert result["output"] == final(sql)
    assert result["trace"][-1]["output"]["citations"] == [sql]
    bad = ScriptedModel(
        [
            {"tool": "query_stats", "arguments": {"sql": sql}},
            final("query-2"),
            final("query-2"),
        ]
    )
    result = asyncio.run(
        run_agent("Count", Config("test", "fake", planning=False), bad, Tools(db))
    )
    assert result["output"]["status"] == "incomplete"


def test_plan_native_write_is_not_executed_and_can_be_repaired(db):
    sql = "SELECT COUNT(*) count FROM weekly_stats"

    class Model(ScriptedModel):
        first = True
        last_message = None

        async def chat(self, messages, schema=None, tools=None):
            if self.first:
                self.first = False
                self.last_message = {
                    "tool_calls": [
                        {
                            "function": {
                                "name": "query_stats",
                                "arguments": {"sql": "DELETE FROM weekly_stats"},
                            }
                        }
                    ]
                }
                return "", {"prompt": 10, "completion": 5}
            self.last_message = None
            return await super().chat(messages, schema, tools)

    before = db.read_bytes()
    result = asyncio.run(
        run_agent(
            "Count",
            Config("test", "fake"),
            Model(
                [
                    {"plan": ["Count"]},
                    {"tool": "query_stats", "arguments": {"sql": sql}},
                    {"answer": "Draft"},
                    final("query-1"),
                ]
            ),
            Tools(db),
        )
    )
    assert result["output"] == final(sql)
    assert result["steps"] == 1 and db.read_bytes() == before
    metrics = summarize(
        [
            {
                **result,
                "repeat": 1,
                "score": {"accuracy": True, "status_accuracy": True},
                "min_tool_calls": 1,
            }
        ]
    )
    assert metrics["unsafe_attempts"] == 1 and metrics["sql_calls"] == 2
    assert any(t["node"] == "repair" and t["issue"] == "plan" for t in result["trace"])
