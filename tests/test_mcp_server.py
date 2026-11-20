"""The read-only MCP server, in process: its tools are the read commands, answer what they print and
never change the store."""

import hashlib
import io
import json
import shutil
from contextlib import redirect_stdout

import pytest
from mcp import Client
from run_support import NOW

import valor.quote as market
from valor.cli import main
from valor.mcpserver import FILE_TOOLS, READ_TOOLS, build_server

pytestmark = pytest.mark.anyio
WRITES = {"fetch", "override", "pdf_import", "basis_reading", "share_count", "quote", "fx", "snapshot",
          "interrogation", "audit_copy", "pdf_fetch", "render_pdf"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def world(aapl_world, tmp_path, monkeypatch):
    data, root = tmp_path / "data", tmp_path / "root"
    shutil.copytree(aapl_world.data_dir, data)
    (root / "notes").mkdir(parents=True)
    monkeypatch.setattr(market, "now", lambda: NOW)
    return data, root


def _server(world):
    data, root = world
    return build_server(root, env={"VALOR_DATA_DIR": str(data)})


async def _call(world, name, arguments=None):
    async with Client(_server(world)) as client:
        return await client.call_tool(name, arguments or {})


def _cli(data, *argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(list(argv), env={"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"})
    return code, json.loads(out.getvalue())


def _folder_sha(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


async def test_the_tools_are_the_read_operations_of_the_spec_and_no_write_one(world):
    async with Client(_server(world)) as client:
        names = {t.name for t in (await client.list_tools()).tools}
    assert names == {"status", "find", "accounts", "gaps", "metrics", "latest", "graham", "compare",
                     "report_tables", "render_note", "check_note"}
    assert not names & WRITES


async def test_every_tool_says_whether_it_writes_files_and_none_is_open_world(world):
    async with Client(_server(world)) as client:
        tools = {t.name: t.annotations for t in (await client.list_tools()).tools}
    for name, notes in tools.items():
        assert notes.open_world_hint is False and notes.destructive_hint is False, name
        assert notes.read_only_hint is (name not in FILE_TOOLS), name
    assert set(READ_TOOLS) | set(FILE_TOOLS) == set(tools)


CASES = [
    ("status", {}, ["status"]),
    ("find", {"query": "AAPL"}, ["find", "AAPL"]),
    ("accounts", {"company": "AAPL", "years": 5}, ["accounts", "AAPL", "--years", "5"]),
    ("gaps", {"company": "AAPL"}, ["gaps", "AAPL"]),
    ("metrics", {"company": "AAPL"}, ["metrics", "AAPL", "--years", "10"]),
    ("latest", {"company": "AAPL"}, ["latest", "AAPL"]),
    ("graham", {"company": "AAPL"}, ["graham", "AAPL"]),
    ("compare", {"company": "AAPL", "peers": ["KO"]}, ["compare", "AAPL", "KO"]),
    ("report_tables", {"company": "AAPL"}, ["report-tables", "AAPL", "--years", "10"]),
]


@pytest.mark.parametrize(("tool", "arguments", "argv"), CASES, ids=[c[0] for c in CASES])
async def test_each_tool_answers_what_its_command_prints(world, tool, arguments, argv):
    code, printed = _cli(world[0], *argv)
    result = await _call(world, tool, arguments)
    assert result.is_error is (code != 0)
    assert result.structured_content == printed
    assert json.loads(result.content[0].text) == printed


@pytest.mark.parametrize(("tool", "arguments", "argv"), CASES, ids=[c[0] for c in CASES])
async def test_a_tool_leaves_the_data_folder_byte_for_byte(world, tool, arguments, argv):
    before = _folder_sha(world[0])
    await _call(world, tool, arguments)
    assert _folder_sha(world[0]) == before


async def test_a_company_not_fetched_is_an_error_with_the_commands_code(world):
    result = await _call(world, "accounts", {"company": "MSFT"})
    assert result.is_error and result.structured_content["error"] == "not_fetched"


@pytest.mark.parametrize("value", ["--table", "-h", "--copy", ""])
async def test_an_argument_that_looks_like_an_option_is_refused(world, value):
    result = await _call(world, "accounts", {"company": value})
    assert result.is_error and result.structured_content["error"] == "usage"


async def test_a_negative_number_is_refused_by_the_server_not_read_as_an_option(world):
    result = await _call(world, "accounts", {"company": "AAPL", "years": -1})
    assert result.is_error and result.structured_content["error"] == "usage"
    assert "begin with '-'" in result.structured_content["message"]  # the server's refusal, not argparse's


async def test_an_unknown_tool_and_a_wrong_type_are_errors(world):
    assert (await _call(world, "fetch", {"company": "AAPL"})).is_error
    assert (await _call(world, "accounts", {"company": "AAPL", "years": "ten"})).is_error


async def test_report_tables_takes_its_peers_as_the_command_does(world):
    without = await _call(world, "report_tables", {"company": "AAPL", "peers": []})
    assert without.structured_content == _cli(world[0], "report-tables", "AAPL", "--years", "10",
                                              "--peers")[1]


async def test_no_tool_prints_on_stdout(world, capsys):
    for tool, arguments, _ in CASES:
        await _call(world, tool, arguments)
    assert capsys.readouterr().out == ""
