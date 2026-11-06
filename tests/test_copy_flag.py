"""``valor --copy <audit copy> <command>``: the auditors' way to the read-only commands. The headless session
only allows commands that start with ``valor``, so the copy is a global option, not an environment prefix."""

import json
import re
from pathlib import Path

import pytest
from test_audit_copy import checked_note, copy

import valor.config as config_module
from valor.cli import main

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def audit_folder(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    out = tmp_path / "copy"
    code, made = copy(note, run, out, capsys, "--store", str(aapl_world.data_dir / "valor.sqlite"))
    assert code == 0
    return out, made, note, run


def run_main(capsys, *argv, env=None):
    code = main(list(argv), env={} if env is None else env)
    return code, json.loads(capsys.readouterr().out)


def test_the_copy_option_reads_the_store_of_the_copy(audit_folder, capsys, tmp_path, monkeypatch):
    out, *_ = audit_folder
    monkeypatch.setenv("HOME", str(tmp_path / "nohome"))
    code, answer = run_main(capsys, "--copy", str(out), "gaps", "AAPL")
    assert code == 0 and answer["company"] == "Apple Inc."


def test_the_copy_option_is_offline_and_never_reads_the_configuration(audit_folder, capsys, monkeypatch):
    out, *_ = audit_folder
    seen = {}
    monkeypatch.setattr(config_module, "default_config_file",
                        lambda: pytest.fail("the configuration file was looked for"))
    import valor.cli as cli

    monkeypatch.setattr(cli, "load_config", lambda *a, **k: pytest.fail("the configuration was loaded"))
    real = cli.build_context

    def spy(config, sec):
        seen["config"] = config
        return real(config, sec=sec)

    monkeypatch.setattr(cli, "build_context", spy)
    code, _ = run_main(capsys, "--copy", str(out), "gaps", "AAPL")
    assert code == 0
    assert seen["config"].offline is True and seen["config"].data_dir == out / "data"
    assert seen["config"].sec_user_agent is None and seen["config"].alpha_vantage_key is None


def test_a_folder_that_is_not_an_audit_copy_is_refused(tmp_path, capsys):
    (tmp_path / "plain").mkdir()
    code, answer = run_main(capsys, "--copy", str(tmp_path / "plain"), "gaps", "AAPL")
    assert code == 1 and answer["error"] == "copy_option_not_copy"
    (tmp_path / "plain" / "MANIFEST.json").write_text(json.dumps({"format": "other/1"}), encoding="utf-8")
    assert run_main(capsys, "--copy", str(tmp_path / "plain"), "gaps", "AAPL")[1]["error"] == \
        "copy_option_not_copy"
    code, answer = run_main(capsys, "--copy", str(tmp_path / "missing"), "status")
    assert code == 1 and answer["error"] == "copy_option_not_copy"
    assert not (tmp_path / "plain" / "data").exists() and not (tmp_path / "missing").exists()


def test_the_copy_of_a_judge_has_no_store_and_is_refused_without_writing_in_it(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    judge = tmp_path / "judge"
    assert copy(note, run, judge, capsys)[0] == 0
    code, answer = run_main(capsys, "--copy", str(judge), "status")
    assert code == 1 and answer["error"] == "copy_option_not_copy"
    assert not (judge / "data").exists()


def test_the_copy_wins_over_the_environment(audit_folder, capsys, tmp_path):
    out, *_ = audit_folder
    elsewhere = tmp_path / "elsewhere"
    env = {"VALOR_DATA_DIR": str(elsewhere), "VALOR_OFFLINE": "0"}
    code, answer = run_main(capsys, "--copy", str(out), "gaps", "AAPL", env=env)
    assert code == 0 and answer["company"] == "Apple Inc."
    assert not elsewhere.exists()


def test_the_other_commands_still_take_the_environment(aapl_world, capsys):
    code, answer = run_main(capsys, "gaps", "AAPL", env={"VALOR_DATA_DIR": str(aapl_world.data_dir),
                                                          "VALOR_OFFLINE": "1"})
    assert code == 0 and answer["company"] == "Apple Inc."


def test_audit_return_keeps_its_own_copy_option_and_needs_no_data_dir(audit_folder, capsys, monkeypatch):
    import io
    import sys

    out, *_ = audit_folder
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"not json"), encoding="utf-8"))
    code, answer = run_main(capsys, "audit-return", "--copy", str(out))
    assert code == 1 and answer["error"] == "audit_return_unreadable"  # it got as far as the return itself


def test_the_manifest_teaches_the_copy_option_and_no_environment_prefix(audit_folder):
    out, made, *_ = audit_folder
    assert made["read_only_commands"] == f"valor --copy {out} <command> ..."
    manifest = json.loads((out / "MANIFEST.json").read_text(encoding="utf-8"))
    assert manifest["read_only_commands"].startswith("valor --copy ")
    assert "VALOR_" not in manifest["read_only_commands"]


ASSIGNMENT = re.compile(r"\b[A-Z][A-Z0-9_]*=\S*\s+(?:\S+\s+)*?valor\b")


def test_no_file_of_the_plugin_shows_an_environment_assignment_before_valor():
    files = [p for p in (ROOT / "plugin").rglob("*") if p.is_file() and p.suffix in (".md", ".json", ".toml")]
    assert len(files) > 5
    for path in files:
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            assert not ASSIGNMENT.search(line), (path, number, line)
            assert "VALOR_DATA_DIR" not in line, (path, number, line)


def test_the_auditor_files_say_every_command_starts_with_valor():
    for name in ("sonnet", "opus", "fable"):
        text = (ROOT / "plugin" / "agents" / f"value-auditor-{name}.md").read_text(encoding="utf-8")
        assert "valor --copy" in text, name
        assert "starts with `valor`" in text, name
        assert "never with an environment assignment" in text, name
        assert re.search(r"valor audit-return --copy \"?<[^>]+>\"?", text) or "valor audit-return" in text


def test_a_copy_that_is_not_one_is_refused_before_a_command_that_reads_no_configuration(audit_folder,
                                                                                         tmp_path, capsys):
    out, *_ = audit_folder
    (tmp_path / "plain").mkdir()
    code, answer = run_main(capsys, "--copy", str(tmp_path / "plain"), "audit-return", "--copy", str(out))
    assert code == 1 and answer["error"] == "copy_option_not_copy"
