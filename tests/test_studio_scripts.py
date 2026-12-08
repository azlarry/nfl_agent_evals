import os
import shutil
import subprocess

from agent_evals.paths import ROOT


def executable(path, text):
    path.write_text("#!/bin/bash\n" + text + "\n")
    path.chmod(0o755)


def test_standalone_studio_bootstrap_preserves_existing_work(tmp_path):
    script = tmp_path / "studio-start.sh"
    shutil.copy2(ROOT / "scripts/studio-start.sh", script)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    log = tmp_path / "calls"
    setup = tmp_path / "studio-template.sh"
    executable(setup, 'echo platform >> "$STUB_LOG"')
    executable(bindir / "uname", "echo Darwin")
    executable(
        bindir / "xcode-select",
        """
echo "xcode $*" >> "$STUB_LOG"
if [ "$1" = -p ] && [ "${STUB_CLT_MISSING:-}" = 1 ]; then exit 1; fi
""",
    )
    executable(
        bindir / "git",
        """
echo "git $*" >> "$STUB_LOG"
if [ "$1" = clone ]; then
  mkdir -p "$5/.git" "$5/scripts"
  cp "$STUB_SETUP" "$5/scripts/studio.sh"
  exit 0
fi
shift 2
case "$1" in
  remote) echo https://github.com/azlarry/nfl_agent_evals.git ;;
  status) if [ "${STUB_DIRTY:-}" = 1 ]; then echo ' M user.txt'; fi ;;
  fetch|merge)
    if [ "${STUB_FAIL:-}" = "$1" ]; then exit 9; fi ;;
  rev-parse)
    if [ "$2" = HEAD ] && [ "${STUB_AHEAD:-}" = 1 ]; then echo ahead
    else echo fixture; fi ;;
esac
""",
    )
    env = {
        **os.environ,
        "PATH": str(bindir) + ":/usr/bin:/bin",
        "STUB_LOG": str(log),
        "STUB_SETUP": str(setup),
    }
    destination = tmp_path / "checkout with space"

    def run(apply=True, **extra):
        args = [str(script), "--path", str(destination)] + (
            ["--apply"] if apply else []
        )
        return subprocess.run(
            args, cwd="/", env={**env, **extra}, capture_output=True, text=True
        )

    assert run(False).returncode == 0 and not destination.exists()
    assert run(STUB_CLT_MISSING="1").returncode == 2
    assert not destination.exists()
    assert run().returncode == 0
    assert "platform" in log.read_text()
    log.unlink()
    assert run(STUB_DIRTY="1").returncode == 1
    assert "fetch" not in log.read_text() and "platform" not in log.read_text()
    assert run(STUB_FAIL="merge").returncode == 9
    assert run(STUB_AHEAD="1").returncode == 1
    log.unlink()
    assert run().returncode == 0
    assert "git clone" not in log.read_text()


def test_studio_setup_existing_server_failures_and_private_identity(tmp_path):
    root = tmp_path / "checkout"
    scripts = root / "scripts"
    scripts.mkdir(parents=True)
    script = scripts / "studio.sh"
    shutil.copy2(ROOT / "scripts/studio.sh", script)
    executable(
        scripts / "setup.sh",
        'echo setup >> "$STUB_LOG"\nif [ "${STUB_FAIL:-}" = setup ]; then exit 9; fi',
    )
    py = root / ".venv/bin/python"
    py.parent.mkdir(parents=True)
    executable(
        py,
        'echo "python $*" >> "$STUB_LOG"\n'
        'if [ "${STUB_FAIL:-}" = validation ] && '
        '[ "$2" = agent_evals.dev_platform ]; then exit 9; fi',
    )
    bindir = tmp_path / "bin"
    bindir.mkdir()
    executable(
        bindir / "uname", 'if [ "$1" = -s ]; then echo Darwin; else echo arm64; fi'
    )
    executable(bindir / "sw_vers", "echo 15.5")
    executable(bindir / "sysctl", "echo 68719476736")
    for tool in ("uv", "gh", "brew"):
        executable(bindir / tool, 'echo "unexpected tool execution" >&2; exit 8')
    executable(bindir / "curl", 'if [ "${STUB_SERVER_DOWN:-}" = 1 ]; then exit 1; fi')
    executable(bindir / "ollama", "exit 7")
    executable(
        bindir / "git",
        """
echo "git $*" >> "$STUB_LOG"
shift 2
if [ "$1" = rev-parse ]; then echo fixture; exit 0; fi
if [ "$3" = --get ]; then
  if [ "${STUB_BAD_IDENTITY:-}" = 1 ]; then echo wrong
  elif [ "$4" = user.name ]; then echo larry.stallman
  else echo 62353121+azlarry@users.noreply.github.com; fi
fi
""",
    )
    log = tmp_path / "calls"
    env = {**os.environ, "PATH": str(bindir) + ":/usr/bin:/bin", "STUB_LOG": str(log)}

    def run(apply=True, **extra):
        return subprocess.run(
            [str(script)] + (["--apply"] if apply else []),
            cwd="/",
            env={**env, **extra},
            capture_output=True,
            text=True,
            timeout=10,
        )

    assert run(False).returncode == 0 and not log.exists()
    assert run(STUB_BAD_IDENTITY="1").returncode == 1
    assert "setup" not in log.read_text().splitlines()
    assert run(STUB_FAIL="setup").returncode == 9
    log.unlink()
    assert run(STUB_SERVER_DOWN="1").returncode == 1
    assert "agent_evals.dev_platform" not in log.read_text()
    result = run()
    assert result.returncode == 0, result.stderr
    assert "--memory-bytes 68719476736" in log.read_text()
    assert run(STUB_FAIL="validation").returncode == 9
