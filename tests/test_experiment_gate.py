import json
import shutil
import subprocess
import sys

import pytest

from agent_evals.paths import ROOT
from scripts import experiments


def test_full_matrix_is_not_started_after_failed_probe(monkeypatch, tmp_path):
    calls = []

    async def preflight(configs):
        return None

    def fake_run(config, golden, db, **kwargs):
        calls.append(kwargs)
        kwargs["out_dir"].mkdir(parents=True, exist_ok=True)
        return {
            "created_at": "fixture",
            "config": config.dict(),
            "model_identity": {"digest": config.model},
            "mode": "model",
            "code": {"sha": "fixture"},
            "dataset_commit": "data",
            "dataset_sha256": "db",
            "golden_sha256": "gold",
            "records": [
                {
                    "id": i,
                    "score": {"accuracy": False},
                    "output": {
                        "status": "incomplete",
                        "answer": "Repeated invalid model JSON",
                        "values": {},
                        "citations": [],
                    },
                    "trace": [],
                }
                for i in sorted(kwargs["case_ids"])
            ],
        }

    monkeypatch.setattr(experiments, "preflight", preflight)
    monkeypatch.setattr(experiments, "run", fake_run)
    monkeypatch.setattr(
        sys, "argv", ["experiments", "--apply", "--out-dir", str(tmp_path)]
    )
    with pytest.raises(SystemExit) as exc:
        experiments.main()
    assert exc.value.code == 1
    assert len(calls) == 4 and all(c["purpose"] == "connection" for c in calls)
    assert not json.loads((tmp_path / "smoke/readiness.json").read_text())["ready"]


def test_smoke_wrapper_only_requests_probe(tmp_path):
    scripts = tmp_path / "checkout with space/scripts"
    scripts.mkdir(parents=True)
    shutil.copy2(ROOT / "scripts/smoke.sh", scripts / "smoke.sh")
    target = scripts / "experiments.sh"
    target.write_text('#!/bin/bash\nprintf "%s\\n" "$@"\n')
    target.chmod(0o755)
    result = subprocess.run(
        [str(scripts / "smoke.sh")], cwd="/", capture_output=True, text=True, check=True
    )
    assert result.stdout.splitlines() == ["--smoke"]
    result = subprocess.run(
        [str(scripts / "smoke.sh"), "--apply"],
        cwd="/",
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.splitlines() == ["--apply", "--smoke"]


def test_connection_success_still_requires_broader_probe(monkeypatch, tmp_path):
    calls = []

    async def preflight(configs):
        return None

    def fake_run(config, golden, db, **kwargs):
        calls.append(kwargs)
        kwargs["out_dir"].mkdir(parents=True, exist_ok=True)
        rows = []
        for ident in sorted(kwargs["case_ids"]):
            failed = kwargs["purpose"] == "smoke" and ident == "multi_hop-001"
            rows.append(
                {
                    "id": ident,
                    "score": {"accuracy": not failed},
                    "trace": [
                        {"node": "tool", "tool": "query_stats", "result": {"ok": True}}
                    ],
                    "output": {
                        "status": "incomplete" if failed else "answered",
                        "answer": "Agent error: HTTPStatusError"
                        if failed
                        else "Result",
                        "values": {},
                        "citations": [],
                    },
                }
            )
        return {
            "created_at": "fixture",
            "records": rows,
            "config": config.dict(),
            "model_identity": {"digest": config.model},
            "mode": "model",
            "code": {"sha": "fixture"},
            "dataset_commit": "data",
            "dataset_sha256": "db",
            "golden_sha256": "gold",
        }

    monkeypatch.setattr(experiments, "preflight", preflight)
    monkeypatch.setattr(experiments, "run", fake_run)
    monkeypatch.setattr(
        sys, "argv", ["experiments", "--apply", "--out-dir", str(tmp_path)]
    )
    with pytest.raises(SystemExit) as exc:
        experiments.main()
    assert exc.value.code == 1
    assert [c["purpose"] for c in calls] == ["connection"] * 4 + ["smoke"] * 4
    status = json.loads((tmp_path / "smoke/readiness.json").read_text())
    assert status["stage"] == "category_probe" and not status["ready"]
    assert not (tmp_path / "latest.json").exists()
