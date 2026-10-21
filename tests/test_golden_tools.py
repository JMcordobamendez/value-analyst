"""The golden tools must be safe to probe: --help prints usage and never touches the network."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run_tool(name, tmp_path, *args):
    # A fake HOME and no User-Agent: if the tool ran for real it would fail on the missing
    # User-Agent (and could never reach the network).
    env = {k: v for k, v in os.environ.items() if not k.startswith("VALOR_")}
    env["HOME"] = str(tmp_path)
    return subprocess.run([sys.executable, str(ROOT / "tools" / name), *args], cwd=tmp_path,
                          env=env, capture_output=True, text=True, timeout=60)


def test_verify_golden_sources_help_prints_usage_and_does_nothing_else(tmp_path):
    done = run_tool("verify_golden_sources.py", tmp_path, "--help")
    assert done.returncode == 0 and "usage" in done.stdout.lower()
    assert not (tmp_path / "tests").exists()


def test_capture_golden_help_prints_usage(tmp_path):
    done = run_tool("capture_golden.py", tmp_path, "--help")
    assert done.returncode == 0 and "usage" in done.stdout.lower()


def test_verify_golden_sources_rejects_unknown_arguments(tmp_path):
    done = run_tool("verify_golden_sources.py", tmp_path, "--bogus")
    assert done.returncode == 2 and "unrecognized" in done.stderr
