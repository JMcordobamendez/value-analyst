"""The server in a process of its own, over stdio, as Hermes will start it (phase 2)."""

import os
import shutil
import sys
import tomllib
from pathlib import Path

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from valor import mcpserver

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_the_server_answers_over_stdio_in_a_process_of_its_own(aapl_world, tmp_path):
    data, root, home = tmp_path / "data", tmp_path / "root", tmp_path / "home"
    shutil.copytree(aapl_world.data_dir, data)
    root.mkdir()
    home.mkdir()
    # PYTHONPATH: pytest's `pythonpath` does not reach a child, and the shared venv resolves valor to main
    args = ["-m", "valor.mcpserver", "--root", str(root)]
    params = StdioServerParameters(command=sys.executable, args=args,
                                   env={"HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config"),
                                        "VALOR_DATA_DIR": str(data), "PATH": os.environ.get("PATH", ""),
                                        "PYTHONPATH": str(ROOT / "src")})
    async with Client(params) as client:
        names = {t.name for t in (await client.list_tools()).tools}
        status = await client.call_tool("status", {})
    assert "fetch" not in names and "status" in names
    assert not status.is_error
    assert [c["ticker"] for c in status.structured_content["companies"]] == ["AAPL"]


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


def test_the_entry_point_is_declared():
    scripts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["scripts"]
    assert scripts["valor-mcp"] == "valor.mcpserver:main"


def test_the_decision_and_the_readme_name_every_tool():
    text = (ROOT / "docs/decisions/0012-mcp-server.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for name in (*mcpserver.READ_TOOLS, *mcpserver.FILE_TOOLS):
        assert f"`{name}`" in text, name
    assert "valor-mcp --root" in readme
