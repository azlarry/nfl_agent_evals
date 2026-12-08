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
    assert log.read_text().splitlines() == [
        "uv",
        "python",
        "python",
        "python",
        "python",
    ]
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


def test_multihop_issue_handoff(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    path = scripts / "track-multihop.sh"
    shutil.copy2(ROOT / "scripts/track-multihop.sh", path)
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    gh = fake_bin / "gh"
    gh.write_text("""#!/bin/bash
echo "$1 $2" >> "$STUB_LOG"
if [ "${STUB_FAIL:-}" = "$1-$2" ]; then exit 9; fi
URL=https://github.com/azlarry/nfl_agent_evals/issues/123
if [ "$1" = api ]; then echo "${STUB_LOGIN:-azlarry}"; fi
if [ "$2" = list ]; then
  if [ "${STUB_EXIST:-}" = 1 ]; then
    echo '[{"title":"Improve multi-hop forecast queries with table-specific schema guidance","url":"https://github.com/azlarry/nfl_agent_evals/issues/123"}]'
  else echo '[]'; fi
fi
if [ "$2" = create ]; then echo "$URL"; fi
if [ "$2" = view ]; then
  if [ "${STUB_BAD_VERIFY:-}" = 1 ]; then echo wrong; else echo "$URL"; fi
fi
""")
    gh.chmod(0o755)
    log = tmp_path / "calls"
    env = {
        **os.environ,
        "PATH": str(fake_bin) + ":" + os.environ["PATH"],
        "STUB_LOG": str(log),
    }
    state = tmp_path / "reports/local/multihop/issue-url.txt"

    def invoke(apply=True, **extra):
        return subprocess.run(
            [str(path)] + (["--apply"] if apply else []),
            cwd="/",
            env={**env, **extra},
            text=True,
            capture_output=True,
        )

    assert invoke(False).returncode == 0 and not log.exists()
    for failure in ("api-user", "issue-list", "issue-create", "issue-view"):
        assert invoke(STUB_FAIL=failure).returncode == 9
        assert not state.exists()
    assert invoke(STUB_LOGIN="another-account").returncode == 1
    assert invoke(STUB_BAD_VERIFY="1").returncode == 1
    assert not state.exists()
    assert invoke().returncode == 0
    assert state.read_text().strip().endswith("/123")
    log.unlink()
    assert invoke(STUB_EXIST="1").returncode == 0
    assert "issue create" not in log.read_text()


def test_multihop_wrapper_preserves_work_and_forwards_only_targeted_run(tmp_path):
    checkout = tmp_path / "checkout with space"
    scripts = checkout / "scripts"
    scripts.mkdir(parents=True)
    path = scripts / "multihop.sh"
    shutil.copy2(ROOT / "scripts/multihop.sh", path)
    target = scripts / "experiments.sh"
    target.write_text('#!/bin/bash\nprintf "%s\\n" "$@"\n')
    target.chmod(0o755)
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    git = fake_bin / "git"
    git.write_text("""#!/bin/bash
shift 2
echo "$*" >> "$STUB_LOG"
case "$1" in
  branch) echo "${STUB_BRANCH:-main}" ;;
  rev-parse) [ "${STUB_NO_BRANCH:-}" != 1 ] ;;
  diff)
    if [ "$2" = --cached ]; then
      if [ -z "${4:-}" ]; then
        [ "${STUB_STAGED:-}" != 1 ]
      else [ "${STUB_INDEX_DIRTY:-}" != 1 ]; fi
    else [ "${STUB_WORK_DIRTY:-}" != 1 ]; fi ;;
  status) if [ "${STUB_STATUS_DIRTY:-}" = 1 ]; then echo '?? keep.txt'; fi ;;
  switch) exit 0 ;;
esac
""")
    git.chmod(0o755)
    log = tmp_path / "git-calls"
    env = {**os.environ, "PATH": str(fake_bin) + ":/usr/bin:/bin", "STUB_LOG": str(log)}

    def invoke(apply=True, **extra):
        return subprocess.run(
            [str(path)] + (["--apply"] if apply else []),
            cwd="/",
            env={**env, **extra},
            text=True,
            capture_output=True,
        )

    dry = invoke(False)
    assert dry.returncode == 0 and dry.stdout.splitlines() == ["--multi-hop"]
    assert not log.exists()
    for flag in ("STUB_WORK_DIRTY", "STUB_INDEX_DIRTY", "STUB_NO_BRANCH"):
        log.unlink(missing_ok=True)
        failed = invoke(STUB_STAGED="1", **{flag: "1"})
        assert failed.returncode != 0 and "--apply" not in failed.stdout
        assert "switch" not in log.read_text()
    failed = invoke(STUB_BRANCH="fix/1-multihop-schema", STUB_STATUS_DIRTY="1")
    assert failed.returncode == 1 and "clean" in failed.stderr
    result = invoke()
    assert result.returncode == 0
    assert result.stdout.splitlines() == ["--apply", "--multi-hop"]
    log.unlink()
    result = invoke(STUB_STAGED="1")
    assert result.returncode == 0 and "switch" in log.read_text()


def test_multihop_handoff_switches_real_git_prepared_index(tmp_path):
    checkout = tmp_path / "checkout with space"
    scripts = checkout / "scripts"
    scripts.mkdir(parents=True)
    wrapper = scripts / "multihop.sh"
    shutil.copy2(ROOT / "scripts/multihop.sh", wrapper)
    target = scripts / "experiments.sh"
    target.write_text('#!/bin/bash\nprintf "%s\\n" "$@"\n')
    target.chmod(0o755)

    def git(*args):
        return subprocess.run(
            [
                "git",
                "-c",
                "user.name=fixture",
                "-c",
                "user.email=fixture@users.noreply.github.com",
                *args,
            ],
            cwd=checkout,
            check=True,
            text=True,
            capture_output=True,
        )

    git("init", "-b", "main")
    work = checkout / "work.txt"
    work.write_text("baseline")
    git("add", ".")
    git("commit", "-m", "Baseline fixture")
    branch = "fix/1-multihop-schema"
    git("switch", "-c", branch)
    work.write_text("improved")
    git("add", ".")
    git("commit", "-m", "Experiment fixture")
    git("switch", "main")
    git("restore", "--source=" + branch, "--staged", "--worktree", ".")
    result = subprocess.run(
        [str(wrapper), "--apply"], cwd="/", check=True, text=True, capture_output=True
    )
    assert result.stdout.splitlines() == ["--apply", "--multi-hop"]
    assert git("branch", "--show-current").stdout.strip() == branch
    assert git("status", "--porcelain").stdout == ""
    assert work.read_text() == "improved"
    git("switch", "main")
    git("branch", "-D", branch)
    result = subprocess.run(
        [str(wrapper), "--apply"], cwd="/", check=True, text=True, capture_output=True
    )
    assert result.stdout.splitlines() == ["--apply", "--multi-hop"]
    assert git("branch", "--show-current").stdout.strip() == "main"
    assert work.read_text() == "baseline"
