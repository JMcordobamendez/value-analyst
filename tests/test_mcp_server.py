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
from valor import cli
from valor.cli import main
from valor.mcpserver import FILE_TOOLS, READ_TOOLS, build_server

pytestmark = pytest.mark.anyio
WRITES = {"fetch", "override", "pdf_import", "basis_reading", "share_count", "own_cash", "quote", "fx",
          "snapshot", "interrogation", "audit_copy", "pdf_fetch", "render_pdf"}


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
    assert result.is_error and result.structured_content.get("error") == "not_fetched"


@pytest.mark.parametrize("value", ["--table", "-h", "--copy", ""])
async def test_an_argument_that_looks_like_an_option_is_refused(world, value):
    result = await _call(world, "accounts", {"company": value})
    assert result.is_error and result.structured_content.get("error") == "usage"


async def test_a_negative_number_is_refused_by_the_server_not_read_as_an_option(world):
    result = await _call(world, "accounts", {"company": "AAPL", "years": -1})
    assert result.is_error and result.structured_content.get("error") == "usage"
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


@pytest.fixture
def seen(monkeypatch):
    calls = []
    monkeypatch.setattr(cli, "run_read_only", lambda argv, env: calls.append(list(argv)) or cli.Answer(0, {}))
    return calls


ROOT = "<root>"
REPORT_ALL_OPTIONS = (
    "report_tables",
    {"company": "AAPL", "peers": ["KO"], "years": 7, "fcf_window": 8, "lynch": "stalwart",
     "min_revenue_eur": "1000", "run_file": "r.json"},
    ["report-tables", "AAPL", "--years", "7", "--peers", "KO", "--fcf-window", "8", "--lynch", "stalwart",
     "--min-revenue-eur", "1000", "--run", f"{ROOT}/r.json"])
ARGV = [
    ("accounts", {"company": "AAPL", "years": 5}, ["accounts", "AAPL", "--years", "5"]),
    ("metrics",
     {"company": "AAPL", "years": 7, "fcf_window": 8, "lynch": "stalwart", "cost_of_capital": "0.09"},
     ["metrics", "AAPL", "--years", "7", "--fcf-window", "8", "--lynch", "stalwart",
      "--cost-of-capital", "0.09"]),
    ("graham", {"company": "AAPL", "min_revenue_eur": "1000"},
     ["graham", "AAPL", "--min-revenue-eur", "1000"]),
    ("compare", {"company": "AAPL", "peers": ["KO", "MSFT"]}, ["compare", "AAPL", "KO", "MSFT"]),
    # peers=None leaves the option out (a run keeps its own peers); peers=[] is "--peers" alone (drops them)
    ("report_tables", {"company": "AAPL"}, ["report-tables", "AAPL", "--years", "10"]),
    ("report_tables", {"company": "AAPL", "peers": []},
     ["report-tables", "AAPL", "--years", "10", "--peers"]),
    REPORT_ALL_OPTIONS,
    ("render_note", {"note": "n.md", "run_file": "r.json"},
     ["render-note", f"{ROOT}/n.md", f"{ROOT}/r.json"]),
    ("check_note", {"note": "n.md", "run_file": "r.json"},
     ["check-note", f"{ROOT}/n.md", f"{ROOT}/r.json"]),
]
ARGV_IDS = ["accounts-years", "metrics-all-options", "graham-min-revenue", "compare-two-peers",
            "report_tables-no-peers", "report_tables-empty-peers", "report_tables-all-options-and-run",
            "render_note", "check_note"]


@pytest.mark.parametrize(("tool", "arguments", "argv"), ARGV, ids=ARGV_IDS)
async def test_each_argument_reaches_its_option(world, seen, tool, arguments, argv):
    await _call(world, tool, arguments)
    # the paths reach the command resolved and absolute (``confined``): ROOT stands for the server's root
    assert seen == [[a.replace(ROOT, str(world[1].resolve())) for a in argv]]


VALID = {name: arguments for name, arguments, _ in ARGV}
VALID.update({"find": {"query": "AAPL"}, "gaps": {"company": "AAPL"}, "latest": {"company": "AAPL"},
              "report_tables": REPORT_ALL_OPTIONS[1]})
TEXT = [(tool, key) for tool, arguments in VALID.items() for key, value in arguments.items()
        if isinstance(value, str)]
LISTS = [(tool, key) for tool, arguments in VALID.items() for key, value in arguments.items()
         if isinstance(value, list)]
NUMBERS = [(tool, key) for tool, arguments in VALID.items() for key, value in arguments.items()
           if isinstance(value, int)]


@pytest.mark.parametrize("bad", ["-x", "a\x00b", ""])
@pytest.mark.parametrize(("tool", "key"), TEXT)
async def test_a_bad_value_is_refused_before_anything_runs(world, seen, tool, key, bad):
    result = await _call(world, tool, {**VALID[tool], key: bad})
    assert result.structured_content.get("error") == "usage" and seen == []


@pytest.mark.parametrize(("tool", "key"), LISTS)
async def test_a_list_element_that_looks_like_an_option_is_refused(world, seen, tool, key):
    # report_tables: a "--run" slipped in as a peer would write a file outside the root
    result = await _call(world, tool, {**VALID[tool], key: ["KO", "-x"]})
    assert result.structured_content.get("error") == "usage" and seen == []


@pytest.mark.parametrize(("tool", "key"), NUMBERS)
async def test_a_negative_number_is_refused_before_anything_runs(world, seen, tool, key):
    result = await _call(world, tool, {**VALID[tool], key: -8})
    assert result.structured_content.get("error") == "usage" and seen == []


@pytest.mark.parametrize("code", [cli.EXIT_AMBIGUOUS, cli.EXIT_OUT_OF_SCOPE])
async def test_every_non_zero_exit_code_is_an_error(world, monkeypatch, code):
    monkeypatch.setattr(cli, "run_read_only", lambda argv, env: cli.Answer(code, {"error": "x"}))
    assert (await _call(world, "accounts", {"company": "Apple"})).is_error


async def test_without_env_the_server_reads_the_process_environment(world, monkeypatch):
    data, root = world
    monkeypatch.setenv("VALOR_DATA_DIR", str(data))
    async with Client(build_server(root)) as client:
        result = await client.call_tool("status", {})
    assert not result.is_error and result.structured_content["companies"]


@pytest.mark.parametrize("make", ["missing", "file"])
def test_a_root_that_is_not_a_folder_is_refused(tmp_path, make):
    root = tmp_path / "root"
    if make == "file":
        root.write_text("x")
    with pytest.raises((FileNotFoundError, NotADirectoryError)):
        build_server(root, env={})


def _same_folder(payload, twin, root):
    return json.loads(json.dumps(payload).replace(str(twin), str(root)))


async def test_render_note_and_check_note_do_what_their_commands_do(world, aapl_world, tmp_path):
    """On a temp copy of the root; the server is given paths relative to its root, the command the same
    files in the twin."""
    data, root = world
    twin = tmp_path / "twin"
    for folder in (root, twin):
        (folder / "notes").mkdir(parents=True, exist_ok=True)
        shutil.copy(aapl_world.run_path, folder / "notes" / "run.json")
        (folder / "notes" / "nota.md").write_text("# Nota\n\nSin cifras del motor.\n", encoding="utf-8")

    def paths(folder):
        return str(folder / "notes" / "nota.md"), str(folder / "notes" / "run.json")

    relative = {"note": "notes/nota.md", "run_file": "notes/run.json"}
    rendered = await _call(world, "render_note", relative)
    code, printed = _cli(data, "render-note", *paths(twin))
    assert rendered.is_error is (code != 0)
    assert rendered.structured_content == _same_folder(printed, twin, root)
    assert (root / "notes" / "nota.md").read_text() == (twin / "notes" / "nota.md").read_text()

    checked = await _call(world, "check_note", relative)
    code, printed = _cli(data, "check-note", *paths(twin))
    assert checked.is_error is (code != 0)
    assert checked.structured_content == _same_folder(printed, twin, root)
    assert (root / "notes" / "run.check.json").is_file() == (twin / "notes" / "run.check.json").is_file()
