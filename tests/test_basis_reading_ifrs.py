"""IFRS 15 and IFRS 9 are readings of the skill, like ASC 606: the quotation names the standard and the
method (in an IFRS filer's words) and is in the cited filing; an IFRS filer reads no ASC 606 and a US
filer no IFRS; the tables of an IFRS filer say IFRS 15, IFRS 9 and IFRS 16 where their years cross them."""

import hashlib

import pytest

from valor.basis import BASIS_LINES
from valor.chart import load_ifrs
from valor.citations import Source
from valor.readings import (
    EVENT_LINES,
    STANDARD_READINGS,
    ReadingError,
    add_reading,
    basis_events_of,
    names_method,
    readings_for,
)
from valor.report import IFRS16_NOTE, IFRS_2018_NOTE, asc606_extra, basis_extra, ifrs_extra
from valor.store import Company, Store

POLICY = """Notes to the consolidated financial statements
Note 2 - Changes in accounting policies
IFRS 15 Revenue from Contracts with Customers was adopted on 1 January 2018 using the cumulative effect
method, and comparative information has not been restated.
IFRS 9 Financial Instruments was applied retrospectively; the comparative information has not been restated.
IFRS 16 Leases will be adopted in 2019 using the modified retrospective approach.
Note 3 - Revenue
"""
IFRS15 = ("IFRS 15 Revenue from Contracts with Customers was adopted on 1 January 2018 using the cumulative "
          "effect method, and comparative information has not been restated")
DOC = "529900EJEMPLOIND0044-2018-12-31-ESEF-ES-0"


@pytest.fixture
def setting(tmp_path):
    text = tmp_path / "report.txt"
    text.write_text(POLICY, encoding="utf-8")
    source = Source(DOC, "esef_report", str(text), hashlib.sha256(text.read_bytes()).hexdigest())
    store = Store(tmp_path / "valor.sqlite")
    store.upsert_company(Company("lei:X", "Ejemplo", accounting_standard="ifrs-full"))
    yield store, {DOC: source}
    store.close()


def read(store, sources, event="ifrs15", quote=IFRS15, method="modified_retrospective", **kw):
    args = dict(company_id="lei:X", event=event, first_fiscal_year=2018, method=method, document=DOC,
                section="Note 2", quote=quote, reason="read in the policy note", filed="2019-02-28",
                standard="ifrs-full")
    return add_reading(store, sources, **{**args, **kw})


def test_an_ifrs_15_reading_is_recorded_and_its_event_adjusts_the_balances(setting):
    store, sources = setting
    reading = read(store, sources)
    assert (reading.event, reading.method) == ("ifrs15", "modified_retrospective")
    [event] = basis_events_of(readings_for(store, "lei:X"))
    assert event["id"] == "ifrs15" and event["lines"] == list(EVENT_LINES["ifrs15"])
    assert "equity_attrib" in EVENT_LINES["ifrs9"] and "trade_receivables" in EVENT_LINES["ifrs9"]


def test_an_ifrs_9_reading_needs_the_name_of_its_own_standard(setting):
    store, sources = setting
    with pytest.raises(ReadingError) as caught:
        read(store, sources, event="ifrs9")  # the IFRS 15 sentence names no IFRS 9
    assert caught.value.code == "reading_quote_standard" and "IFRS 9" in str(caught.value)
    quote = ("IFRS 9 Financial Instruments was applied retrospectively; the comparative information has "
             "not been restated")
    assert read(store, sources, event="ifrs9", quote=quote).event == "ifrs9"


@pytest.mark.parametrize(("quote", "says"), [
    ("adopted using the cumulative effect method", True),
    ("applied with a cumulative catch-up adjustment", True),
    ("the comparative information has not been restated", True),
    ("without restating comparative figures", True),
    ("the modified retrospective approach was used", True),
    ("comparative information was not restated", True),
    ("The Group elected not to restate comparative information", True),
    ("Comparatives have not been restated", True),
    ("comparative amounts were not restated", True),
    ("Prior period figures have not been restated", True),
    ("Prior periods were not restated", True),
    ("prior years have not been restated", True),
    ("if the comparative information has not been restated", False),
    ("the Group did not use the cumulative effect method", False),
    ("comparative information has been restated", False),
    ("the Group did not elect not to restate comparatives", False),
])
def test_an_ifrs_filer_says_the_modified_method_in_its_own_words(quote, says):
    assert names_method(quote, "modified_retrospective", "ifrs15") is says


def test_the_ifrs_words_do_not_widen_what_an_asc_606_quotation_may_say():
    assert not names_method("the comparative information has not been restated", "modified_retrospective")


def test_an_ifrs_filer_reads_no_asc_606_and_a_us_filer_no_ifrs(setting):
    store, sources = setting
    assert STANDARD_READINGS == {"us-gaap": ("asc606",), "ifrs-full": ("ifrs15", "ifrs9")}
    with pytest.raises(ReadingError) as caught:
        read(store, sources, event="asc606")
    assert caught.value.code == "reading_wrong_standard"
    with pytest.raises(ReadingError):
        read(store, sources, standard="us-gaap")


BASIS = {"standard": "ifrs-full", "readings": {},
         "events": [{"id": "ifrs16", "first_fiscal_year": 2019,
                     "evidence": "ifrs-full:RightofuseAssets first tagged at 2019-12-31 in R2019"}]}


def test_the_tables_of_an_ifrs_filer_say_ifrs_15_9_and_16_where_their_years_cross_them():
    assert ifrs_extra([2017, 2018, 2019, 2020], BASIS) == [IFRS_2018_NOTE, IFRS16_NOTE.format(
        year=2019, evidence="ifrs-full:RightofuseAssets, etiquetado por primera vez a 2019-12-31 en R2019")]
    assert ifrs_extra([2019, 2020], BASIS) == []  # all on the new basis
    assert ifrs_extra([2018, 2019], BASIS) == [IFRS16_NOTE.format(
        year=2019, evidence="ifrs-full:RightofuseAssets, etiquetado por primera vez a 2019-12-31 en R2019")]


def test_a_reading_adds_what_was_read_and_never_silences_the_generic_note():
    reading = {"first_fiscal_year": 2018, "method": "not_material", "document": DOC, "section": "Note 2"}
    lines = ifrs_extra([2017, 2018], {**BASIS, "readings": {"ifrs9": reading}})
    assert lines[0] == IFRS_2018_NOTE
    assert lines[1] == (f"NIIF 9 (instrumentos financieros) adoptada en FY2018; según el informe de adopción "
                        f"({DOC}, Note 2) su efecto no fue material")
    modified = {**reading, "method": "modified_retrospective"}
    assert ifrs_extra([2017, 2018], {**BASIS, "readings": {"ifrs15": modified}})[1] == (
        f"NIIF 15 (ingresos de contratos con clientes) adoptada en FY2018 sin reexpresar los años "
        f"comparativos ({DOC}, Note 2): el efecto acumulado fue al patrimonio de apertura, así que las "
        "cifras anteriores no son comparables con las posteriores")
    full = {**reading, "method": "full_retrospective"}
    assert ifrs_extra([2017, 2018], {**BASIS, "readings": {"ifrs15": full}})[1] == (
        f"NIIF 15 (ingresos de contratos con clientes) adoptada en FY2018 por el método retrospectivo "
        f"completo ({DOC}, Note 2): el informe de adopción reexpresó sus años comparativos (R donde "
        "cambiaron); los anteriores a ellos siguen en la base antigua")


def test_a_us_gaap_filer_keeps_its_asc_606_note_and_never_an_ifrs_one():
    assert basis_extra([2017, 2018], {}) == asc606_extra([2017, 2018])
    assert basis_extra([2017, 2018], {"basis": {"standard": "us-gaap", "events": BASIS["events"]}}) == \
        asc606_extra([2017, 2018])
    assert basis_extra([2017, 2018, 2019], {"basis": BASIS})[0] == IFRS_2018_NOTE
    assert all("ASC 606" not in line for line in basis_extra([2017, 2018, 2019], {"basis": BASIS}))


def test_the_command_reads_the_standard_of_the_stored_company(tmp_path, capsys):
    import json

    from valor.cli import main
    from valor.store import Document
    text = tmp_path / "report.txt"
    text.write_text(POLICY, encoding="utf-8")
    store = Store(tmp_path / "valor.sqlite")
    store.upsert_company(Company("lei:X", "Ejemplo", accounting_standard="ifrs-full"))
    store.upsert_document(Document(url="https://filings.xbrl.org/x/report.xhtml", company_id="lei:X",
                                   kind="esef_report", raw_path=str(text), text_path=str(text),
                                   sha256=hashlib.sha256(text.read_bytes()).hexdigest(),
                                   fetched_on="2026-10-31", accession=DOC, filed="2019-02-28"))
    store.close()
    env = {"VALOR_DATA_DIR": str(tmp_path), "VALOR_OFFLINE": "1"}
    base = ["basis-reading", "lei:X", "--first-year", "2018", "--method", "modified_retrospective",
            "--document", DOC, "--section", "Note 2", "--quote", IFRS15, "--reason", "policy note"]
    assert main([*base[:2], "asc606", *base[2:]], env=env) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "reading_wrong_standard"
    assert main([*base[:2], "ifrs15", *base[2:]], env=env) == 0
    assert json.loads(capsys.readouterr().out)["event"] == "ifrs15"


def test_report_tables_gives_an_ifrs_filer_the_ifrs_notes_and_never_the_asc_606_one(tmp_path, capsys):
    """The wiring of ``report-tables``: the stored standard and register reach the notes."""
    import json
    from datetime import UTC, datetime
    from pathlib import Path

    import valor.quote as market
    from valor.cli import main
    from valor.report import ASC606_NOTE

    from factories import seed_acme

    seed_acme(tmp_path / "data" / "cache")
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    assert main(["fetch", "ACME", "--years", "3"], env=env) == 0
    capsys.readouterr()
    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    company = store.company("ACME")
    evidence = "ifrs-full:RightofuseAssets first tagged at 2020-09-30 in R2020"
    store.upsert_company(Company(**{**company.__dict__, "accounting_standard": "ifrs-full",
                                    "detail": {**(company.detail or {}),
                                        "mapping_version": load_ifrs()[1].version, "insurance_tags": {},
                                        "basis_events": [
                                        {"id": "ifrs16", "first_fiscal_year": 2020, "evidence": evidence,
                                         "lines": list(BASIS_LINES["ifrs16"])}]}}))
    store.close()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(market, "now", lambda: datetime(2026, 10, 21, 10, 0, tzinfo=UTC))
        assert main(["report-tables", "ACME"], env=env) == 0
    out = json.loads(capsys.readouterr().out)
    note = IFRS16_NOTE.format(
        year=2020, evidence="ifrs-full:RightofuseAssets, etiquetado por primera vez a 2020-09-30 en R2020")
    assert any(note in text for text in out["tables"].values())
    assert not any(ASC606_NOTE in text for text in out["tables"].values())


@pytest.mark.parametrize("standard", ["jgaap", "IFRS-FULL", ""])
def test_a_standard_the_report_does_not_know_gets_neither_the_ifrs_notes_nor_asc_606(standard):
    data = {"basis": {**BASIS, "standard": standard}}
    assert basis_extra([2017, 2018, 2019, 2020], data) == []
