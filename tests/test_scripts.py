"""Exercise bootstrap handoffs against a simulated checkout, including failures."""

import os
import shutil
import subprocess

from agent_evals.paths import ROOT


def test_setup_dry_run_apply_and_failures(tmp_path):
    checkout = tmp_path / "checkout with space"
    scripts = checkout / "scripts"
    scripts.mkdir(parents=True)
    shutil.copy2(ROOT / "scripts/setup.sh", scripts / "setup.sh")
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    uv = fake_bin / "uv"
    uv.write_text(
        '#!/bin/bash\necho uv >> "$STUB_LOG"\n'
        'if [ "${STUB_FAIL:-}" = "1" ]; then exit 9; fi\n'
    )
    uv.chmod(0o755)
    py = checkout / ".venv/bin/python"
    py.parent.mkdir(parents=True)
    py.write_text('#!/bin/bash\necho python >> "$STUB_LOG"\n')
    py.chmod(0o755)
    log = tmp_path / "calls"
    env = {**os.environ, "PATH": str(fake_bin) + ":/usr/bin:/bin", "STUB_LOG": str(log)}
    result = subprocess.run(
        [str(scripts / "setup.sh")], cwd="/", env=env, text=True, capture_output=True
    )
    assert result.returncode == 0 and "Dry run" in result.stdout and not log.exists()
    result = subprocess.run(
        [str(scripts / "setup.sh"), "--apply"],
        cwd="/",
        env=env,
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0
    assert log.read_text().splitlines() == ["uv", "python", "python", "python"]
    log.unlink()
    env["STUB_FAIL"] = "1"
    result = subprocess.run(
        [str(scripts / "setup.sh"), "--apply"],
        cwd="/",
        env=env,
        text=True,
        capture_output=True,
    )
    assert result.returncode == 9 and log.read_text().splitlines() == ["uv"]
    uv.unlink()
    result = subprocess.run(
        [str(scripts / "setup.sh"), "--apply"],
        cwd="/",
        env=env,
        text=True,
        capture_output=True,
    )
    assert result.returncode != 0 and "uv is required" in result.stderr


def test_experiment_wrapper_missing_venv(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    shutil.copy2(ROOT / "scripts/experiments.sh", scripts / "experiments.sh")
    result = subprocess.run(
        [str(scripts / "experiments.sh")], cwd="/", text=True, capture_output=True
    )
    assert result.returncode == 1 and "setup" in result.stderr


def test_experiment_server_failure_is_actionable(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    shutil.copy2(ROOT / "scripts/experiments.sh", scripts / "experiments.sh")
    py = tmp_path / ".venv/bin/python"
    py.parent.mkdir(parents=True)
    py.write_text("#!/bin/bash\nexit 88\n")
    py.chmod(0o755)
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    for name, content in {"curl": "exit 1", "ollama": "exit 7"}.items():
        path = fake_bin / name
        path.write_text("#!/bin/bash\n" + content + "\n")
        path.chmod(0o755)
    env = {**os.environ, "PATH": str(fake_bin) + ":/usr/bin:/bin"}
    result = subprocess.run(
        [str(scripts / "experiments.sh"), "--apply"],
        cwd="/",
        env=env,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert result.returncode == 1 and "Ollama did not start" in result.stderr


def test_experiment_reuses_existing_server(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    shutil.copy2(ROOT / "scripts/experiments.sh", scripts / "experiments.sh")
    py = tmp_path / ".venv/bin/python"
    py.parent.mkdir(parents=True)
    py.write_text('#!/bin/bash\necho "$2"\n')
    py.chmod(0o755)
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    curl = fake_bin / "curl"
    curl.write_text("#!/bin/bash\nexit 0\n")
    curl.chmod(0o755)
    env = {**os.environ, "PATH": str(fake_bin) + ":/usr/bin:/bin"}
    result = subprocess.run(
        [str(scripts / "experiments.sh"), "--apply"],
        cwd="/",
        env=env,
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0 and "--apply" in result.stdout


def test_connect_checkout_retry_preserves_work_files(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    path = scripts / "connect-checkout.sh"
    shutil.copy2(ROOT / "scripts/connect-checkout.sh", path)
    work = tmp_path / "keep.txt"
    work.write_text("unsaved work")
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    git = fake_bin / "git"
    git.write_text("""#!/bin/bash
if [ "$1" = init ]; then mkdir -p "$4/.git"; exit 0; fi
shift 2
if [ "$1" = remote ] && [ "$2" = get-url ]; then
  echo https://github.com/azlarry/nfl_agent_evals.git
fi
if [ "$1" = fetch ] && [ "${STUB_FAIL:-}" = 1 ]; then exit 9; fi
exit 0
""")
    git.chmod(0o755)
    env = {**os.environ, "PATH": str(fake_bin) + ":/usr/bin:/bin", "STUB_FAIL": "1"}
    result = subprocess.run([str(path)], cwd="/", env=env, capture_output=True)
    assert result.returncode == 0 and not (tmp_path / ".git").exists()
    result = subprocess.run(
        [str(path), "--apply"], cwd="/", env=env, capture_output=True
    )
    assert result.returncode == 9 and (tmp_path / ".git/nfl-bootstrap").exists()
    env["STUB_FAIL"] = "0"
    result = subprocess.run(
        [str(path), "--apply"], cwd="/", env=env, capture_output=True
    )
    assert result.returncode == 0 and not (tmp_path / ".git/nfl-bootstrap").exists()
    assert work.read_text() == "unsaved work"
    result = subprocess.run(
        [str(path), "--apply"], cwd="/", env=env, text=True, capture_output=True
    )
    assert result.returncode == 0 and "leaving it untouched" in result.stdout
