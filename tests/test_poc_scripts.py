import json
import os
import shutil
import subprocess
import sys

from agent_evals.paths import ROOT


def test_poc_clean_clone_handoff_and_failure_paths(tmp_path):
    checkout = tmp_path / "source with spaces"
    scripts = checkout / "scripts"
    scripts.mkdir(parents=True)
    script = scripts / "poc.sh"
    shutil.copy2(ROOT / "scripts/poc.sh", script)
    template = tmp_path / "template/scripts"
    template.mkdir(parents=True)
    for name in ("setup", "poc-metadata", "experiments"):
        path = template / (name + ".sh")
        path.write_text(
            "#!/bin/bash\necho " + name + ' >> "$STUB_LOG"\n'
            'if [ "${STUB_FAIL:-}" = "' + name + '" ]; then exit 9; fi\n'
            'printf "%s\\n" "$@"\n'
        )
        path.chmod(0o755)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    git = bindir / "git"
    git.write_text("""#!/bin/bash
echo "git $*" >> "$STUB_LOG"
if [ "$1" = clone ]; then
  mkdir -p "$5/.git" "$5/scripts"
  cp "$STUB_TEMPLATE/"*.sh "$5/scripts/"
  exit 0
fi
DIR="$2"
shift 2
case "$1" in
  branch) echo fix/3-poc-acceptance ;;
  diff) exit 0 ;;
  status)
    if [ "${STUB_DIRTY:-}" = 1 ]; then echo ' M keep.txt'; fi ;;
  remote) echo https://github.com/azlarry/nfl_agent_evals.git ;;
  config)
    if [ "$3" = --get ]; then
      if [ "${STUB_BAD_IDENTITY:-}" = 1 ]; then echo wrong
      elif [ "$4" = user.name ]; then echo larry.stallman
      else echo 62353121+azlarry@users.noreply.github.com; fi
    fi ;;
  rev-parse)
    if [ "$2" = 'HEAD^{tree}' ]; then echo tree
    elif [ "${STUB_WRONG_SHA:-}" = 1 ] && [[ "$DIR" = *checkouts* ]]; then
      echo wrong
    else echo fixture-sha; fi ;;
esac
""")
    git.chmod(0o755)
    log = tmp_path / "calls"
    env = {
        **os.environ,
        "PATH": str(bindir) + ":/usr/bin:/bin",
        "STUB_LOG": str(log),
        "STUB_TEMPLATE": str(template),
    }

    def invoke(*args, **extra):
        return subprocess.run(
            [str(script), *args],
            cwd="/",
            env={**env, **extra},
            text=True,
            capture_output=True,
        )

    assert invoke().returncode == 0 and not log.exists()
    assert invoke("--apply", STUB_DIRTY="1").returncode == 1
    assert "git clone" not in log.read_text()
    log.unlink()
    assert invoke("--apply", STUB_WRONG_SHA="1").returncode != 0
    assert "setup\n" not in log.read_text()
    log.unlink()
    assert invoke("--apply", STUB_BAD_IDENTITY="1").returncode != 0
    assert "setup\n" not in log.read_text()
    log.unlink()
    assert invoke("--apply", STUB_FAIL="setup").returncode == 9
    assert "experiments\n" not in log.read_text()
    log.unlink()
    result = invoke("--apply", STUB_FAIL="poc-metadata")
    assert result.returncode == 0 and "presentation remains pending" in result.stdout
    assert "experiments\n" in log.read_text()
    pointer = checkout / "reports/local/poc/checkout.txt"
    assert pointer.exists() and pointer.read_text().strip().endswith("fixture-sha")
    log.unlink()
    result = invoke("--apply", "--retry")
    assert result.returncode == 0 and "--retry" in result.stdout
    assert "git clone" not in log.read_text()


def test_metadata_is_backed_up_verified_and_pin_is_not_assumed(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    script = scripts / "poc-metadata.sh"
    shutil.copy2(ROOT / "scripts/poc-metadata.sh", script)
    py = tmp_path / ".venv/bin/python"
    py.parent.mkdir(parents=True)
    py.symlink_to(sys.executable)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    gh = bindir / "gh"
    gh.write_text("""#!/bin/bash
echo "$1 $2" >> "$STUB_LOG"
if [ "${STUB_FAIL:-}" = "$1-$2" ]; then exit 9; fi
if [ "$1 $2" = 'api user' ]; then echo "${STUB_LOGIN:-azlarry}"; fi
if [ "$1 $2" = 'repo view' ]; then
  if [[ "$*" = *--jq* ]]; then echo 'Existing owner description'
  else echo '{"description":"Existing owner description",
"repositoryTopics":[{"name":"ai-agents"},{"name":"evaluations"},
{"name":"mcp"},{"name":"ollama"},{"name":"sqlite"},{"name":"nfl"},
{"name":"python"}]}'; fi
fi
if [ "$1 $2" = 'api graphql' ]; then
  if [ "${STUB_PIN:-}" = 1 ]; then
    echo '{"data":{"user":{"pinnedItems":{"nodes":[
{"nameWithOwner":"azlarry/nfl_agent_evals"}]}}}}'
  else echo '{"data":{"user":{"pinnedItems":{"nodes":[]}}}}'; fi
fi
""")
    gh.chmod(0o755)
    log = tmp_path / "calls"
    env = {**os.environ, "PATH": str(bindir) + ":/usr/bin:/bin", "STUB_LOG": str(log)}

    def invoke(apply=True, **extra):
        return subprocess.run(
            [str(script)] + (["--apply"] if apply else []),
            cwd="/",
            env={**env, **extra},
            text=True,
            capture_output=True,
        )

    assert invoke(False).returncode == 0 and not log.exists()
    assert invoke(STUB_LOGIN="wrong-account").returncode != 0
    assert "repo edit" not in log.read_text()
    assert invoke(STUB_FAIL="repo-edit").returncode == 9
    out = tmp_path / "reports/local/poc"
    assert list(out.glob("metadata-before.*"))
    result = invoke()
    assert result.returncode == 0, result.stderr
    assert not json.loads((out / "presentation.json").read_text())[
        "profile_pin_verified"
    ]
    assert invoke(STUB_PIN="1").returncode == 0
    assert json.loads((out / "presentation.json").read_text())["profile_pin_verified"]
    assert (out / "presentation.json.bak").exists()
