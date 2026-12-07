"""Local-only model adapters. Preserve reported tokens; never invent usage."""

import httpx


class LocalModel:
    def __init__(self, config):
        self.config = config
        self.client = httpx.AsyncClient(
            base_url=config.base_url.rstrip("/"),
            timeout=config.timeout_s,
            trust_env=False,
        )

    async def close(self):
        await self.client.aclose()

    async def identity(self):
        c = self.config
        if c.backend == "ollama":
            response = await self.client.get("/api/tags")
            response.raise_for_status()
            models = response.json()["models"]
            item = next(
                (
                    m
                    for m in models
                    if m["name"] == c.model or m["name"] == c.model + ":latest"
                ),
                None,
            )
            if item is None:
                raise ValueError("Configured model is not installed: " + c.model)
            return {
                "model": item["name"],
                "digest": item["digest"],
                "details": item.get("details", {}),
                "verified": True,
            }
        response = await self.client.get("/v1/models")
        response.raise_for_status()
        if c.model not in [m["id"] for m in response.json()["data"]]:
            raise ValueError("Configured model is not served")
        if not c.model_digest:
            raise ValueError("OpenAI-compatible servers require model_digest in config")
        return {
            "model": c.model,
            "digest": c.model_digest,
            "verified": False,
            "note": "Artifact digest supplied by operator",
        }

    async def chat(self, messages):
        c = self.config
        if c.backend == "ollama":
            response = await self.client.post(
                "/api/chat",
                json={
                    "model": c.model,
                    "messages": messages,
                    "stream": False,
                    "format": "json",
                    "options": {
                        "temperature": c.temperature,
                        "seed": c.seed,
                        "num_ctx": c.context_window,
                        "num_predict": c.max_output_tokens,
                    },
                },
            )
            response.raise_for_status()
            result = response.json()
            return result["message"]["content"], {
                "prompt": result.get("prompt_eval_count"),
                "completion": result.get("eval_count"),
            }
        response = await self.client.post(
            "/v1/chat/completions",
            json={
                "model": c.model,
                "messages": messages,
                "temperature": c.temperature,
                "seed": c.seed,
                "max_tokens": c.max_output_tokens,
                "response_format": {"type": "json_object"},
            },
        )
        response.raise_for_status()
        result = response.json()
        usage = result.get("usage", {})
        return result["choices"][0]["message"]["content"], {
            "prompt": usage.get("prompt_tokens"),
            "completion": usage.get("completion_tokens"),
        }
