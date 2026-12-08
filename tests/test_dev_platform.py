import json

import httpx
import pytest

from agent_evals.dev_platform import GIB, configured_models, validate_platform


def fixture_client(
    *, missing=False, context=131072, tools=True, probe=True, remote=False
):
    models = configured_models()
    installed = set() if missing else set(models)
    calls = []

    def model(name):
        return {
            "name": name,
            "digest": "digest-" + name,
            "size": 123,
            "details": {"quantization_level": "fixture"},
        }

    def respond(request):
        data = json.loads(request.content) if request.content else {}
        calls.append((request.url.path, data))
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [model(n) for n in installed]})
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "fixture"})
        if request.url.path == "/api/pull":
            installed.add(data["model"])
            return httpx.Response(
                200, text='{"status":"pulling"}\n{"status":"success"}\n'
            )
        if request.url.path == "/api/show":
            return httpx.Response(
                200,
                json={
                    "model_info": {
                        "general.architecture": "fixture",
                        "fixture.context_length": context,
                    },
                    "capabilities": ["completion", "tools"]
                    if tools
                    else ["completion"],
                    "remote_host": "remote" if remote else None,
                },
            )
        if request.url.path == "/api/chat":
            assert data["options"]["num_ctx"] == 8192
            assert data["options"]["num_predict"] == 16
            assert data["keep_alive"] == 0
            return httpx.Response(
                200,
                json={
                    "done": probe,
                    "eval_count": 16 if probe else 0,
                    "done_reason": "length",
                    "message": {"content": ""},
                },
            )
        raise AssertionError(request.url)

    return (
        models,
        calls,
        httpx.Client(
            base_url="http://127.0.0.1:11434", transport=httpx.MockTransport(respond)
        ),
    )


@pytest.mark.parametrize("missing", [False, True])
def test_missing_models_are_pulled_once_and_probes_are_not_accuracy_gates(missing):
    models, calls, client = fixture_client(missing=missing)
    expected = {name: "digest-" + name for name in models}
    report = {}
    with client:
        validate_platform(
            client,
            models,
            expected,
            64 * GIB,
            report,
            disk_free=50 * GIB,
            progress=lambda message: None,
        )
    assert report["status"] == "ready" and len(report["models"]) == 2
    assert len([p for p, _ in calls if p == "/api/pull"]) == (2 if missing else 0)
    assert all(r["historical_digest_match"] for r in report["models"])
    assert report["ollama_server_version"] == "fixture"


@pytest.mark.parametrize(
    "option", ["memory", "disk", "context", "tools", "probe", "remote"]
)
def test_invalid_platform_fails_before_claiming_ready(option):
    kwargs = {"missing": option == "disk"}
    if option == "context":
        kwargs["context"] = 4096
    if option == "tools":
        kwargs["tools"] = False
    if option == "probe":
        kwargs["probe"] = False
    if option == "remote":
        kwargs["remote"] = True
    models, calls, client = fixture_client(**kwargs)
    report = {}
    with client, pytest.raises(ValueError):
        validate_platform(
            client,
            models,
            {},
            16 * GIB if option == "memory" else 64 * GIB,
            report,
            disk_free=0 if option == "disk" else 50 * GIB,
        )
    assert report.get("status") != "ready"
    if option in {"memory", "disk"}:
        assert not any(p == "/api/pull" for p, _ in calls)


def test_historical_digest_change_is_visible_without_overwriting_existing_models():
    models, calls, client = fixture_client()
    report = {}
    messages = []
    with client:
        validate_platform(
            client,
            models,
            {n: "older" for n in models},
            64 * GIB,
            report,
            progress=messages.append,
        )
    assert report["status"] == "ready"
    assert all(r["historical_digest_match"] is False for r in report["models"])
    assert any("differs" in m for m in messages)
    assert not any(p == "/api/pull" for p, _ in calls)
