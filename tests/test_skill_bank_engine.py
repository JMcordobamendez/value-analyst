"""What the bank texts of the skill name and the engine must have.

The texts were written against the interfaces of the plan of banks (phase 2) while its Tasks 5 to 10 were
being coded. ``COMMANDS``, ``CODES``, ``REFERENCE_IDS`` and ``SENTENCES`` hold what the engine had to gain
then. A test of one of them fails, and says which task brings it, until it does."""

from __future__ import annotations

import json
import re
import tomllib

import pytest
from esef_support import LEI
from test_kind_cli import run as kind_run
from test_skill_bank import GUIDE, PIECES, ROOT, a_bank, bank_texts
from test_skill_plan10 import SKILL, flat
from test_skill_real_estate import with_pieces
from test_skill_template import fill

from valor import judgements, kinds, report
from valor.cli import build_parser, main
from valor.delivery import Delivery, check_template
from valor.judgements import BUSINESS_KEYS
from valor.printed import catalogue

SOURCE = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "src" / "valor").rglob("*.py"))

# (command, options) the guide gives -> the task of the plan that brings them
COMMANDS = {
    ("register-print", ("--close", "--lei", "--name", "--tax-id", "--file", "--accounts")): "6 and 7",
    ("pdf-mark", ()): "7",
    ("pdf-fetch", ("--accounts",)): "7",
    ("printed-measure", ("--group-quote", "--group-page")): "7",
}
# a code or a field of an answer the guide names -> the task that brings it
CODES = {
    "bank_with_insurer": "5",
    "register_wrong_company": "6",
    "register_wrong_close": "6",
    "printed_measure_no_group_passage": "7",
    "record_of_parent_document": "7",
    "to_record_again": "7",
    "bank_rule": "8",
    "ltm_coupon_unknown": "8",
    "figure_without_basis": "10",
    "price_without_rote": "10",
    "break_crossed": "10",
    "metric_ruled_out": "10",
    "basis_mixed": "10",
    "period_mixed": "10",
}
# what the guide says a measure takes -> (the measure, the test of its row of the catalogue). It came with the
# review of Task 3, after ``claude/banks`` 4ecbb33.
TAKES = {
    "a net release with --negative": ("loan_impairment", lambda m: m.negative),
    "a net refund with --negative": ("regulatory_charges", lambda m: m.negative),
    "the provisions with --base": ("credit_provisions", lambda m: "base" in m.qualifiers),
    "the printed coverage with --base": ("coverage_printed", lambda m: "base" in m.qualifiers),
}
# reference ids of the metrics of the block that a text names: all come with the table of Task 9
REFERENCE_IDS = ["rote", "efficiency", "efficiency_without_charges", "bad_loan_ratio", "cet1_ratio", "lcr"]
# how each fixed sentence of the report that the guide quotes starts (Task 9)
SENTENCES = [
    "El banco publica un ROTE del",
    "Sin tasas ni aportaciones a fondos, la eficiencia pasa",
    "se cargaron directamente al patrimonio",
    "El ROTE incluye el resultado del negocio en venta",
    "El valor en libros de los bonos ya recoge",
    "La serie no incluye una crisis de crédito",
    "El CET1 aplica reglas transitorias",
    "El LCR es del día de cierre",
    "El valor contable tangible por acción y el PER usan",
]


# ---- what the texts name is what the engine has --------------------------------------------------------


def parsers() -> dict[str, set[str]]:
    sub = next(a for a in build_parser()._actions if a.__class__.__name__ == "_SubParsersAction")
    return {name: {o for action in parser._actions for o in action.option_strings}
            for name, parser in sub.choices.items()}


@pytest.mark.parametrize(("command", "options"), list(COMMANDS), ids=[c for c, _ in COMMANDS])
def test_the_engine_has_the_command_the_guide_gives(command, options):
    task = COMMANDS[command, options]
    text = flat(GUIDE)
    assert f"valor {command}" in text and all(option in text for option in options), "the list is stale"
    real = parsers()
    assert command in real, f"`valor {command}` is not in the engine yet (Task {task} of the banks plan)"
    missing = sorted(set(options) - real[command])
    assert not missing, f"`valor {command}` has no {missing} yet (Task {task} of the banks plan)"


def test_every_command_the_bank_files_give_is_in_the_engine_or_in_the_list():
    listed = {command for command, _ in COMMANDS}
    named = set(re.findall(r"`valor ([a-z][a-z-]*)", bank_texts()))
    assert named and not named - set(parsers()) - listed


@pytest.mark.parametrize("code", list(CODES))
def test_the_engine_has_the_code_the_guide_names(code):
    assert f"`{code}`" in flat(GUIDE), "the list is stale"
    assert re.search(rf"""["']{code}["':]""", SOURCE), (
        f"`{code}` is not in the engine yet (Task {CODES[code]} of the banks plan)")


def test_every_code_the_bank_files_name_is_in_the_engine_or_in_the_list():
    words = set(re.findall(r"`([a-z][a-z0-9]*(?:_[a-z0-9]+)+)`", bank_texts()))
    known = set(CODES) | set(catalogue()) | {"metrics_bank"}  # the table has its own test below
    unknown = sorted(w for w in words - known if not re.search(rf"""["']{w}["':]""", SOURCE))
    assert len(words) > 30 and not unknown, unknown


@pytest.mark.parametrize("name", REFERENCE_IDS)
def test_the_engine_has_the_reference_the_guide_names(name):
    assert f"metric.bank_{name}:" in flat(GUIDE), "the list is stale"
    rows = {row[0] for row in getattr(report, "BANK_ROWS", [])}
    assert f"bank_{name}" in rows, f"`metric.bank_{name}` is not in the report yet (Task 9 of the banks plan)"


def test_the_engine_has_the_table_of_the_bank():
    assert "{{valor-table:metrics_bank}}" in PIECES.read_text(encoding="utf-8")
    assert "metrics_bank" in report.TABLE_ORDER, (
        "the table `metrics_bank` is not in the report yet (Task 9 of the banks plan)")


def test_the_engine_has_the_two_judgements_of_a_bank():
    keys = ("banca.provisiones", "banca.depositos")
    assert all(f"[juicio: {key}=" in bank_texts() for key in keys), "the list is stale"
    missing = [key for key in keys if key not in judgements.KEYS]
    assert not missing, f"the judgement keys {missing} are not in the engine yet (Task 10 of the banks plan)"


@pytest.mark.parametrize("start", SENTENCES)
def test_the_report_prints_the_sentence_the_guide_quotes(start):
    assert start in flat(GUIDE), "the list is stale"
    printed = " ".join(value for name, value in vars(report).items()
                       if name.startswith("BANK_") and isinstance(value, str))
    assert start in printed, f"the report does not print «{start}…» yet (Task 9 of the banks plan)"


@pytest.mark.xfail(strict=True, reason="waits for the opening of the kinds (Task 15)")
def test_the_kind_the_guide_names_is_answered():
    assert "bank" not in kinds.NOT_READY, (
        "`--kind bank` still answers `kind_not_ready` (Task 15 of the banks plan): the guide must not ship "
        "before it")


@pytest.mark.parametrize("what", list(TAKES))
def test_the_catalogue_takes_what_the_guide_says(what):
    measure, takes = TAKES[what]
    text = flat(GUIDE)
    assert f"`{measure}`" in text and what.split()[-1] in text, "the list is stale"
    assert takes(catalogue()[measure]), (
        f"`{measure}` does not take {what} yet (the review of Task 3 of the banks plan)")


def test_the_words_of_the_bank_group_of_the_vocabulary_are_the_engines():
    contract = tomllib.loads((SKILL / "contract.toml").read_text(encoding="utf-8"))
    words = contract["vocabulary"]["bank"]
    missing = [w for w in words if not re.search(rf"""["']{w}["':]""", SOURCE)]
    assert len(words) > 20 and not missing, f"not in the engine yet (Tasks 8 and 9): {missing}"


def test_a_note_made_of_the_template_and_the_bank_pieces_passes_the_checks(capsys, tmp_path, monkeypatch):
    a_bank(tmp_path, capsys, monkeypatch)
    path = tmp_path / "bank.json"
    code, out = kind_run(capsys, tmp_path, "report-tables", LEI, "--run", str(path))
    assert code == 0, out
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["judgements"]["restatements"] = []
    path.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    note = with_pieces((SKILL / "templates" / "note.md").read_text(encoding="utf-8"),
                       PIECES.read_text(encoding="utf-8"))
    written = fill(note, saved)
    assert "bank" in BUSINESS_KEYS, "no judgements of a bank in the engine yet (Task 10 of the banks plan)"
    for key in BUSINESS_KEYS["bank"]:
        assert f"[juicio: {key}=no_lo_se]" in written, key
    assert written.count("{{valor-table:metrics_bank") >= 1
    written_to = path.with_suffix(".md")
    written_to.write_text(written, encoding="utf-8")
    env = {"VALOR_DATA_DIR": str(tmp_path), "VALOR_OFFLINE": "1"}
    assert main(["render-note", str(written_to), str(path)], env=env) == 0, capsys.readouterr().out
    assert main(["check-note", str(written_to), str(path)], env=env) == 0, capsys.readouterr().out
    result = Delivery()
    check_template(written_to.read_text(encoding="utf-8"), saved, result)
    assert [f["code"] for f in result.findings] == ["interrogation_not_written"]
