"""What the skill says of a bank: the guide, the pieces of the note and the auditors' theses. What these
texts name and the engine must have is in ``test_skill_bank_engine.py``."""

from __future__ import annotations

import re
import shlex
from pathlib import Path

from esef_support import LEI
from test_acceptance_real_estate import document
from test_kind_cli import run as kind_run
from test_realestate import property_company
from test_skill_plan10 import SKILL, flat
from test_skill_real_estate import sentences

from valor import cli, kinds
from valor.printed import catalogue

ROOT = Path(__file__).resolve().parents[1]
GUIDE = SKILL / "references" / "bank.md"
PIECES = SKILL / "templates" / "note-bank.md"
AUDITORS = [ROOT / "plugin" / "agents" / f"value-auditor-{m}.md" for m in ("sonnet", "opus", "fable")]

def bank_texts() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in (GUIDE, PIECES))


# ---- the pointers and the texts ----------------------------------------------------------------------


def test_the_guide_is_read_where_the_bank_is_named():
    step = flat(SKILL / "SKILL.md", "2. **Fetch twelve years.**", "3. **Resolve the gaps.**")
    assert "read `references/bank.md` now" in step and "--kind bank --kind-reason" in step
    assert "templates/note-bank.md" in flat(SKILL / "SKILL.md")


def test_the_other_steps_say_what_a_bank_changes():
    assert ("bank or insurance elements answers `out_of_scope` until it is named: do not stop there, step 2 "
            "says how to name it") in flat(SKILL / "SKILL.md", "1. **Resolve the company.**",
                                           "2. **Fetch twelve years.**")
    assert "For a property company, a bank or an insurer, read first «Before the tables»" in flat(
        SKILL / "SKILL.md", "3. **Resolve the gaps.**", "4. **Classify")
    assert ("It is done when `valor metrics <TICKER>` shows no gap in the latest year that a record could "
            "close.") in flat(GUIDE, "## Before the tables", "## Where each figure is")
    assert "For a property company, a bank or an insurer pass neither" in flat(
        SKILL / "SKILL.md", "4. **Classify", "5. **The figures.**")
    assert "A bank, an insurer and a property company are not compared yet" in flat(
        SKILL / "SKILL.md", "5. **The figures.**", "6. **The qualitative part.**")
    assert "`banca.provisiones`" in flat(SKILL / "references" / "research.md")
    assert "`references/bank.md`" in flat(SKILL / "references" / "printed-measures.md")


def test_the_guide_holds_what_a_session_that_never_saw_a_bank_needs():
    text = GUIDE.read_text(encoding="utf-8")
    for heading in ("## Step 2: naming it", "## The documents", "## Recording", "## Where each figure is",
                    "## What to look at in the report", "## Twelve lessons", "## What never to say",
                    "## What not to compare", "## What the interrogation will ask", "## The five lenses",
                    "## The note"):
        assert heading in text, heading


def test_the_guide_names_every_measure_of_a_bank():
    text = flat(GUIDE)
    named = [m for m, d in catalogue().items() if "bank" in (d.groups or {})]
    assert len(named) > 25
    for measure in named:
        assert f"`{measure}`" in text, measure


def test_the_sentences_of_the_bank_files_are_short():
    for path in (GUIDE, PIECES):
        long = [s for s in sentences(path) if len(s.split()) > 40 and "<<" not in s and "|" not in s]
        assert not long, (path.name, long)


def test_no_long_sentence_of_the_bank_files_is_in_another_file_of_the_skill():
    for new in (GUIDE, PIECES):
        for other in SKILL.rglob("*.md"):
            if other != new:
                assert not sentences(new) & sentences(other), (new.name, other.name)


def bank_figures() -> set[str]:
    """The figures of the real bank of the test data, without marks of thousands."""
    text = (ROOT / "tests" / "bank_support.py").read_text(encoding="utf-8")
    found = re.findall(r"(?<![\d.])(\d{1,3}(?:_\d{3})+|\d{1,3}(?:,\d{3})+)(?![\d_])", text)
    return {re.sub(r"[_,]", "", figure) for figure in found if len(re.sub(r"[_,]", "", figure)) >= 5}


def test_no_example_of_the_skill_holds_a_figure_of_a_real_bank():
    figures = bank_figures()
    assert "80675874" in figures and len(figures) > 30
    for path in SKILL.rglob("*.md"):
        digits = re.sub(r"(?<=\d)[_,.](?=\d{3})", "", path.read_text(encoding="utf-8"))
        assert not sorted(f for f in figures if re.search(rf"(?<!\d){f}(?!\d)", digits)), path.name


def test_each_auditor_has_the_four_theses_of_a_bank():
    theses = ("For `bank`:", "The return comes from leverage and from a good moment for rates.",
              "Losses are below what these loans will cost, and refinancing or provisions hide it.",
              "The capital or the funding is weaker than its ratio says.",
              "Growth was bought with cheap loans, concentration or a purchase.", "the CET1 transitional")
    for path in AUDITORS:
        said = flat(path)
        assert "its `kind` is `bank`, `property_owner`, `developer` or `insurer`" in said, path.name
        for words in theses:
            assert words in said, (path.name, words)


# ---- the worked examples and the pieces of the note -----------------------------------------------------


def a_bank(tmp_path, capsys, monkeypatch) -> None:
    """A synthetic company stored as a bank, as if the kind were open and its check passed."""
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    monkeypatch.setitem(cli.KIND_CHECKS, "bank", lambda ctx, company: [])
    property_company(tmp_path, owned=5, inventories=0)
    code, out = kind_run(capsys, tmp_path, "fetch", LEI, "--kind", "bank", "--kind-reason", "p. 12")
    assert code == 0, out


def examples() -> list[list[str]]:
    joined = re.sub(r"\\\n\s*", "", GUIDE.read_text(encoding="utf-8"))
    given = re.findall(r"(?m)^ {4}(valor printed-measure ACME .+)$", joined)
    return [shlex.split(line)[1:] for line in given]


def test_the_worked_examples_of_the_guide_are_taken_by_the_engine(tmp_path, capsys, monkeypatch):
    """Each example, on a small PDF that prints its quotations."""
    found = examples()
    assert len(found) >= 6
    a_bank(tmp_path, capsys, monkeypatch)
    for number, argv in enumerate(found):
        def given(option, argv=argv):
            return [argv[i + 1] for i, word in enumerate(argv) if word == option]
        pages = [int(part.split("@")[1].split(":")[0].split("/")[0]) for part in given("--part")]
        pages += [int(n) for n in given("--page")]
        pages += [int(place.split("@")[1]) for place in given("--unquantified")]
        sheets = {page: list(given("--quote")) for page in pages}
        sheets |= {int(page): [text] for page, text in zip(given("--definition-page"), given("--definition"),
                                                           strict=True)}
        pdf = document(tmp_path / f"bank{number}.pdf", sheets)
        argv = [LEI if word == "ACME" else word for word in argv]
        argv[argv.index("--pdf") + 1] = str(pdf)
        code, out = kind_run(capsys, tmp_path, *argv)
        assert code == 0, (argv, out)


def test_the_pieces_hold_the_tables_and_the_two_judgements_of_a_bank():
    pieces = PIECES.read_text(encoding="utf-8")
    for words in ("{{valor-table:metrics_bank}}", "{{valor-table:printed_measures}}",
                  "[juicio: banca.provisiones=<<", "[juicio: banca.depositos=<<",
                  "### De qué vive: el margen y los tipos", "### Los créditos: qué puede salir mal",
                  "### Los depósitos y la liquidez", "### El capital y lo que llega al accionista"):
        assert words in pieces, words


FETCH = 'valor fetch <LEI> --years 12 --ticker <exchange ticker> --kind {} --kind-reason "<pasaje y página>"'


def test_a_bank_and_an_insurer_are_named_with_their_ticker():
    """Without ``--ticker`` the company is stored with none and ``valor quote`` answers ``no_ticker``."""
    step = flat(SKILL / "SKILL.md", "2. **Fetch twelve years.**", "3. **Resolve the gaps.**")
    for kind, after in (("bank", "## The documents"), ("insurer", "## Before the tables")):
        said = flat(SKILL / "references" / f"{kind}.md", "## Step 2: naming it", after)
        assert FETCH.format(kind) in step and FETCH.format(kind) in said, kind
    five = flat(SKILL / "SKILL.md", "5. **The figures.**", "6. **The qualitative part.**")
    assert "makes `valor quote` answer `no_ticker`. Fetch it again with `valor fetch <LEI> --years 12 " \
        "--ticker <exchange ticker>`" in five


def test_a_bank_inside_another_business_stops_and_kind_not_ready_is_never_answered_general():
    step = flat(SKILL / "SKILL.md", "2. **Fetch twelve years.**", "3. **Resolve the gaps.**")
    assert ("the company does not live on lending (a holding, a group with a bank inside), stop and tell "
            "Josemi") in step
    assert "`kind_not_ready` means stop and tell Josemi: never answer `--kind general` instead" in step
    for case in ("a bank with insurance inside", "one that lives on fees", "a life or composite insurer",
                 "a reinsurer"):
        assert case in step, case


def test_nobody_is_fetched_as_a_competitor_before_it_is_said_who_is_not_compared():
    five = flat(SKILL / "SKILL.md", "5. **The figures.**", "6. **The qualitative part.**")
    assert five.index("are not compared yet, so fetch no competitor") < five.index("valor fetch <PEER>")
    assert "Choose no bank and no insurer: its `fetch` answers `out_of_scope`" in five


def test_the_reading_of_a_perimeter_is_given_whole():
    assert ('valor basis-reading <company> perimeter --first-year <FY> --name "<other>" --document <id> '
            '--section "<section>" --quote "<text>" --reason "<text>"') in flat(GUIDE)


def test_what_the_kind_option_lifts_is_said_as_the_program_says_it():
    step = flat(SKILL / "SKILL.md", "1. **Resolve the company.**", "2. **Fetch twelve years.**")
    assert "are out of scope, and no `--kind` lifts it" in step
    assert "`--kind` helps with a bank, an insurer and a property company" in step
    assert "Never use it to force another company through" in step


def test_the_guide_of_the_pdfs_names_the_two_commands_of_a_recorded_document():
    said = flat(SKILL / "references" / "pdf.md", "## 2. Get the PDF", "## 3. Find the statements")
    for words in ("valor register-print <address>", "valor pdf-mark <pdf> parent",
                  "valor pdf-mark <pdf> replaced",
                  "`to_record_again`"):
        assert words in said, words
