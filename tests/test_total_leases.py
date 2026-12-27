"""``total_leases`` (spec of the sum of the parts, B): a record for leases nobody tagged, with zero and its
passage, and ``--at-most`` with the line that holds them."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from metric_support import C, facts_of
from pdf_support import make_pdf
from realestate_support import entry, printed
from test_interrogation_real_estate import done, insur_store, report_run
from test_latest import BALANCE, annual, company, quote, run
from test_latest import TODAY as QUOTE_DAY
from test_printed import LEI, TODAY, TOTAL, facts, page
from test_printed import PAGES as ANNUAL_PAGES
from test_realestate import INSUR_LEI

from valor.calc import Grid
from valor.debtsigns import LEASE_KEY
from valor.fx import FxBook
from valor.interrogation import _listed
from valor.metrics import market as mk
from valor.metrics.blocks import TOTAL_LEASES_NO_AMOUNT, leases
from valor.metrics.real_estate import recorded_figures
from valor.model import Fact, Source, Status
from valor.printed import PrintedMeasureError, add_printed_measure, catalogue, cross_checks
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


def test_an_at_most_record_stands_for_lease_lines_a_pdf_did_not_read():
    held = {**entry("total_leases", 2025, value="0"), "at_most": "314000000"}
    unread = [Fact("lei:x", line, 2025, "2025-12-31", Source.PDF, Status.MISSING, reason="not_read_in_pdf")
              for line in ("lease_current", "lease_noncurrent")]
    g = Grid([*facts_of({"revenue": [1], "total_assets": [1]}, years=(2025,)), *unread],
             printed=printed(held))
    found = leases(g, 2025)
    assert found.value is None and found.reason == TOTAL_LEASES_NO_AMOUNT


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


# ---- an at-most record says there are leases, of no known amount ----------------------------------

SIGNS = [{"concept": "ifrs-full:RightofuseAssets", "value": "500", "kind": "asset"}]
BOUNDED = {**entry("total_leases", 2025, value="0"), "at_most": "314000000"}


def signed_line(year):
    return {year: C(None, detail={LEASE_KEY: SIGNS})}


def test_an_at_most_record_over_untagged_lines_is_a_gap_never_a_zero():
    found = leases(grid([BOUNDED], lt_debt=[10]), 2025)
    assert (found.value, found.reason) == (None, "total_leases_no_own_amount")


def test_the_gaps_that_say_more_come_before_that_of_an_at_most_record():
    lines = {"lease_noncurrent": signed_line(2025), "lt_debt": {2025: 10}}
    signs = Grid(facts_of(lines), printed=printed(BOUNDED))
    assert "lease_liabilities_not_tagged" in leases(signs, 2025).reason
    empty = grid([BOUNDED], lt_debt=[None], total_assets=[None])
    assert leases(empty, 2025).reason == "no_balance_sheet_figures"


def test_the_ev_with_leases_of_an_at_most_record_is_a_gap():
    sheet = {line: [value] for line, value in BALANCE.items()}
    g = grid([BOUNDED], **sheet)
    m = mk.build_market(company(), quote(), FxBook({}), QUOTE_DAY)
    assert mk.adjusted_ev(g, 2025, m).value is not None
    found = mk.ev_with_leases(g, 2025, m)
    assert found.value is None and "total_leases_no_own_amount" in found.reason


# ---- a recorded zero prints no figure -------------------------------------------------------------


def test_a_zero_has_no_printed_figure(store, pdf):
    row = add(store, pdf, value="0", scale="units", page=2, quotes=[NONE_SAID])
    assert [(p.figure, p.page, p.scale) for p in row.printed] == [(None, 2, None)]
    held = row.as_entry()
    analysis = {"real_estate": {"mixed": False}, "currency": "EUR",
                "recorded": recorded_figures(grid([held]), printed(held), [2025])}
    (table,) = printed_tables(analysis).values()
    (line,) = [x for x in table.splitlines() if x.startswith("| Pasivos por arrendamiento")]
    assert [cell.strip() for cell in line.split("|")][4] == "—"  # «En el informe»


def test_a_zero_may_carry_a_definition(store, pdf):
    said = "No right of use asset is held by the group at all"
    row = add(store, pdf, value="0", scale="units", page=2, quotes=[NONE_SAID], definition=said,
              definition_page=2)
    assert row.definition == said


# ---- the record against the tagged lines ----------------------------------------------------------

DIFFERS = ["total_leases_differ_from_tags"]


@pytest.mark.parametrize("value, codes", [
    ("3000", []), ("3030", []), ("2970", []), ("3031", DIFFERS), ("2969", DIFFERS), ("0", DIFFERS)])
def test_a_record_that_contradicts_the_tagged_lease_lines_is_said(value, codes):
    held = entry("total_leases", 2025, value=value)
    g = grid([held], lease_current=[1000], lease_noncurrent=[2000])
    assert cross_checks(held, g) == codes
    assert recorded_figures(g, printed(held), [2025])["total_leases"]["2025"]["checks"] == codes


def test_nothing_tagged_and_an_at_most_record_are_compared_with_nothing():
    zero = entry("total_leases", 2025, value="0")
    assert cross_checks(zero, grid([zero], lt_debt=[10])) == []
    assert cross_checks(zero, grid([zero], lease_current=[0], lease_noncurrent=[0])) == []
    assert cross_checks(BOUNDED, grid([BOUNDED], lease_noncurrent=[2000])) == []
    assert "no coinciden" in cell_sentence(DIFFERS[0])


# ---- a silent interim balance sheet after a recorded year ----------------------------------------


def interim_market(record, *, signs=False, sheet=None):
    """The interim market of a company whose last year, 2021, tags no lease line and has ``record``."""
    yearly = annual()
    if signs:
        yearly += facts_of({"lease_noncurrent": signed_line(2021)})
    comp = company(printed_measures=printed(record))
    return run(yearly=yearly, comp=comp, sheet=sheet)["market"]


def of_2021(value="500", **more):
    return {**entry("total_leases", 2021, value=value), **more}


@pytest.mark.parametrize("record, signs, why", [
    (of_2021(), False, "lease_untagged_in_interim"),
    (of_2021(), True, "lease_untagged_in_interim"),
    (of_2021("0", at_most="314000000"), False, "total_leases_no_own_amount"),
    (of_2021("0", at_most="314000000"), True, "lease_liabilities_not_tagged")],
    ids=["amount", "amount-with-signs", "at-most", "at-most-with-signs"])
def test_a_silent_interim_keeps_the_lease_gap_of_a_recorded_year(record, signs, why):
    market = interim_market(record, signs=signs)
    assert market["adjusted_ev"]["value"] is not None, market
    found = market["ev_with_leases"]
    assert found["value"] is None and why in found["reason"], found


@pytest.mark.parametrize("record, signs", [
    (of_2021("0"), False), (of_2021("0"), True), ({**of_2021(), "fiscal_year": 2020}, False)],
    ids=["zero", "zero-with-signs", "another-year"])
def test_a_silent_interim_stays_at_zero_after_a_recorded_zero_or_another_year(record, signs):
    market = interim_market(record, signs=signs)
    assert market["ev_with_leases"]["value"] == market["adjusted_ev"]["value"] is not None, market


def test_an_interim_with_its_lease_lines_keeps_them_over_the_record():
    market = interim_market(of_2021(), sheet={**BALANCE, "lease_noncurrent": 40})
    assert market["ev_with_leases"]["value"] is not None, market


# ---- what the guide and the auditors are told ------------------------------------------------------

PLUGIN = Path(__file__).resolve().parent.parent / "plugin"


def flat(path):
    return " ".join((PLUGIN / path).read_text(encoding="utf-8").split())


def test_the_guide_says_what_the_debt_line_holds_and_what_an_ordinary_company_records():
    guide = flat("skills/value-analyst/references/printed-measures.md")
    for words in ("nor inside the debt the engine reads",
                  "record `total_debt` without them",
                  "An ordinary company records only `total_debt` and `total_leases`",
                  "`total_leases_differ_from_tags`"):
        assert words in guide, words


@pytest.mark.parametrize("model", ["sonnet", "opus", "fable"])
def test_the_auditors_know_the_two_records_with_no_amount_on_the_page(model):
    body = flat(f"agents/value-auditor-{model}.md")
    assert ("A `total_leases` of zero prints no figure: does its passage say that there are none?") in body
    assert ("One with `at_most` has no amount of its own: does the page print that line, and does the note "
            "keep from giving that figure as the leases?") in body
