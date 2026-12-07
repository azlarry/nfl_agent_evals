import json
import shutil
import subprocess
import sys

import pytest

from agent_evals.paths import ROOT
from agent_evals.readiness import SMOKE_CASES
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
            "records": [
                {
                    "id": i,
                    "score": {"accuracy": False},
                    "output": {
                        "status": "incomplete",
                        "answer": "Repeated invalid model JSON",
                    },
                    "trace": [],
                }
                for i in sorted(SMOKE_CASES)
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
    assert len(calls) == 4 and all(c["purpose"] == "smoke" for c in calls)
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
