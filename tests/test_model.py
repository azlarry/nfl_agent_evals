import asyncio

import httpx

from agent_evals.config import Config
from agent_evals.model import LocalModel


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
