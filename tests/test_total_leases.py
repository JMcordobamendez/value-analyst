"""``total_leases`` (spec of the sum of the parts, B): a record for leases nobody tagged, with zero and its
passage, and ``--at-most`` with the line that holds them."""

from dataclasses import replace
from decimal import Decimal

import pytest
from metric_support import facts_of
from pdf_support import make_pdf
from realestate_support import entry, printed
from test_interrogation_real_estate import done, insur_store, report_run
from test_printed import LEI, TODAY, TOTAL, facts, page
from test_printed import PAGES as ANNUAL_PAGES
from test_realestate import INSUR_LEI

from valor.calc import Grid
from valor.interrogation import _listed
from valor.metrics.blocks import leases
from valor.metrics.real_estate import recorded_figures
from valor.model import Source
from valor.printed import PrintedMeasureError, add_printed_measure, catalogue
from valor.reasons import cell_sentence
from valor.references import RefError, resolve
from valor.report import printed_tables
from valor.store import Company, Store

PAGES = [page("Leases of the group in thousands of euros",
              ("Lease liabilities of the group", "136,052"),
              ("Other liabilities of the group", "314,000"),
              ("Deferred income of the group", "12,000")),
         page("Leases of the group at the end of the year",
              ("The group has no lease liabilities", None),
              ("No right of use asset is held by the group at all", None))]
OTHER = "Other liabilities of the group 314,000"
NONE_SAID = "The group has no lease liabilities"


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company(LEI, "Merlin", ticker="MRL", currency="EUR"))
    yield s
    s.close()


@pytest.fixture
def pdf(tmp_path):
    return make_pdf(tmp_path / "leases.pdf", PAGES)


def add(store, pdf, measure="total_leases", **changes):
    args = dict(company_id=LEI, measure=measure, fiscal_year=2025, pdf=pdf, facts=facts(), today=TODAY,
                reporting_currency="EUR", reason="no line of its own")
    return add_printed_measure(store, **(args | changes))


def test_the_catalogue_has_total_leases_beside_total_debt():
    found = catalogue()
    assert list(found)[:2] == ["total_debt", "total_leases"]
    leasing = found["total_leases"]
    assert leasing.group == "debt" and leasing.zero and leasing.at_most
    assert not found["total_debt"].zero and not found["total_debt"].at_most
    assert "not inside total_debt" in found["total_leases"].scope


def test_zero_is_accepted_with_its_passage(store, pdf):
    row = add(store, pdf, value="0", scale="units", page=2, quotes=[NONE_SAID])
    assert row.value == 0 and row.at_most is None and "at_most" not in row.as_entry()


def test_zero_still_needs_its_passage_on_the_page(store, pdf):
    with pytest.raises(PrintedMeasureError) as caught:
        add(store, pdf, value="0", scale="units", page=1, quotes=[NONE_SAID])
    assert caught.value.code == "printed_measure_quote_not_on_page"


def test_zero_of_any_other_measure_stays_refused(store, pdf):
    with pytest.raises(PrintedMeasureError) as caught:
        add(store, pdf, "total_debt", value="0", scale="units", page=2, quotes=[NONE_SAID])
    assert caught.value.code == "usage"


def test_at_most_is_stored_as_zero_with_the_line_that_holds_the_leases(store, pdf):
    row = add(store, pdf, at_most="314000", scale="thousands", page=1, quotes=[OTHER])
    assert row.value == 0 and row.at_most == Decimal("314000000")
    assert row.as_entry()["at_most"] == "314000000"
    assert row.printed[0].figure == "314000"


@pytest.mark.parametrize("changes", [
    dict(measure="total_debt", at_most="314000", scale="thousands", page=1),
    dict(at_most="314000", value="1", scale="thousands", page=1),
    dict(at_most="314000", scale="thousands")])
def test_at_most_is_of_total_leases_alone_and_in_place_of_the_value(store, pdf, changes):
    measure = changes.pop("measure", "total_leases")
    with pytest.raises(PrintedMeasureError) as caught:
        add(store, pdf, measure, quotes=[OTHER], **changes)
    assert caught.value.code == "usage"


def grid(entries, **lines):
    return Grid(facts_of(lines, years=(2025,)), printed=printed(*entries))


def test_leases_read_the_record_over_what_is_tagged():
    g = grid([entry("total_leases", 2025, 7)], lease_current=[1], lease_noncurrent=[2])
    found = leases(g, 2025)
    assert found.value == 7000 and "J" in found.mark and found.notes == ("printed_measure",)


def test_leases_do_not_read_an_at_most_record():
    held = {**entry("total_leases", 2025, value="0"), "at_most": "314000000"}
    g = grid([held], lease_current=[1], lease_noncurrent=[2])
    assert leases(g, 2025).value == 3


def test_an_sec_filer_records_no_total_leases(store, pdf):
    filed = [replace(f, source=Source.SEC_XBRL) for f in facts()]
    with pytest.raises(PrintedMeasureError) as caught:
        add(store, pdf, value="136052", scale="thousands", page=1, quotes=[OTHER], facts=filed)
    assert caught.value.code == "usage" and "SEC" in str(caught.value)


def test_a_store_of_schema_9_gets_the_column(tmp_path, monkeypatch):
    import valor.store as store_module

    path = tmp_path / "old.sqlite"
    monkeypatch.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:9])
    Store(path).close()
    monkeypatch.undo()
    new = Store(path)
    assert new.schema_version == len(store_module.MIGRATIONS)
    assert "at_most" in [r[1] for r in new.conn.execute("PRAGMA table_info(printed_measure)")]


# ---- the other readers of a record ----------------------------------------------------------------


def test_a_general_company_has_its_debt_and_its_leases_among_the_recorded_figures():
    held = [entry("total_debt", 2025, 9), entry("total_leases", 2025, 7),
            entry("company_net_debt", 2025, 5)]
    found = recorded_figures(grid(held), printed(*held), [2025])
    assert sorted(found) == ["total_debt", "total_leases"]


def bounded():
    held = {**entry("total_leases", 2025, value="0"), "at_most": "314000000"}
    return recorded_figures(grid([held]), printed(held), [2025])


def test_an_at_most_record_is_no_figure_among_the_recorded_ones():
    cell = bounded()["total_leases"]["2025"]
    assert cell["value"] is None and cell["reason"] == "total_leases_no_own_amount"
    assert cell["entry"]["at_most"] == "314000000"  # the sum of the parts reads it


def test_the_table_of_copied_figures_says_what_an_at_most_record_holds():
    analysis = {"real_estate": {"mixed": False}, "currency": "EUR", "recorded": bounded()}
    (table,) = printed_tables(analysis).values()
    assert "sin importe [1]" in table and "0,0 M" not in table
    assert "el informe no imprime su importe: la línea que los contiene es de 314,0 M EUR" in table
    assert "solo cuentan como cero en la suma de las partes" in table


@pytest.mark.parametrize("extra, said", [
    ({}, "Pasivos por arrendamiento, 0 EUR, "),
    ({"at_most": "314000000"}, "Pasivos por arrendamiento, sin importe propio (no pasa de 314000000 EUR), ")])
def test_the_judge_reads_that_an_at_most_record_has_no_amount_of_its_own(extra, said):
    record = {**entry("total_leases", 2025, value="0"), "label_es": "Pasivos por arrendamiento",
              "unit": "money", **extra}
    assert said in _listed(record)


def test_a_general_company_records_at_most_by_command_and_the_run_lists_it(tmp_path):
    insur_store(tmp_path, "--kind", "general", "--kind-reason", "control")
    pdf = make_pdf(tmp_path / "annual.pdf", ANNUAL_PAGES)
    done(tmp_path, "printed-measure", INSUR_LEI, "--measure", "total_leases", "--fiscal-year", "2025",
         "--at-most", "4967543", "--scale", "thousands", "--pdf", str(pdf), "--page", "1", "--quote", TOTAL,
         "--reason", "inside the financial debt, with no amount of their own")
    run = report_run(tmp_path)
    (record,) = run["judgements"]["printed_measures"]
    assert (record["measure"], record["value"], record["at_most"]) == ("total_leases", "0", "4967543000")
    # no zero to quote nor to read: the reference and the metrics say there is no figure, and why
    cell = run["references"]["printed.total_leases"]["values"]["2025"]
    assert (cell["value"], cell["text"], cell["reason"]) == (None, None, "total_leases_no_own_amount")
    with pytest.raises(RefError) as caught:
        resolve(run["references"], "printed.total_leases", "2025")
    assert caught.value.code == "reference_without_value"
    shown = done(tmp_path, "metrics", INSUR_LEI)["recorded"]["total_leases"]["2025"]
    assert shown["value"] is None and shown["entry"]["at_most"] == "4967543000"
    assert "solo se imprime la línea que los contiene" in cell_sentence(shown["reason"])
