"""The server in a process of its own, over stdio, as Hermes will start it (phase 2)."""

import json
import os
import shutil
import subprocess
import sys
import threading
import tomllib
from pathlib import Path

import anyio
import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from valor import mcpserver

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def anyio_backend():
    return "asyncio"


def _env(home, data):
    """The child's environment: an isolated config and the tree under test (pytest's `pythonpath` does not
    reach a child, and the shared venv resolves valor to the main checkout)."""
    return {"HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config"), "VALOR_DATA_DIR": str(data),
            "PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT / "src")}


def _world(aapl_world, tmp_path):
    data, root, home = tmp_path / "data", tmp_path / "root", tmp_path / "home"
    shutil.copytree(aapl_world.data_dir, data)
    root.mkdir()
    home.mkdir()
    return data, root, home


@pytest.mark.anyio
async def test_the_server_answers_over_stdio_in_a_process_of_its_own(aapl_world, tmp_path):
    data, root, home = _world(aapl_world, tmp_path)
    args = ["-m", "valor.mcpserver", "--root", str(root)]
    params = StdioServerParameters(command=sys.executable, args=args, env=_env(home, data))
    with anyio.fail_after(30):
        async with Client(params) as client:
            names = {t.name for t in (await client.list_tools()).tools}
            status = await client.call_tool("status", {})
    assert "fetch" not in names and "status" in names
    assert not status.is_error
    assert [c["ticker"] for c in status.structured_content["companies"]] == ["AAPL"]


def test_every_stdout_line_of_the_child_is_json_rpc(aapl_world, tmp_path):
    """The client library drops a stray line silently, so the raw stdout of the child is read here."""
    data, root, home = _world(aapl_world, tmp_path)
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                    "clientInfo": {"name": "test", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "status", "arguments": {}}},
    ]
    child = subprocess.Popen([sys.executable, "-m", "valor.mcpserver", "--root", str(root)],
                             env=_env(home, data), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, text=True)
    watchdog = threading.Timer(30, child.kill)
    watchdog.start()
    lines = []
    try:
        child.stdin.write("".join(json.dumps(m) + "\n" for m in messages))
        child.stdin.flush()
        for line in child.stdout:  # up to the answer of the tool call; the child stays open meanwhile
            lines.append(line)
            if json.loads(line).get("id") == 3:
                break
        child.stdin.close()
        lines.extend(child.stdout.readlines())  # whatever else it printed until it exits
    finally:
        watchdog.cancel()
        child.kill()
        child.wait()
    assert len(lines) >= 3
    for line in lines:
        assert json.loads(line)["jsonrpc"] == "2.0", line


def test_a_startup_error_in_a_process_of_its_own_exits_1_with_an_empty_stdout(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    done = subprocess.run([sys.executable, "-m", "valor.mcpserver", "--root", str(tmp_path / "nope")],
                          env=_env(home, tmp_path / "data"), input="", capture_output=True, text=True,
                          timeout=30)
    assert done.returncode == 1 and done.stdout == ""
    assert "valor-mcp:" in done.stderr


def test_main_refuses_a_root_that_does_not_exist_on_stderr(tmp_path, capsys):
    assert mcpserver.main(["--root", str(tmp_path / "nope")]) == 1
    out, err = capsys.readouterr()
    assert out == "" and "root" in err


def test_main_refuses_a_root_that_overlaps_the_data_folder_on_stderr(tmp_path, monkeypatch, capsys):
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setenv("VALOR_DATA_DIR", str(data))
    assert mcpserver.main(["--root", str(data)]) == 1
    out, err = capsys.readouterr()
    assert out == "" and "root" in err and "data folder" in err


def test_a_missing_root_option_is_a_usage_error_with_exit_2(capsys):
    with pytest.raises(SystemExit) as stop:
        mcpserver.main([])
    assert stop.value.code == 2
    assert "--root" in capsys.readouterr().err


def test_main_refuses_an_empty_root_on_stderr(capsys):
    assert mcpserver.main(["--root", ""]) == 1
    out, err = capsys.readouterr()
    assert out == "" and "root" in err and "empty" in err


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads any folder")
def test_main_refuses_a_root_it_cannot_read_and_list_on_stderr(tmp_path, capsys):
    root = tmp_path / "root"
    root.mkdir()
    root.chmod(0)
    try:
        assert mcpserver.main(["--root", str(root)]) == 1
    finally:
        root.chmod(0o700)
    out, err = capsys.readouterr()
    assert out == "" and "root" in err and "read" in err


def test_a_bad_configuration_is_one_clean_line_on_stderr_and_not_a_root_error(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("VALOR_ALPHAVANTAGE_KEY", "bad key!")
    root = tmp_path / "root"
    root.mkdir()
    assert mcpserver.main(["--root", str(root)]) == 1
    out, err = capsys.readouterr()
    assert out == "" and len(err.strip().splitlines()) == 1
    assert err.startswith("valor-mcp: cannot start") and "root cannot be used" not in err


def test_the_entry_point_is_declared():
    scripts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["scripts"]
    assert scripts["valor-mcp"] == "valor.mcpserver:main"


def test_the_decision_and_the_engine_guide_name_every_tool_and_the_extra():
    text = (ROOT / "docs/decisions/0012-mcp-server.md").read_text(encoding="utf-8")
    readme = (ROOT / "docs/engine.md").read_text(encoding="utf-8")
    for name in (*mcpserver.READ_TOOLS, *mcpserver.FILE_TOOLS):
        assert f"`{name}`" in text, name
        assert f"`{name}`" in readme, name
    assert "valor-mcp --root" in readme and ".[mcp]" in readme
