"""Provision missing local model tags and verify the configured inference platform."""

import argparse
import json
import os
import platform
import shutil
from pathlib import Path

import httpx

from agent_evals.config import load_config
from agent_evals.paths import ROOT

GIB = 1024**3
PROFILES = ("small-direct", "small-planning", "large-direct", "large-planning")


def configured_models(root=ROOT):
    models = {}
    for name in PROFILES:
        config = load_config(root / "configs" / (name + ".yaml"))
        if config.backend != "ollama":
            raise ValueError("Studio setup requires the configured Ollama backend")
        prior = models.get(config.model)
        if prior and prior.base_url != config.base_url:
            raise ValueError("A model has conflicting server addresses")
        models[config.model] = config
    if len({c.base_url for c in models.values()}) != 1:
        raise ValueError("Studio setup expects one loopback Ollama server")
    return models


def baseline_digests(root=ROOT):
    result = {}
    folder = root / "reports/matrix-2026-12-08"
    for path in folder.glob("*-model-*.json"):
        report = json.loads(path.read_text())
        if "model_identity" in report:
            result[report["config"]["model"]] = report["model_identity"]["digest"]
    return result


def tags(client):
    response = client.get("/api/tags")
    response.raise_for_status()
    return {m["name"]: m for m in response.json()["models"]}


def find_model(installed, name):
    return installed.get(name) or installed.get(name + ":latest")


def pull(client, model, progress=print):
    previous = None
    with client.stream(
        "POST",
        "/api/pull",
        json={"model": model, "stream": True},
        timeout=httpx.Timeout(600, connect=10),
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line:
                continue
            event = json.loads(line)
            if event.get("error"):
                raise ValueError("Model registry reported a download failure: " + model)
            status = event.get("status")
            if status and status != previous:
                progress(model + ": " + status)
                previous = status


def available_disk():
    path = Path(os.environ.get("OLLAMA_MODELS", str(Path.home() / ".ollama/models")))
    while not path.exists():
        path = path.parent
    return shutil.disk_usage(path).free


def validate_platform(
    client, models, expected, memory_bytes, report, *, disk_free=None, progress=print
):
    if memory_bytes < 32 * GIB:
        raise ValueError(
            "At least 32 GiB physical RAM is required by this setup profile"
        )
    report.update(status="checking", memory_bytes=memory_bytes, models=[])
    installed = tags(client)
    missing = [name for name in models if not find_model(installed, name)]
    if missing:
        # Capacity planning estimate, not an assertion about registry artifacts.
        required = (5 + sum(15 if "20b" in n.lower() else 5 for n in missing)) * GIB
        free = available_disk() if disk_free is None else disk_free
        report.update(download_free_bytes=free, estimated_download_space_bytes=required)
        if free < required:
            raise ValueError(
                "Insufficient free space for missing models and download reserve"
            )
        for name in missing:
            pull(client, name, progress)
        installed = tags(client)
    try:
        response = client.get("/api/version")
        response.raise_for_status()
        report["ollama_server_version"] = response.json().get("version")
    except (httpx.HTTPError, ValueError, KeyError):
        report["ollama_server_version"] = None
    for name, config in models.items():
        item = find_model(installed, name)
        if not item or not item.get("digest"):
            raise ValueError(
                "Model absent or missing digest after provisioning: " + name
            )
        response = client.post("/api/show", json={"model": name})
        response.raise_for_status()
        shown = response.json()
        if shown.get("remote_host") or shown.get("remote_model"):
            raise ValueError(
                "A local model artifact is required, not a cloud model: " + name
            )
        info = shown.get("model_info", {})
        arch = info.get("general.architecture")
        context = info.get(str(arch) + ".context_length")
        if type(context) is not int or context < config.context_window:
            raise ValueError(
                "Model context capacity is unverified or too small: " + name
            )
        capabilities = shown.get("capabilities")
        if capabilities is not None and not isinstance(capabilities, list):
            raise ValueError("Invalid model capabilities metadata: " + name)
        if capabilities is not None and "tools" not in capabilities:
            raise ValueError("Model does not advertise tool support: " + name)
        progress("Loading platform probe: " + name)
        response = client.post(
            "/api/chat",
            json={
                "model": name,
                "stream": False,
                "keep_alive": 0,
                "messages": [{"role": "user", "content": "Reply with ready."}],
                "options": {
                    "temperature": 0,
                    "seed": config.seed,
                    "num_ctx": config.context_window,
                    "num_predict": 16,
                },
            },
            timeout=config.timeout_s,
        )
        response.raise_for_status()
        probe = response.json()
        if (
            probe.get("done") is not True
            or type(probe.get("eval_count")) is not int
            or probe["eval_count"] < 1
        ):
            raise ValueError("Model did not perform the inference load probe: " + name)
        actual = item["digest"].removeprefix("sha256:")
        baseline = expected.get(name)
        match = actual == baseline.removeprefix("sha256:") if baseline else None
        report["models"].append(
            {
                "model": name,
                "digest": item["digest"],
                "size_bytes": item.get("size"),
                "details": item.get("details", {}),
                "declared_context": context,
                "configured_context": config.context_window,
                "tools_capability_verified": bool(
                    capabilities and "tools" in capabilities
                ),
                "historical_digest_match": match,
                "historical_digest": baseline,
                "probe": {
                    "done": True,
                    "generated_tokens": probe["eval_count"],
                    "done_reason": probe.get("done_reason"),
                },
            }
        )
        progress("Validated: " + name)
        if match is False:
            progress(
                "Artifact differs from historical reports; new digest recorded: " + name
            )
    report.update(
        status="ready",
        purpose="Platform load/API checks, not NFL accuracy",
        limits="Models are probed sequentially and unloaded after each probe. "
        "More memory does not change configs. Hardware/server/digest differences "
        "must be considered before comparing machines or historical runs.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--source-sha", default=None)
    parser.add_argument("--memory-bytes", type=int, required=False, default=0)
    parser.add_argument("--cpu-model", default="unknown")
    args = parser.parse_args()
    if not args.apply:
        print(
            "Dry run: provision missing configured models and run bounded load probes."
        )
        return
    models = configured_models()
    report = {
        "source_sha": args.source_sha,
        "machine": platform.machine(),
        "macos_version": platform.mac_ver()[0],
        "python_version": platform.python_version(),
        "cpu_model": args.cpu_model,
    }
    path = ROOT / "reports/local/platform/validation.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with httpx.Client(
            base_url=next(iter(models.values())).base_url, timeout=30, trust_env=False
        ) as client:
            validate_platform(
                client, models, baseline_digests(), args.memory_bytes, report
            )
    except Exception as exc:
        report.update(status="failed", error_type=type(exc).__name__, error=str(exc))
    if path.exists():
        shutil.copy2(path, path.with_suffix(".json.bak"))
    path.write_text(json.dumps(report, indent=2) + "\n")
    if json.loads(path.read_text()) != report:
        raise ValueError("Platform report verification failed")
    print("Platform validation: " + report["status"])
    print(str(path))
    if report["status"] != "ready":
        print(report["error"])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
