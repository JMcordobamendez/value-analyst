"""The paths an agent gives the MCP server (a note, a run file) are confined to the server's root: relative,
inside it once links are followed, with the suffix of their kind, and so is every file the command writes
beside the run."""

import hashlib
import shutil

import pytest
from test_mcp_server import _call, _cli, anyio_backend, seen, world  # noqa: F401  (fixtures)

pytestmark = pytest.mark.anyio
NOTE = "# Nota de prueba\n\nSin cifras del motor.\n"


@pytest.fixture
def noted(world, aapl_world):  # noqa: F811
    data, root = world
    shutil.copy(aapl_world.run_path, root / "notes" / "run.json")
    (root / "notes" / "nota.md").write_text(NOTE, encoding="utf-8")
    return world


async def test_render_and_check_note_work_on_paths_inside_the_root(noted, tmp_path):
    data, root = noted
    twin = tmp_path / "twin"
    shutil.copytree(root, twin)
    for tool, command in (("render_note", "render-note"), ("check_note", "check-note")):
        result = await _call(noted, tool, {"note": "notes/nota.md", "run_file": "notes/run.json"})
        code, printed = _cli(data, command, str(twin / "notes/nota.md"), str(twin / "notes/run.json"))
        assert result.is_error is (code != 0)
        assert result.structured_content.get("error") == printed.get("error")
    assert (root / "notes" / "run.check.json").is_file()


@pytest.mark.parametrize("given", ["../fuera.md", "/tmp/fuera.md", "notes/../../fuera.md"])
async def test_a_path_outside_the_root_is_refused_and_nothing_is_written_there(noted, given, tmp_path):
    result = await _call(noted, "render_note", {"note": given, "run_file": "notes/run.json"})
    assert result.is_error and result.structured_content.get("error") == "path_outside_root"
    assert not (tmp_path / "fuera.md").exists()


@pytest.mark.parametrize("tool", ["render_note", "check_note"])
async def test_a_run_file_outside_the_root_is_refused_too(noted, tool, tmp_path):
    outside = tmp_path / "fuera.json"
    outside.write_text("{}", encoding="utf-8")
    result = await _call(noted, tool, {"note": "notes/nota.md", "run_file": "../fuera.json"})
    assert result.is_error and result.structured_content.get("error") == "path_outside_root"
    assert outside.read_text(encoding="utf-8") == "{}"


async def test_an_absolute_path_inside_the_root_is_refused_as_well(noted):
    data, root = noted
    result = await _call(noted, "render_note", {"note": str(root / "notes" / "nota.md"),
                                                "run_file": "notes/run.json"})
    assert result.is_error and result.structured_content.get("error") == "path_outside_root"


async def test_a_symbolic_link_that_leads_out_of_the_root_is_refused(noted, tmp_path):
    data, root = noted
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "salida").symlink_to(outside, target_is_directory=True)
    result = await _call(noted, "report_tables", {"company": "AAPL", "run_file": "salida/run.json"})
    assert result.structured_content.get("error") == "path_outside_root" and not any(outside.iterdir())


async def test_a_note_that_is_a_link_out_of_the_root_is_refused(noted, tmp_path):
    data, root = noted
    victim = tmp_path / "victim.md"
    victim.write_text("untouched", encoding="utf-8")
    (root / "notes" / "enlace.md").symlink_to(victim)
    result = await _call(noted, "render_note", {"note": "notes/enlace.md", "run_file": "notes/run.json"})
    assert result.structured_content.get("error") == "path_outside_root"
    assert victim.read_text(encoding="utf-8") == "untouched"


@pytest.mark.parametrize(("tool", "arguments"), [
    ("render_note", {"note": "notes/nota.json", "run_file": "notes/run.json"}),
    ("check_note", {"note": "notes/nota.md", "run_file": "notes/run.md"}),
    ("report_tables", {"company": "AAPL", "run_file": "notes/run.md"}),
], ids=["render_note-note-not-md", "check_note-run-not-json", "report_tables-run-not-json"])
async def test_a_path_with_the_wrong_suffix_is_refused(noted, tool, arguments):
    result = await _call(noted, tool, arguments)
    assert result.structured_content.get("error") == "usage"


@pytest.mark.parametrize(("tool", "key"), [("render_note", "note"), ("check_note", "run_file"),
                                           ("report_tables", "run_file")])
async def test_an_option_that_only_looks_like_one_before_resolving_is_refused(noted, seen, tool, key):  # noqa: F811
    """`-n.md` has the right suffix: once resolved to an absolute path it no longer begins with '-'."""
    base = {"render_note": {"note": "n.md", "run_file": "r.json"},
            "check_note": {"note": "n.md", "run_file": "r.json"},
            "report_tables": {"company": "AAPL", "run_file": "r.json"}}[tool]
    bad = "-n.md" if key == "note" else "-r.json"
    result = await _call(noted, tool, {**base, key: bad})
    assert result.structured_content.get("error") == "usage" and seen == []


@pytest.mark.parametrize(("tool", "beside"),
                         [("check_note", "run.check.json"), ("report_tables", "run.lock")])
async def test_a_file_written_beside_the_run_cannot_lead_out_of_the_root(noted, tmp_path, tool, beside):
    data, root = noted
    victim = tmp_path / "victim.txt"
    victim.write_text("untouched", encoding="utf-8")
    (root / "notes" / beside).symlink_to(victim)
    arguments = ({"note": "notes/nota.md", "run_file": "notes/run.json"} if tool == "check_note"
                 else {"company": "AAPL", "run_file": "notes/run.json"})
    result = await _call(noted, tool, arguments)
    assert result.is_error and result.structured_content.get("error") == "path_outside_root"
    assert victim.read_text(encoding="utf-8") == "untouched"


async def test_a_check_json_linked_to_the_store_does_not_overwrite_the_store(noted):
    """The carried case of Task 2: `check-note` writes `<run>.check.json` following a link, and a link to
    the store would have replaced the database by the check JSON, through the read-only surface."""
    data, root = noted
    store = data / "valor.sqlite"
    before = hashlib.sha256(store.read_bytes()).hexdigest()
    (root / "notes" / "run.check.json").symlink_to(store)
    result = await _call(noted, "check_note", {"note": "notes/nota.md", "run_file": "notes/run.json"})
    assert result.is_error and result.structured_content.get("error") == "path_outside_root"
    assert hashlib.sha256(store.read_bytes()).hexdigest() == before
    assert (root / "notes" / "run.check.json").is_symlink()  # the server did not follow it, nor replace it


async def test_report_tables_writes_its_run_only_inside_the_root(noted):
    data, root = noted
    result = await _call(noted, "report_tables", {"company": "AAPL", "run_file": "notes/nuevo.json"})
    assert not result.is_error and (root / "notes" / "nuevo.json").is_file()
    assert result.structured_content["run"] == str((root / "notes" / "nuevo.json").resolve())


async def test_report_tables_without_a_run_file_writes_nothing(noted):
    data, root = noted
    before = sorted(p.name for p in root.rglob("*"))
    await _call(noted, "report_tables", {"company": "AAPL"})
    assert sorted(p.name for p in root.rglob("*")) == before
