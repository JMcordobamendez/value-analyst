"""The skill's guidance on client funds and the official share count: what the spec says, in general, with no
fact of any company (decision 16 of Plan 7)."""

import io
import json
import re
import shlex
from contextlib import redirect_stdout
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from pdf_support import Page, make_pdf
from test_sharecount import _facts

import valor.quote as market
from valor.cli import build_parser, main
from valor.model import Source
from valor.sharecount import MIN_QUOTE_WORDS
from valor.store import Company, QuoteRow, Store

PLUGIN = Path(__file__).parents[1] / "plugin"
SKILL = PLUGIN / "skills" / "value-analyst"
REFERENCE = SKILL / "references" / "esef.md"
COMMAND = re.compile(r"`(valor [^`]+)`")


def _reference() -> str:
    return " ".join(REFERENCE.read_text(encoding="utf-8").split())  # a phrase may wrap over two lines


def test_the_skill_points_to_the_esef_reference_in_its_gaps_step():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    step = text[text.index("3. **Resolve the gaps.**"):text.index("4. **Classify")]
    assert "references/esef.md" in step


def test_the_reference_maps_client_funds_by_override_and_never_as_cash():
    text = _reference()
    for words in ("client_funds_assets", "client_funds_obligations", "valor override", "label", "definition",
                  "never cash", "never financial debt"):
        assert words in text, words
    assert "working" not in text  # the spec and the engine say nothing of working capital


def test_the_reference_says_a_share_count_is_issued_minus_treasury_from_the_annual_report():
    text = _reference()
    for words in ("shares issued minus the treasury shares", "latest annual report", "weighted average",
                  "valor share-count", "no lo sé"):
        assert words in text, words


def test_the_reference_says_how_to_quote_a_count_and_when_it_stops_counting():
    text = _reference()
    for words in ("a sentence of the text", "a table row", "up to and including its figure",
                  "column of figures", "could carry on into another number",
                  "never force it with another number",
                  "neither in the future nor before the close of the last fiscal year",
                  "More than 183 days", "stale_share_count", "supersedes", "official_count_older_than_annual",
                  "valor share-count remove <id>", "records a new one"):
        assert words in text, words


def test_the_reference_says_the_auditors_check_the_cited_page_and_the_reason():
    text = _reference()
    for words in ("auditors", "this company's annual report", "issued minus treasury", "right page",
                  "--reason", "which table or note"):
        assert words in text, words


def test_every_valor_command_of_the_reference_parses_and_has_no_assignment_or_heredoc():
    commands = [c for c in COMMAND.findall(_reference()) if len(shlex.split(c)) > 2]
    assert len(commands) >= 2
    for command in commands:
        assert "<<" not in command and len(command) < 4000, command
        words = shlex.split(command)
        assert words[0] == "valor" and "=" not in words[0]
        build_parser().parse_args(words[1:])  # an unknown option or command exits here


ACME_LEI = "lei:ACME0000000000000001"


def _share_count_example() -> list[str]:
    found = [shlex.split(c) for c in COMMAND.findall(_reference()) if c.startswith("valor share-count ACME")]
    assert len(found) == 1
    return found[0]


def test_every_quotation_of_the_share_count_example_has_the_words_the_engine_asks_for():
    words = _share_count_example()
    quotes = [words[i + 1] for i, w in enumerate(words) if w == "--quote"]
    assert quotes
    for quote in quotes:
        lettered = [w for w in quote.split() if re.search(r"[^\W\d_]", w)]
        assert len(lettered) >= MIN_QUOTE_WORDS, quote


def test_the_share_count_example_is_accepted_by_the_engine_on_a_page_that_prints_it(tmp_path, monkeypatch):
    """Only the path of the PDF is replaced: the page, the figures, the date and the quotations are the
    reference's own, so the example cannot go stale."""
    data = tmp_path / "data"
    store = Store(data / "valor.sqlite")
    store.upsert_company(Company(company_id=ACME_LEI, name="Acme N.V.", ticker="ACME", currency="EUR",
                                 detail={"source": Source.ESEF_XBRL.value,
                                         "cover_count": {"status": "not_available"},
                                         "share_count_check": "not_available"}))
    facts = [f.__class__(**{**f.__dict__, "company_id": ACME_LEI}) for f in _facts(
        year=2025, end="2025-12-31", net_profit_attrib=Decimal("142000000"), eps_basic=Decimal("1.20"))]
    store.replace_facts(ACME_LEI, Source.ESEF_XBRL, facts)
    store.add_quote(QuoteRow(ACME_LEI, "2026-11-18T18:00:00", "agreed", Decimal("20"), "EUR", "2026-11-18",
                             None, {"reason": None}))
    store.close()
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 11, 19, 10, 0, tzinfo=UTC))
    words = _share_count_example()
    page = int(words[words.index("--page") + 1])
    pages = [Page(title="Filler")] * (page - 1) + [Page(
        title="Share capital", years=(2025, 2024), note="Number of shares at the close of the year.",
        rows=(("Ordinary shares issued and fully paid", "120,000,000", "121,000,000"),
              ("Treasury shares held by the company", "1,500,000", "1,000,000")))]
    words[words.index("--pdf") + 1] = str(make_pdf(tmp_path / "annual.pdf", pages))
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(words[1:], env={"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"})
    assert code == 0, out.getvalue()
    assert json.loads(out.getvalue())["outstanding"] == 118_500_000


def test_nothing_in_the_plugin_names_pluxee_or_a_trap_the_final_test_measures():
    banned = ("pluxee", "voting", "voto", "ingresos financieros")
    for path in PLUGIN.rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="replace").lower()
            assert not [word for word in banned if word in text], path
