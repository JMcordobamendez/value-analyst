"""The paths an agent gives the MCP server (a note, a run file) are confined to the server's root: relative,
inside it once links are followed, with the suffix of their kind, and so is every file the command writes
beside the run."""

import hashlib
import shutil
from pathlib import Path

import pytest
from mcp import Client
from test_mcp_server import _call, _cli, anyio_backend, seen, world  # noqa: F401  (fixtures)

from valor.mcpserver import Refused, build_server, confined

pytestmark = pytest.mark.anyio
NOTE = "# Nota de prueba\n\n{{valor-table:summary_figures}}\n"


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
        assert code == 0 and printed.get("error") is None  # the twin works: so must the server
        assert not result.is_error and result.structured_content.get("error") is None
    assert (root / "notes" / "run.check.json").is_file()


@pytest.mark.parametrize("given", ["../fuera.md", "/tmp/fuera.md", "notes/../../fuera.md"])
async def test_a_path_outside_the_root_is_refused_and_the_command_never_runs(noted, seen, given):  # noqa: F811
    result = await _call(noted, "render_note", {"note": given, "run_file": "notes/run.json"})
    assert result.is_error and result.structured_content.get("error") == "path_outside_root"
    assert seen == []


@pytest.mark.parametrize("given", ["../fuera.json", "notes/../../fuera.json"])
async def test_report_tables_does_not_write_its_run_outside_the_root(noted, given, tmp_path):
    result = await _call(noted, "report_tables", {"company": "AAPL", "run_file": given})
    assert result.is_error and result.structured_content.get("error") == "path_outside_root"
    assert not (tmp_path / "fuera.json").exists() and not (tmp_path / "fuera.lock").exists()


@pytest.mark.parametrize("tool", ["render_note", "check_note"])
async def test_a_run_file_outside_the_root_is_refused_too(noted, tool, tmp_path):
    outside = tmp_path / "fuera.json"
    outside.write_text("{}", encoding="utf-8")
    result = await _call(noted, tool, {"note": "notes/nota.md", "run_file": "../fuera.json"})
    assert result.is_error and result.structured_content.get("error") == "path_outside_root"
    assert outside.read_text(encoding="utf-8") == "{}" and not (tmp_path / "fuera.check.json").exists()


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
    ("render_note", {"note": "notes/nota.MD", "run_file": "notes/run.json"}),
    ("report_tables", {"company": "AAPL", "run_file": "notes/run.JSON"}),
], ids=["render_note-note-not-md", "check_note-run-not-json", "report_tables-run-not-json",
        "render_note-note-upper-case", "report_tables-run-upper-case"])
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


def _beside_arguments(tool):
    return ({"note": "notes/nota.md", "run_file": "notes/run.json"} if tool == "check_note"
            else {"company": "AAPL", "run_file": "notes/run.json"})


BESIDE = [("check_note", "run.check.json"), ("report_tables", "run.lock")]
BESIDE_IDS = ["check_note-check.json", "report_tables-lock"]


@pytest.mark.parametrize(("tool", "beside"), BESIDE, ids=BESIDE_IDS)
async def test_a_file_written_beside_the_run_cannot_lead_out_of_the_root(noted, tmp_path, tool, beside):
    data, root = noted
    victim = tmp_path / "victim.txt"
    victim.write_text("untouched", encoding="utf-8")
    (root / "notes" / beside).symlink_to(victim)
    result = await _call(noted, tool, _beside_arguments(tool))
    assert result.is_error and result.structured_content.get("error") == "path_outside_root"
    assert victim.read_text(encoding="utf-8") == "untouched"


@pytest.mark.parametrize(("tool", "beside"), BESIDE, ids=BESIDE_IDS)
async def test_a_dangling_link_beside_the_run_does_not_create_a_file_outside_the_root(noted, tmp_path, tool,
                                                                                      beside):
    """`open(lock, "a")` and `os.replace` create the file a dangling link points at."""
    data, root = noted
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "notes" / beside).symlink_to(outside / "creado")
    result = await _call(noted, tool, _beside_arguments(tool))
    assert result.is_error and result.structured_content.get("error") == "path_outside_root"
    assert not any(outside.iterdir())


@pytest.mark.parametrize(("tool", "beside"), BESIDE, ids=BESIDE_IDS)
@pytest.mark.parametrize("inside", ["file", "dangling"])
async def test_a_link_beside_the_run_is_refused_even_when_it_stays_in_the_root(noted, tool, beside, inside):
    """Decision 2: `is_symlink` is its own test, not a consequence of leading out of the root."""
    data, root = noted
    other = root / "notes" / "otro.txt"
    if inside == "file":
        other.write_text("untouched", encoding="utf-8")
    (root / "notes" / beside).symlink_to(other)
    result = await _call(noted, tool, _beside_arguments(tool))
    assert result.is_error and result.structured_content.get("error") == "path_outside_root"
    assert (other.read_text(encoding="utf-8") == "untouched") if inside == "file" else not other.exists()


def test_a_check_json_linked_to_a_store_under_the_root_is_refused(tmp_path):
    """The case of the carried finding with the store *inside* the root (`build_server` refuses that root,
    so this is `confined` alone): only the link test refuses it, resolved it is inside."""
    root = tmp_path.resolve()
    (root / "data").mkdir()
    store = root / "data" / "valor.sqlite"
    store.write_bytes(b"SQLite format 3\x00 store")
    (root / "run.json").write_text("{}", encoding="utf-8")
    (root / "run.check.json").symlink_to(store)
    with pytest.raises(Refused) as refused:
        confined(root, "run.json", "run_file")
    assert refused.value.code == "path_outside_root" and store.read_bytes() == b"SQLite format 3\x00 store"


@pytest.fixture
def aliased(noted):
    """notes/alias.json and alias.md are links inside the root to notes/sub/real.json and real.md."""
    data, root = noted
    sub = root / "notes" / "sub"
    sub.mkdir()
    (root / "notes" / "run.json").rename(sub / "real.json")
    (root / "notes" / "nota.md").rename(sub / "real.md")
    (root / "notes" / "alias.json").symlink_to(sub / "real.json")
    (root / "notes" / "alias.md").symlink_to(sub / "real.md")
    return noted


async def test_the_command_gets_the_resolved_path_not_the_name_that_was_given(aliased, seen):  # noqa: F811
    data, root = aliased
    await _call(aliased, "render_note", {"note": "notes/alias.md", "run_file": "notes/alias.json"})
    real = root.resolve() / "notes" / "sub"
    assert seen == [["render-note", str(real / "real.md"), str(real / "real.json")]]


async def test_the_files_beside_the_run_are_those_of_the_resolved_run_not_the_given_name(aliased):
    """alias.check.json leads to the store: only a command given the resolved path stays clear of it."""
    data, root = aliased
    store = data / "valor.sqlite"
    before = hashlib.sha256(store.read_bytes()).hexdigest()
    (root / "notes" / "alias.check.json").symlink_to(store)
    arguments = {"note": "notes/alias.md", "run_file": "notes/alias.json"}
    assert not (await _call(aliased, "render_note", arguments)).is_error
    result = await _call(aliased, "check_note", arguments)
    assert not result.is_error
    assert hashlib.sha256(store.read_bytes()).hexdigest() == before
    assert (root / "notes" / "alias.check.json").is_symlink()
    assert (root / "notes" / "sub" / "real.check.json").is_file()


async def test_a_link_beside_the_resolved_run_is_refused_whatever_the_name_given(aliased):
    data, root = aliased
    store = data / "valor.sqlite"
    before = hashlib.sha256(store.read_bytes()).hexdigest()
    (root / "notes" / "sub" / "real.check.json").symlink_to(store)
    result = await _call(aliased, "check_note", {"note": "notes/alias.md", "run_file": "notes/alias.json"})
    assert result.is_error and result.structured_content.get("error") == "path_outside_root"
    assert hashlib.sha256(store.read_bytes()).hexdigest() == before


async def test_dot_dot_after_a_link_is_followed_as_the_system_does_not_as_text(noted, tmp_path):
    """x -> a/b: `x/../../y.json` is `a/../y.json`'s parent, read lexically it would be the root's parent."""
    data, root = noted
    (root / "a" / "b").mkdir(parents=True)
    (root / "x").symlink_to(root / "a" / "b")
    result = await _call(noted, "report_tables", {"company": "AAPL", "run_file": "x/../../y.json"})
    assert not result.is_error
    assert (root / "y.json").is_file() and not (tmp_path / "y.json").exists()
    assert not (tmp_path / "y.lock").exists()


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


@pytest.mark.parametrize(("tool", "arguments"), [
    ("render_note", {"note": "notes/\ud800.md", "run_file": "notes/run.json"}),
    ("render_note", {"note": "notes/nota.md", "run_file": "notes/\ud800.json"}),
    ("check_note", {"note": "notes/\ud800.md", "run_file": "notes/run.json"}),
    ("check_note", {"note": "notes/nota.md", "run_file": "notes/\ud800.json"}),
    ("report_tables", {"company": "AAPL", "run_file": "notes/\ud800.json"}),
], ids=["render_note-note", "render_note-run", "check_note-note", "check_note-run", "report_tables-run"])
async def test_a_path_that_cannot_be_encoded_is_a_usage_error_not_an_exception(noted, seen, tool, arguments):  # noqa: F811
    result = await _call(noted, tool, arguments)
    assert result.is_error and result.structured_content.get("error") == "usage" and seen == []


@pytest.mark.parametrize(("tool", "key", "given", "name"), [
    ("report_tables", "run_file", ".", "raiz.json"), ("report_tables", "run_file", "notes/..", "raiz.json"),
    ("render_note", "note", ".", "raiz.md"), ("check_note", "run_file", "./", "raiz.json"),
    ("report_tables", "run_file", ".", "raiz"), ("render_note", "note", "notes/../", "raiz"),
], ids=["report_tables-dot-suffixed-root", "report_tables-notes-dotdot-suffixed-root",
        "render_note-dot-suffixed-root", "check_note-dot-slash-suffixed-root",
        "report_tables-dot-plain-root", "render_note-dotdot-slash-plain-root"])
async def test_the_root_itself_is_not_a_note_nor_a_run(world, seen, tmp_path, tool, key, given, name):  # noqa: F811
    """A root whose own name carries the suffix would otherwise pass for a file, and any root is a
    directory: the answer is the same, not a mere wrong-suffix `usage`."""
    data, _ = world
    root = tmp_path / name
    (root / "notes").mkdir(parents=True)
    arguments = ({"company": "AAPL"} if tool == "report_tables" else {"note": "notes/nota.md",
                                                                      "run_file": "notes/run.json"})
    async with Client(build_server(root, env={"VALOR_DATA_DIR": str(data)})) as client:
        result = await client.call_tool(tool, {**arguments, key: given})
    assert result.is_error and result.structured_content.get("error") == "path_outside_root"
    assert seen == [] and not list(tmp_path.glob("raiz*lock"))


@pytest.mark.parametrize(("tool", "key", "name"), [
    ("render_note", "note", "notes/carpeta.md"), ("check_note", "run_file", "notes/carpeta.json"),
    ("report_tables", "run_file", "notes/carpeta.json"),
], ids=["render_note-note", "check_note-run", "report_tables-run"])
async def test_an_existing_path_that_is_not_a_regular_file_is_refused(noted, seen, tool, key, name):  # noqa: F811
    data, root = noted
    (root / name).mkdir()
    arguments = ({"company": "AAPL"} if tool == "report_tables" else {"note": "notes/nota.md",
                                                                      "run_file": "notes/run.json"})
    result = await _call(noted, tool, {**arguments, key: name})
    assert result.is_error and result.structured_content.get("error") == "path_outside_root" and seen == []


async def test_a_sibling_folder_whose_name_starts_with_the_roots_is_outside(noted, seen):  # noqa: F811
    data, root = noted
    sibling = root.parent / (root.name + "-otra")
    sibling.mkdir()
    (sibling / "x.md").write_text(NOTE, encoding="utf-8")
    result = await _call(noted, "render_note", {"note": f"../{sibling.name}/x.md",
                                                "run_file": "notes/run.json"})
    assert result.is_error and result.structured_content.get("error") == "path_outside_root" and seen == []
    assert (sibling / "x.md").read_text(encoding="utf-8") == NOTE


async def test_a_link_named_for_its_kind_whose_target_is_not_is_refused(noted, seen):  # noqa: F811
    """The suffix is the one of what the path resolves to, not of the name it was given."""
    data, root = noted
    (root / "notes" / "x.txt").write_text(NOTE, encoding="utf-8")
    (root / "notes" / "x.md").symlink_to(root / "notes" / "x.txt")
    result = await _call(noted, "render_note", {"note": "notes/x.md", "run_file": "notes/run.json"})
    assert result.structured_content.get("error") == "usage" and seen == []
    assert (root / "notes" / "x.txt").read_text(encoding="utf-8") == NOTE


@pytest.mark.parametrize("relation", ["same", "contains", "inside"])
def test_a_root_that_is_the_data_folder_or_holds_it_or_is_in_it_is_refused(tmp_path, relation):
    data = tmp_path / "base" / "data"
    data.mkdir(parents=True)
    (data / "sub").mkdir()
    root = {"same": data, "contains": tmp_path / "base", "inside": data / "sub"}[relation]
    with pytest.raises(Refused) as refused:
        build_server(root, env={"VALOR_DATA_DIR": str(data)})
    assert refused.value.code == "usage" and "data folder" in str(refused.value)


def test_a_root_that_reaches_the_data_folder_through_a_link_is_refused_too(tmp_path):
    (tmp_path / "real" / "data").mkdir(parents=True)
    (tmp_path / "enlace").symlink_to(tmp_path / "real" / "data", target_is_directory=True)
    (tmp_path / "otro").symlink_to(tmp_path / "real", target_is_directory=True)
    # the root through a link to the data folder; the data folder through a link to a folder in the root
    with pytest.raises(Refused):
        build_server(tmp_path / "enlace", env={"VALOR_DATA_DIR": str(tmp_path / "real" / "data")})
    with pytest.raises(Refused):
        build_server(tmp_path / "real", env={"VALOR_DATA_DIR": str(tmp_path / "otro" / "data")})


def test_a_sibling_of_the_data_folder_is_accepted(tmp_path):
    (tmp_path / "data").mkdir()
    for name in ("root", "data-otra"):
        (tmp_path / name).mkdir()
        assert build_server(Path(tmp_path / name), env={"VALOR_DATA_DIR": str(tmp_path / "data")})
