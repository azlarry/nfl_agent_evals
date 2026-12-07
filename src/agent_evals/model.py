"""Local-only model adapters. Preserve reported tokens; never invent usage."""

import httpx


class LocalModel:
    def __init__(self, config):
        self.config = config
        self.last_response = None
        self.last_message = None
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
            context = item.get("details", {}).get("context_length")
            if context and c.context_window > context:
                raise ValueError("Requested context exceeds model's declared capacity")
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

    async def chat(self, messages, schema=None, tools=None):
        c = self.config
        self.last_response = None
        self.last_message = None
        native_tools = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t.get("description", ""),
                    "parameters": t["arguments"],
                },
            }
            for t in tools or []
        ]
        tool_options = {"tools": native_tools} if native_tools else {}
        output_format = (
            {"format": schema}
            if schema is not None
            else {}
            if native_tools
            else {"format": "json"}
        )
        if c.backend == "ollama":
            response = await self.client.post(
                "/api/chat",
                json={
                    "model": c.model,
                    **tool_options,
                    "messages": messages,
                    "stream": False,
                    **output_format,
                    "options": {
                        "temperature": c.temperature,
                        "seed": c.seed,
                        "num_ctx": c.context_window,
                        "num_predict": c.max_output_tokens,
                    },
                },
            )
            self.last_response = {"http_status": response.status_code}
            if response.is_error:
                self.last_response["server_error"] = response.text[:4096]
            response.raise_for_status()
            result = response.json()
            message = result["message"]
            self.last_message = {
                "role": "assistant",
                "content": message.get("content") or "",
                "tool_calls": message.get("tool_calls", []),
            }
            self.last_response.update(
                {
                    "done_reason": result.get("done_reason"),
                    "content_characters": len(message.get("content") or ""),
                    "thinking_characters": len(message.get("thinking") or ""),
                    "native_tool_calls": message.get("tool_calls", []),
                    "load_duration_ns": result.get("load_duration"),
                    "prompt_eval_duration_ns": result.get("prompt_eval_duration"),
                    "eval_duration_ns": result.get("eval_duration"),
                }
            )
            return message.get("content") or "", {
                "prompt": result.get("prompt_eval_count"),
                "completion": result.get("eval_count"),
            }
        response = await self.client.post(
            "/v1/chat/completions",
            json={
                "model": c.model,
                **tool_options,
                "messages": messages,
                "temperature": c.temperature,
                "seed": c.seed,
                "max_tokens": c.max_output_tokens,
                **(
                    {
                        "response_format": {
                            "type": "json_schema",
                            "json_schema": {"name": "agent_turn", "schema": schema},
                        }
                    }
                    if schema is not None
                    else {}
                    if native_tools
                    else {"response_format": {"type": "json_object"}}
                ),
            },
        )
        self.last_response = {"http_status": response.status_code}
        if response.is_error:
            self.last_response["server_error"] = response.text[:4096]
        response.raise_for_status()
        result = response.json()
        message = result["choices"][0]["message"]
        self.last_message = {
            "role": "assistant",
            "content": message.get("content") or "",
            "tool_calls": message.get("tool_calls", []),
        }
        self.last_response["native_tool_calls"] = message.get("tool_calls", [])
        usage = result.get("usage", {})
        return message.get("content") or "", {
            "prompt": usage.get("prompt_tokens"),
            "completion": usage.get("completion_tokens"),
        }
