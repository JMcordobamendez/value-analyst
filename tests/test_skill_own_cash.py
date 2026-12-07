"""The skill's guidance on own cash (Plan 8, Part B): what the reference says, with no fact of any company,
and an example the engine accepts."""

import io
import json
import re
import shlex
from contextlib import redirect_stdout
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from pdf_support import Page, make_pdf

import valor.quote as market
from valor.cli import build_parser, main
from valor.model import Fact, Source, Status
from valor.store import Company, Store

REFERENCE = Path(__file__).parents[1] / "plugin" / "skills" / "value-analyst" / "references" / "esef.md"
COMMAND = re.compile(r"`(valor own-cash [^`]+)`")
ACME_LEI = "lei:ACME0000000000000001"


def _text() -> str:
    return REFERENCE.read_text(encoding="utf-8")


def _section() -> str:
    text = _text()
    return " ".join(text[text.index("## Own cash"):text.index("## The share count")].split())


def _commands() -> list[list[str]]:
    return [shlex.split(c) for c in COMMAND.findall(_section())]


def test_the_reference_has_its_own_cash_section_before_the_share_count():
    text = _text()
    assert text.index("## Client funds") < text.index("## Own cash") < text.index("## The share count")
    flat = " ".join(text[text.index("## Client funds"):text.index("## Own cash")].split())
    assert "record it (the section «Own cash» below)" in flat


def test_the_section_says_what_the_own_cash_is_and_how_it_is_recorded():
    text = _section()
    assert "when you run `valor own-cash`, say in its `--reason` which table or note it is." in text
    for words in ("second basis", "never a replacement of the first", "each with its basis in its label",
                  "the latest fiscal year", "the digits are as printed", "always pass `--url` and "
                  "`--published`", "does not state it", "overstates the cash",
                  "a plain space cannot be quoted as it stands", "own_cash_quote_not_on_page",
                  "own_cash_amount_not_quoted", "never a column of figures whose labels are on other lines",
                  "your judgement, not an engine figure", "a mandatory question of the interrogation",
                  "this company's annual report", "which table or note", "needs no fetch"):
        assert words in text, words


def test_the_section_gives_one_recording_and_one_removal_and_both_parse():
    commands = _commands()
    recording = [c for c in commands if "--fiscal-year" in c]
    removal = [c for c in commands if len(c) == 5 and c[3] == "remove"]
    assert len(recording) == 1 and len(removal) == 1 and len(commands) == 2
    for words in commands:
        assert "<<" not in " ".join(words)
        build_parser().parse_args(words[1:])  # an unknown option or command exits here


def test_the_recording_example_is_accepted_by_the_engine_on_a_page_that_prints_it(tmp_path, monkeypatch):
    """Only the path of the PDF is replaced: the page, the figure, the year and the quotation are the
    reference's own, so the example cannot go stale."""
    words = next(c for c in _commands() if "--fiscal-year" in c)
    year = int(words[words.index("--fiscal-year") + 1])
    data = tmp_path / "data"
    store = Store(data / "valor.sqlite")
    store.upsert_company(Company(company_id=ACME_LEI, name="Acme N.V.", ticker="ACME", currency="EUR",
                                 detail={"source": Source.ESEF_XBRL.value}))
    store.replace_facts(ACME_LEI, Source.ESEF_XBRL, [
        Fact(ACME_LEI, line, year, f"{year}-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(v))
        for line, v in (("client_funds_assets", "922000000"), ("cash", "1306000000"))])
    store.close()
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 11, 19, 10, 0, tzinfo=UTC))
    page = int(words[words.index("--page") + 1])
    printed = words[words.index("--amount") + 1]
    quote = words[words.index("--quote") + 1]
    label = quote.removesuffix(printed).strip()
    pages = [Page(title="Filler")] * (page - 1) + [Page(
        title="Cash and cash equivalents", years=(year, year - 1), note="Amounts in millions of euros.",
        rows=((label, printed, "512"),))]
    words[words.index("--pdf") + 1] = str(make_pdf(tmp_path / "annual.pdf", pages))
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(words[1:], env={"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"})
    assert code == 0, out.getvalue()
    assert json.loads(out.getvalue())["amount"] == "310000000"


def test_the_section_pins_whole_sentences_that_a_reversal_would_break():
    text = _section()
    assert "Every own cash is a mandatory question of the interrogation." in text
    assert ("The engine refuses a quotation that is not on the page (`own_cash_quote_not_on_page`) and an "
            "amount that no quotation prints (`own_cash_amount_not_quoted`).") in text
    assert ("once one is recorded, the net-debt table shows both for the recorded year, and the enterprise "
            "value and the yields show both only when the recorded year is the latest, each with its "
            "basis in its label.") in text
    flat = " ".join(_text().split())
    assert "On its own, the engine does not separate cash tied to the float but unrestricted." in flat
    assert "--amount 548" not in flat and "548" not in text  # the example carries no real company's figure

