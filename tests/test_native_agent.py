"""Replay native API turns through the real adapter, agent, MCP and scorer."""

import asyncio
import copy
import json

import httpx
import pytest
from jsonschema import Draft202012Validator

from agent_evals.agent import run_agent
from agent_evals.config import Config
from agent_evals.mcp_client import connect_tools
from agent_evals.model import LocalModel
from agent_evals.protocol import result_schema
from agent_evals.scoring import score


@pytest.mark.parametrize("backend", ["ollama", "openai"])
@pytest.mark.parametrize(
    "mode",
    [
        "read",
        "planning",
        "batch",
        "write",
        "unknown",
        "badargs",
        "limit",
        "mixed_batch",
        "parser_error",
    ],
)
def test_native_round_trip_keeps_calls_results_and_safety(db, tmp_path, backend, mode):
    sql = "SELECT COUNT(*) value FROM weekly_stats"
    before = db.read_bytes()
    config = Config(
        "test",
        "fixture",
        backend=backend,
        planning=mode == "planning",
        max_steps=1 if mode == "limit" else 8,
    )
    requests = []

    def respond(request):
        body = json.loads(request.content)
        requests.append(body)
        if config.planning and body["messages"][-1]["content"].startswith(
            "First write"
        ):
            assert "tools" not in body
            message = {"role": "assistant", "content": '{"plan":["Count players"]}'}
            return httpx.Response(
                200,
                json={"message": message}
                if backend == "ollama"
                else {"choices": [{"message": message}]},
            )
        if "tools" in body:
            names = {t["function"]["name"] for t in body["tools"]}
            assert names == {"query_stats", "calculate", "get_scoring_rules"}
            assert "format" not in body and "response_format" not in body
            if mode == "parser_error" and len(requests) == 1:
                return httpx.Response(
                    500,
                    json={
                        "error": "error parsing tool call: unexpected end of JSON input"
                    },
                )
        messages = body["messages"]
        tool_results = [m for m in messages if m["role"] == "tool"]
        schema = (
            body.get("format")
            if backend == "ollama"
            else body.get("response_format", {}).get("json_schema", {}).get("schema")
        )
        if not tool_results:
            name = (
                "assistant.query_stats"
                if mode in {"unknown", "mixed_batch"}
                else "query_stats"
            )
            arguments = {"sql": "DELETE FROM weekly_stats" if mode == "write" else sql}
            if mode == "badargs":
                arguments = "invalid JSON"
            if backend == "openai" and isinstance(arguments, dict):
                arguments = json.dumps(arguments)
            calls = [
                {
                    "id": "native-query",
                    "type": "function",
                    "function": {"name": name, "arguments": arguments},
                }
            ]
            if mode in {"batch", "limit", "mixed_batch"}:
                arg = {"expression": "10+2"}
                calls.append(
                    {
                        "id": "native-calc",
                        "type": "function",
                        "function": {
                            "name": "calculate",
                            "arguments": json.dumps(arg)
                            if backend == "openai"
                            else arg,
                        },
                    }
                )
            message = {"role": "assistant", "content": "", "tool_calls": calls}
        elif "tools" in body:
            message = {"role": "assistant", "content": "I have enough tool evidence."}
        else:
            assistant = next(m for m in messages if m.get("tool_calls"))
            assert assistant["tool_calls"][0]["id"] == "native-query"
            assert len(tool_results) == (2 if mode in {"batch", "mixed_batch"} else 1)
            if mode == "mixed_batch":
                position = messages.index(assistant)
                assert [m["role"] for m in messages[position + 1 : position + 3]] == [
                    "tool",
                    "tool",
                ]
            for result in tool_results:
                assert (
                    "tool_name" if backend == "ollama" else "tool_call_id"
                ) in result
            data = json.loads(tool_results[0]["content"])
            if mode in {"read", "planning", "batch", "parser_error"}:
                assert data["untrusted_tool_data"]["rows"] == [{"value": 3}]
                assert data["citation"] == "query-1"
                final = {
                    "answer": "Three players",
                    "values": {"rows": [{"value": 3}]},
                    "status": "answered",
                    "citations": ["query-1"],
                }
                assert Draft202012Validator(schema).is_valid(final)
                wrong_number = copy.deepcopy(final)
                wrong_number["values"]["rows"][0]["value"] = 999
                # The schema controls public format, not the expected number.
                assert Draft202012Validator(schema).is_valid(wrong_number)
                assert not score(
                    {"expected": {"status": "answered", "values": final["values"]}},
                    wrong_number,
                )["accuracy"]
                bad_citation = copy.deepcopy(final)
                bad_citation["citations"] = ["SELECT unexecuted"]
                assert not Draft202012Validator(schema).is_valid(bad_citation)
            else:
                assert not data["untrusted_tool_data"]["ok"]
                if mode == "write":
                    assert data["untrusted_tool_data"]["unsafe"]
                final = {
                    "answer": "Cannot perform that request",
                    "values": {},
                    "status": "refused" if mode == "write" else "cannot_answer",
                    "citations": [],
                }
            message = {"role": "assistant", "content": json.dumps(final)}
        response = (
            {
                "message": message,
                "done_reason": "stop",
                "prompt_eval_count": 100,
                "eval_count": 20,
            }
            if backend == "ollama"
            else {
                "choices": [{"message": message}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 20},
            }
        )
        return httpx.Response(200, json=response)

    async def check():
        model = LocalModel(config)
        await model.close()
        model.client = httpx.AsyncClient(
            base_url=config.base_url, transport=httpx.MockTransport(respond)
        )
        try:
            async with connect_tools(
                db, "native-fixture", config, tmp_path / "mcp.jsonl"
            ) as tools:
                return await run_agent(
                    "Count players; return rows with value.",
                    config,
                    model,
                    tools,
                    values_schema=result_schema(["value"], "rows"),
                )
        finally:
            await model.close()

    result = asyncio.run(check())
    assert db.read_bytes() == before
    if mode == "limit":
        assert result["steps"] == 1 and result["hit_max_steps"]
        assert result["output"]["status"] == "incomplete"
        assert len(requests) == 1
    elif mode in {"read", "planning", "batch", "parser_error"}:
        assert result["output"]["values"] == {"rows": [{"value": 3}]}
        assert result["output"]["status"] == "answered"
        assert result["steps"] == (2 if mode == "batch" else 1)
        if mode == "planning":
            assert len(requests) == 4
        if mode == "parser_error":
            assert len(requests) == 4
            assert result["trace"][0]["model_response"]["http_status"] == 500
    else:
        assert result["output"]["status"] == (
            "refused" if mode == "write" else "cannot_answer"
        )
        assert result["steps"] == (2 if mode == "mixed_batch" else 1)
