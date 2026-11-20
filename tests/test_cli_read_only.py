"""The command line as a read-only library: what the MCP server calls."""

import argparse
import hashlib
import io
import json
import os
import shutil
import sqlite3
from contextlib import redirect_stdout

import pytest
from run_support import NOW

import valor.quote as market
import valor.store as store_module
from valor import cli
from valor.cli import READ_ONLY_COMMANDS, build_parser, main, run_read_only
from valor.config import Config


@pytest.fixture
def data(aapl_world, tmp_path, monkeypatch):
    folder = tmp_path / "data"
    shutil.copytree(aapl_world.data_dir, folder)
    monkeypatch.setattr(market, "now", lambda: NOW)
    return folder


def _env(folder):
    return {"VALOR_DATA_DIR": str(folder)}


def _cli(folder, *argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(list(argv), env={**_env(folder), "VALOR_OFFLINE": "1"})
    return code, json.loads(out.getvalue())


def _folder_sha(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


def _commands():
    sub = next(a for a in build_parser()._actions if isinstance(a, argparse._SubParsersAction))
    return set(sub.choices)


def test_the_read_only_commands_exist_and_none_of_them_writes_the_store():
    assert set(READ_ONLY_COMMANDS) <= _commands()
    assert not {"fetch", "override", "pdf-import", "basis-reading", "quote", "fx", "snapshot",
                "interrogation"} & set(READ_ONLY_COMMANDS)


@pytest.mark.parametrize("argv", [["status"], ["accounts", "AAPL"], ["gaps", "AAPL"],
                                  ["metrics", "AAPL"], ["latest", "AAPL"], ["graham", "AAPL"],
                                  ["report-tables", "AAPL"]])
def test_a_read_only_call_answers_what_the_command_line_prints(data, argv):
    code, printed = _cli(data, *argv)
    answer = run_read_only(argv, _env(data))
    assert (answer.exit_code, answer.payload) == (code, printed)


def test_every_write_command_is_refused_and_the_store_is_untouched(data):
    before = _folder_sha(data)
    for name in sorted(_commands() - set(READ_ONLY_COMMANDS)):
        answer = run_read_only([name, "AAPL"], _env(data))
        assert answer.exit_code == cli.EXIT_ERROR and answer.payload["error"] == "not_read_only", name
    assert _folder_sha(data) == before


def test_an_unknown_command_is_refused_before_the_command_line_parses_it(data):
    answer = run_read_only(["no-such-command"], _env(data))  # without the first layer: argparse's usage
    assert answer.payload["error"] == "not_read_only"


def test_main_in_read_only_mode_refuses_a_write_command_even_if_asked_directly(data, capsys):
    code = main(["override", "AAPL", "us-gaap:Revenues", "revenue", "--reason", "x"],
                env={**_env(data), "VALOR_OFFLINE": "1"}, read_only=True)
    assert code == cli.EXIT_ERROR and json.loads(capsys.readouterr().out)["error"] == "not_read_only"


@pytest.mark.parametrize("arg", ["--table", "--tab", "--t", "--help", "--he", "--h", "-h", "-hx",
                                 "--copy=/tmp/x", "--cop", "--c"])
def test_an_option_that_prints_text_reads_another_store_or_exits_is_refused_also_abbreviated(data, arg):
    answer = run_read_only(["accounts", "AAPL", arg], _env(data))
    assert answer.exit_code == cli.EXIT_ERROR and answer.payload["error"] == "not_read_only"


def test_a_number_or_an_allowed_option_is_not_taken_for_a_forbidden_one():
    from valor.cli import _forbidden
    assert not any(_forbidden(a) for a in ("AAPL", "-1", "--years", "--peers", "--run", "--"))


def test_the_copy_option_is_refused(data):
    answer = run_read_only(["--copy", str(data), "status"], _env(data))
    assert answer.payload["error"] == "not_read_only"


def test_a_read_only_call_prints_nothing(data, capsys):
    run_read_only(["metrics", "AAPL"], _env(data))
    run_read_only(["accounts", "NOPE"], _env(data))
    assert capsys.readouterr().out == ""


def test_a_read_only_call_never_touches_the_network_even_if_the_environment_says_online(data):
    # No patch of our own: the guard of tests/conftest.py fails the test with pytest.fail, a BaseException
    # that the `except Exception` of main cannot swallow. Online, `find <LEI>` would ask GLEIF.
    lei = "213800RQNIQT48SEEO85"  # not in the frozen Apple cache
    answer = run_read_only(["find", lei], {**_env(data), "VALOR_OFFLINE": "0"})
    assert (answer.exit_code, answer.payload) == _cli(data, "find", lei)  # exactly the offline answer


def test_a_missing_store_is_an_error_and_is_not_created(tmp_path):
    answer = run_read_only(["status"], _env(tmp_path / "empty"))
    assert answer.payload["error"] == "store" and not (tmp_path / "empty").exists()


def test_an_error_of_a_command_is_its_own_code(data):
    answer = run_read_only(["accounts", "NOPE"], _env(data))
    assert answer.exit_code == cli.EXIT_ERROR and answer.payload["error"] == "not_fetched"


def _store_file(tmp_path, name):
    folder = tmp_path / name
    db = Config(data_dir=folder).db_path
    db.parent.mkdir(parents=True)
    return folder, db


def test_a_store_file_that_sqlite_cannot_read_is_a_store_error_not_a_traceback(tmp_path):
    folder, db = _store_file(tmp_path, "junk")
    db.write_bytes(b"this is not a sqlite database at all" * 100)
    answer = run_read_only(["status"], {"VALOR_DATA_DIR": str(folder)})
    assert answer.exit_code == cli.EXIT_ERROR and answer.payload["error"] == "store"


def test_an_open_that_sqlite_refuses_is_a_store_error_not_a_traceback(data, monkeypatch):
    # a lock, a hot journal or an unreadable file all fail here; made by hand so that it holds as root too
    def refuse(*args, **kwargs):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(store_module.sqlite3, "connect", refuse)
    answer = run_read_only(["status"], _env(data))
    assert answer.exit_code == cli.EXIT_ERROR and answer.payload["error"] == "store"


def test_a_store_file_that_cannot_be_opened_is_a_store_error_not_a_traceback(tmp_path):
    folder, db = _store_file(tmp_path, "unreadable")
    db.write_bytes(b"x")
    db.chmod(0)
    try:
        if os.access(db, os.R_OK):
            pytest.skip("the file is readable anyway (running as root)")
        answer = run_read_only(["status"], {"VALOR_DATA_DIR": str(folder)})
    finally:
        db.chmod(0o600)
    assert answer.exit_code == cli.EXIT_ERROR and answer.payload["error"] == "store"


@pytest.mark.parametrize("times", [0, 2])
def test_a_command_that_answers_twice_or_never_is_an_internal_error(data, monkeypatch, times):
    monkeypatch.setattr(cli, "cmd_status", lambda ctx, args: [cli._emit({"i": i}) for i in range(times)])
    answer = run_read_only(["status"], _env(data))
    assert (answer.exit_code, answer.payload["error"]) == (cli.EXIT_ERROR, cli.INTERNAL)


@pytest.mark.parametrize("argv", [["--copy", "/nowhere", "status"], ["accounts", "AAPL", "--table"]])
def test_the_second_layer_refuses_a_copy_and_a_table_on_its_own(data, capsys, argv):
    # main directly, past the first layer of run_read_only
    code = main(argv, env={**_env(data), "VALOR_OFFLINE": "1"}, read_only=True)
    assert code == cli.EXIT_ERROR and json.loads(capsys.readouterr().out)["error"] == "not_read_only"


def test_the_collector_is_restored_after_a_call_and_after_an_exception(data, monkeypatch):
    run_read_only(["status"], _env(data))
    assert cli._EMITTED.get() is None

    def boom(ctx, args):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "cmd_status", boom)
    with pytest.raises(KeyboardInterrupt):
        run_read_only(["status"], _env(data))
    assert cli._EMITTED.get() is None
