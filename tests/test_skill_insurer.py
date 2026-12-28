"""The skill of an insurer (spec of insurers, H): the guide, the pieces of the note and the auditors.

Some of what the texts name is written apart: the judgement and the note rules (Task 14), the tables
(Task 11), and the opening of the kind with its versions, at the very end. Their tests fail here saying what
is missing.
"""

from __future__ import annotations

import importlib
import json
import re
from pathlib import Path

import pytest
from test_skill_plan10 import SKILL, flat
from test_skill_real_estate import sentences, with_pieces

from valor import kinds, report
from valor.judgements import KEYS
from valor.printed import catalogue

ROOT = Path(__file__).resolve().parent.parent
GUIDE = SKILL / "references" / "insurer.md"
PIECE = SKILL / "templates" / "note-insurer.md"
MODELS = ["sonnet", "opus", "fable"]
NEVER_SAID = ("insurer_ratio_unqualified", "insurer_growth_across_break", "insurer_measure_ruled_out")


def note_rules():
    try:
        return importlib.import_module("valor.insurernote")
    except ModuleNotFoundError:
        pytest.fail("valor.insurernote is not written yet: the three note rules are Task 14", pytrace=False)


# Red on purpose until the kind opens, which the user has not asked for: strict, and off once it is open.
UNTIL_OPEN = pytest.mark.xfail(kinds.INSURER in kinds.NOT_READY, strict=True,
                               reason="the insurer kind is still closed")


def with_insurer_pieces() -> str:
    return with_pieces((SKILL / "templates" / "note.md").read_text(encoding="utf-8"),
                       PIECE.read_text(encoding="utf-8"))


@UNTIL_OPEN
def test_the_kind_is_open():
    assert "insurer" not in kinds.NOT_READY, "kinds.NOT_READY still holds insurer: it is opened at the end"


@UNTIL_OPEN
@pytest.mark.parametrize("path", [SKILL / "SKILL.md", ROOT / "plugin" / ".claude-plugin" / "plugin.json",
                                  ROOT / ".claude-plugin" / "marketplace.json"])
def test_the_description_covers_non_life_insurers(path):
    assert "European non-life insurers with an ESEF report included" in flat(path), (
        f"{path.name} does not describe insurers yet (the marketplace files move when the kind opens)")
    assert "not a bank, an insurer" not in flat(path), path


def test_an_insurer_with_no_esef_report_is_out_of_scope_and_the_skill_stops():
    step = flat(SKILL / "SKILL.md", "1. **Resolve the company.**", "2. **Fetch twelve years.**")
    assert "A bank or an insurer with no ESEF report is out of scope: stop and tell Josemi" in step
    assert "banks, insurers, funds" not in step
    assert "financial_company_not_by_pdf" in flat(SKILL / "references" / "pdf.md")


def test_step_one_does_not_stop_at_the_refusal_an_esef_insurer_gets_before_it_is_named():
    step = flat(SKILL / "SKILL.md", "1. **Resolve the company.**", "2. **Fetch twelve years.**")
    assert "insurance elements answers `out_of_scope` until it is named: do not stop there" in step


def test_step_two_confirms_the_kind_and_step_three_records_first():
    text = flat(SKILL / "SKILL.md")
    for words in ("--kind insurer --kind-reason", "references/insurer.md", "templates/note-insurer.md",
                  "read first «Before the tables»"):
        assert words in text, words
    named = flat(GUIDE, "## Step 2: naming it", "## Before the tables")
    for words in ("`insurer_with_bank`", "`no_ifrs17_report`"):
        assert words in named, words
    first = flat(GUIDE, "## Before the tables", "## What not to use here")
    for words in ("First record with `valor printed-measure`", "`insurer_check_pending`", "`insurer_mixed`"):
        assert words in first, words


def test_the_guide_names_every_measure_of_an_insurer():
    text = GUIDE.read_text(encoding="utf-8")
    wanted = {m.id for m in catalogue().values() if "insurer" in (m.groups or {}) or m.group in
              ("underwriting", "reserves", "capital")}
    assert {name for name in wanted if f"`{name}`" not in text} == set()


def test_the_guide_keeps_its_two_traps():
    text = flat(GUIDE)
    assert "Variazioni della passività per sinistri accaduti" in text and "do not record it" in text
    assert "record the one that a formula reproduces" in text


def test_the_guide_reads_an_insurer_by_school():
    text = flat(GUIDE, "## By school", "## Comparisons that are not valid")
    for school in ("Graham.", "Lynch.", "Dorsey.", "Buffett, Munger and Fisher."):
        assert school in text, school
    assert "«no aplicable»" in text and "the change of standard in 2022 cuts it" in text


def test_the_guide_says_what_the_note_never_says():
    text = flat(GUIDE, "## What never to say", "## By school")
    for words in (*NEVER_SAID, "reaseguro", "descontar", "grupo", "individual", "estándar", "interno",
                  "2021", "flujo de caja libre"):
        assert words in text, words


@pytest.mark.parametrize("code", NEVER_SAID)
def test_the_codes_the_guide_names_are_the_engines(code):
    source = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "src" / "valor").rglob("*.py"))
    assert code in source, f"no module of valor gives the finding {code} yet: it is Task 14"


def test_the_judgement_of_the_reserves_is_a_key_of_the_engine():
    assert KEYS.get("seguros.reservas") == ("prudentes", "justas", "insuficientes", "no_lo_se"), (
        "judgements.KEYS has no seguros.reservas yet: it is Task 14")


def test_the_interrogation_checks_that_the_six_of_an_insurer_are_asked():
    text = flat(SKILL / "references" / "interrogation.md")
    for words in ("does the definition match the ratio", "is the good year the cycle",
                  "did the confidence level change", "before or after reinsurance",
                  "without transitional measures and adjustments", "without deferred taxes",
                  "one more point of combined ratio", "`valor audit-return --append`",
                  "Never write one of these questions yourself",
                  "1 is underwriting, 2 reserves, 3 capital"):
        assert words in text, words


def test_the_pieces_of_the_note_go_where_their_headings_say():
    note = with_insurer_pieces()
    for heading in ("Asegurar: qué gana y qué cobra", "Los siniestros de otros años",
                    "El dinero de los asegurados y dónde está invertido",
                    "Solvencia y lo que puede llegar al accionista"):
        assert f"### {heading}" in note, heading
    assert "[juicio: seguros.reservas=<<prudentes|justas|insuficientes|no_lo_se>>; fuentes: <<ids>>]" in note


def test_the_tables_of_the_pieces_are_tables_of_the_engine():
    marks = re.findall(r"\{\{valor-table:([a-z_0-9]+)\}\}", PIECE.read_text(encoding="utf-8"))
    assert marks == ["metrics_insurer", "printed_measures", "old_standard"]
    missing = [mark for mark in marks if mark not in report.TABLE_ORDER]
    assert not missing, f"report.TABLE_ORDER has no table {missing} yet: the tables are Task 11"


def test_the_text_of_the_template_trips_none_of_the_three_rules():
    filled = re.sub(r"<<[^>]*>>", "Texto", with_insurer_pieces())
    assert note_rules().problems(filled, lambda at: True, {}) == []


@pytest.mark.parametrize("new", [GUIDE, PIECE])
def test_no_long_sentence_of_these_files_is_in_another_file_of_the_skill(new):
    assert sentences(new), new
    for other in SKILL.rglob("*.md"):
        if other != new:
            assert not sentences(new) & sentences(other), other.name


def test_no_example_holds_a_figure_of_an_acceptance_case():
    for path in (GUIDE, PIECE, SKILL / "SKILL.md"):
        text = path.read_text(encoding="utf-8")
        for figure in ("1076705", "1,076,705", "92.62", "92,6", "12869", "12,869", "15410", "15,410"):
            assert figure not in text, (path.name, figure)


@pytest.mark.parametrize("model", MODELS)
def test_each_auditor_has_the_theses_of_an_insurer(model):
    text = flat(ROOT / "plugin" / "agents" / f"value-auditor-{model}.md")
    assert "For `insurer`" in text and "`developer` or `insurer`" in text
    assert "lower confidence level" in text and "cannot reach the shareholder" in text
    assert "1 is underwriting, 2 reserves, 3 capital" in text


@UNTIL_OPEN
def test_the_versions_of_the_plugin_are_those_of_this_change():
    found = json.loads((ROOT / "plugin" / ".claude-plugin" / "plugin.json").read_text(
        encoding="utf-8"))["version"]
    assert found == "0.6.0", f"the plugin is still {found}: the versions move when the kind opens"
