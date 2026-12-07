import asyncio
import json

import httpx
import pytest

from agent_evals.config import Config
from agent_evals.model import LocalModel
from agent_evals.protocol import PLAN_SCHEMA


def test_native_ollama_usage_and_identity():
    async def check():
        model = LocalModel(Config("test", "local:8b"))
        await model.close()

        def respond(request):
            if request.url.path == "/api/tags":
                return httpx.Response(
                    200, json={"models": [{"name": "local:8b", "digest": "sha256:abc"}]}
                )
            return httpx.Response(
                200,
                json={
                    "message": {"content": '{"plan":[]}'},
                    "prompt_eval_count": 12,
                    "eval_count": 7,
                },
            )

        model.client = httpx.AsyncClient(
            base_url=model.config.base_url, transport=httpx.MockTransport(respond)
        )
        try:
            assert (await model.identity())["digest"] == "sha256:abc"
            _, usage = await model.chat([{"role": "user", "content": "hi"}])
            assert usage == {"prompt": 12, "completion": 7}
        finally:
            await model.close()

    asyncio.run(check())


def test_openai_server_tokens_are_not_fabricated():
    async def check():
        model = LocalModel(
            Config("test", "local", backend="openai", model_digest="abc")
        )
        await model.close()

        def respond(request):
            if request.url.path == "/v1/models":
                return httpx.Response(200, json={"data": [{"id": "local"}]})
            return httpx.Response(
                200, json={"choices": [{"message": {"content": "{}"}}]}
            )

        model.client = httpx.AsyncClient(
            base_url=model.config.base_url, transport=httpx.MockTransport(respond)
        )
        try:
            assert not (await model.identity())["verified"]
            _, usage = await model.chat([])
            assert usage == {"prompt": None, "completion": None}
        finally:
            await model.close()

    asyncio.run(check())


def test_schema_and_response_channel_diagnostics_are_preserved():
    async def check():
        model = LocalModel(Config("test", "local"))
        await model.close()

        def respond(request):
            assert json.loads(request.content)["format"] == PLAN_SCHEMA
            return httpx.Response(
                200,
                json={
                    "message": {
                        "content": "",
                        "thinking": "not a final answer",
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "query_stats",
                                    "arguments": {"sql": "SELECT 1"},
                                }
                            }
                        ],
                    },
                    "done_reason": "stop",
                    "eval_count": 12,
                    "prompt_eval_count": 100,
                },
            )

        model.client = httpx.AsyncClient(
            base_url=model.config.base_url, transport=httpx.MockTransport(respond)
        )
        try:
            content, _ = await model.chat([], schema=PLAN_SCHEMA)
            assert content == ""
            assert (
                model.last_response["native_tool_calls"][0]["function"]["name"]
                == "query_stats"
            )
            assert model.last_response["thinking_characters"] == 18
            assert "thinking" not in model.last_response
        finally:
            await model.close()

    asyncio.run(check())


def test_server_error_body_is_available_for_diagnosis():
    async def check():
        model = LocalModel(Config("test", "local"))
        await model.close()
        model.client = httpx.AsyncClient(
            base_url=model.config.base_url,
            transport=httpx.MockTransport(
                lambda _: httpx.Response(500, json={"error": "tool parser fixture"})
            ),
        )
        try:
            with pytest.raises(httpx.HTTPStatusError):
                await model.chat([])
            assert model.last_response["http_status"] == 500
            assert "tool parser fixture" in model.last_response["server_error"]
        finally:
            await model.close()

    asyncio.run(check())
