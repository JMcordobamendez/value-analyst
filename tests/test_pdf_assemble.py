"""The assembly of a company's PDF figures: check 3, the statuses, carve-out, interims, the derived lines
and the quarantine (Plan 6, Task 11). ``assemble`` is pure: it reads the stored candidates and the PDF
copies, and returns facts, quarantine rows and a summary; nothing here touches a store."""

import hashlib
import json
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from pdf_support import ACME_TITLES, EN, Line, Page, acme_candidates, acme_statements, make_pdf
from test_pdf_identities import ACME_LINE

from valor.chart import load_ifrs
from valor.model import Fact, Flag, Source, Status
from valor.overrides import Override
from valor.pdf import assemble as asm
from valor.pdf.candidates import load
from valor.pdf.identities import load_checks
from valor.pdf.labels import LabelTable
from valor.store import Company, PdfReport

CHART, MAPPING = load_ifrs()
SIGNS = load_checks(CHART).signs
M = Decimal(10**6)

# the labels Acme prints, and the extra ones some tests print; a cost printed in brackets that the plan
# stores positive has sign -1 (the plan's sign is not the page's)
PRINTED_NEGATIVE = {"Cost of sales", "Operating expenses", "Finance costs", "Income tax"}
EXTRA = {"Net sales": "revenue", "Profit for the year": "net_profit",
         "Effect of exchange rate changes": "fx_effect",
         "Depreciation of property, plant and equipment": "dep_ppe",
         "Amortisation of other intangibles": "amort_other",
         "Total depreciation and amortisation": "da_total"}
SKIP = {"Share capital", "Retained earnings", "Cash at beginning of the year"}  # no line: not read


def _labels(more: dict[str, str] | None = None) -> LabelTable:
    rows = ['version = "test-1"']
    for label, line in {**ACME_LINE, **EXTRA, **(more or {})}.items():
        sign = -1 if label in PRINTED_NEGATIVE else 1
        rows.append(f'[[label]]\nlabel = "{label}"\nlanguage = "en"\nline = "{line}"\nsign = {sign}')
    return LabelTable.load(CHART, text="\n".join(rows))


LABELS = _labels()
EU = Company("pdf:XS0000000000", "Acme Holdings", isin="XS0000000000",
             detail={"source": "pdf", "country": "ES"})
SWISS = Company("pdf:CH0000000000", "Acme Holdings", isin="CH0000000000",
                detail={"source": "pdf", "country": "CH"})


def esef_company(first: int) -> Company:
    reports = {str(y): {"filing": f"esef-{y}", "country": "ES"} for y in range(first, first + 3)}
    return Company("esef:LEI0000000000000000", "Acme Holdings", isin="XS0000000000",
                   detail={"source": "esef_xbrl", "esef": {"reports": reports}})


# ---------------------------------------------------------------------------------------------------
# Building reports


NOTES_TITLE = "Notes to the consolidated financial statements (EUR million)"


def da_note(year: int) -> list[Line]:
    """A note table of depreciation and amortisation that sums to its total (``da_total`` ties)."""
    def values(y):
        d = y - 2020
        return Decimal(50 + 5 * d), Decimal(30 + 2 * d)

    (dep, amort), (dep0, amort0) = values(year), values(year - 1)
    note = dict(table="da")
    return [Line("Depreciation of property, plant and equipment", dep, dep0, role="part", **note),
            Line("Amortisation of other intangibles", amort, amort0, role="part", **note),
            Line("Total depreciation and amortisation", dep + amort, dep0 + amort0, role="total", **note)]


def with_fx(year: int) -> dict[str, list[Line]]:
    """Acme with an exchange-rate effect of -5 and a net change printed before it (the spec's form):
    financing pays 5 less, the change is 25 and the cash still ends 20 up."""
    statements = acme_statements(year)
    flows = []
    for ln in statements["cash_flow"]:
        if ln.label == "Net cash from financing activities":
            ln = replace(ln, current=Decimal(-5), comparative=Decimal(-5))
        elif ln.label == "Net change in cash":
            ln = replace(ln, current=Decimal(25), comparative=Decimal(25))
        flows.append(ln)
        if ln.label == "Net change in cash":
            flows.append(Line("Effect of exchange rate changes", Decimal(-5), Decimal(-5)))
    return {**statements, "cash_flow": flows}


def relabel(statements, old, new, columns=("current", "comparative")):
    """The same figures, ``old`` printed as ``new``."""
    return {name: [replace(ln, label=new) if ln.label == old else ln for ln in lines]
            for name, lines in statements.items()}


def tweak(statements, label, *, current=None, comparative=None):
    out = {}
    for name, lines in statements.items():
        out[name] = [replace(ln, current=ln.current + (current or 0),
                             comparative=ln.comparative + (comparative or 0))
                     if ln.label == label else ln for ln in lines]
    return out


def build(pdf_dir, year, *, statements=None, skip=SKIP, misprint=None, drop=(), extra=(),
          **header) -> tuple[PdfReport, list[tuple[str, dict]]]:
    """Acme's report of ``year`` as the store keeps it: the PDF under ``pdf_dir/<sha256>.pdf``, the
    report row and its candidate bodies. ``misprint`` maps (label, column) to a printed text the page
    does not show; ``drop`` lists (label, column) never read; ``extra`` are more candidate bodies."""
    statements = statements or acme_statements(year)
    order = [name for name in ("income", "balance", "cash_flow", "notes") if name in statements]
    pdf_pages = {name: n + 2 for n, name in enumerate(order)}
    titles = {**ACME_TITLES, "notes": NOTES_TITLE}
    kind = header.get("kind", "annual")
    years = (year, year - 1)
    pages = [Page("Acme Holdings annual report", (), years=None, note="Annual report and accounts.")]
    for name in order:
        rows = tuple((ln.label, ln.current, ln.comparative) for ln in statements[name])
        pages.append(Page(titles[name], rows, footer=str(pdf_pages[name] - 1), years=years))
    pdf_dir.mkdir(parents=True, exist_ok=True)
    scratch = make_pdf(pdf_dir / "scratch.pdf", pages, EN)
    sha = hashlib.sha256(scratch.read_bytes()).hexdigest()
    path = scratch.rename(pdf_dir / f"{sha}.pdf")
    bodies = []
    for name in order:
        for ln in statements[name]:
            for column, value, cyear in (("current", ln.current, year),
                                         ("comparative", ln.comparative, year - 1)):
                if value is None or ln.label in skip or (ln.label, column) in drop:
                    continue
                body = {"id": f"c{len(bodies) + 1}", "statement": name, "label": ln.label,
                        "printed": (misprint or {}).get((ln.label, column), EN.render(value)),
                        "column": column, "year": cyear, "page": pdf_pages[name],
                        "scale": "millions", "currency": "EUR"}
                if ln.table:
                    body.update(table=ln.table, role=ln.role, in_total=ln.in_total)
                bodies.append(body)
    bodies.extend(extra)
    doc = acme_candidates(path, year, candidates=bodies, **header)
    doc["report"]["statements"] = {name: {"printed_page": page - 1, "pdf_page": page}
                                   for name, page in pdf_pages.items()}
    check = pdf_dir / f"{sha}.json"
    check.write_text(json.dumps(doc), encoding="utf-8")
    load(check)  # the file is one pdf-import would take
    r = doc["report"]
    report = PdfReport(company_id="", report_id=sha, kind=kind, fiscal_year=year,
                       period_end=r["period_end"], months=r["months"], language="en",
                       carve_out=r.get("carve_out", False), url="", file_name=path.name,
                       published=r["published"], header=r, imported_at="2026-11-17T00:00:00")
    return report, [(b["id"], b) for b in bodies]


def interim(pdf_dir, year, *, end_month=6, **kw):
    """Acme's half-year report: six months to the end of ``end_month``, against the same months before."""
    start_month = end_month - 5
    end_day = 30 if end_month in (6, 9, 11, 4) else 31

    def span(y):
        return {"period_start": f"{y}-{start_month:02d}-01", "period_end": f"{y}-{end_month:02d}-{end_day}"}

    return build(pdf_dir, year, kind="interim", months=6, **span(year),
                 comparative=span(year - 1), published=f"{year}-{end_month:02d}-28", **kw)


def run(reports, pdf_dir, company=EU, **kw) -> asm.Assembled:
    kw.setdefault("labels", LABELS)
    kw.setdefault("overrides", ())
    return asm.assemble(company, reports, pdf_dir, chart=CHART, mapping=MAPPING, **kw)


def facts_of(out, line, year, *, interim=False) -> list[Fact]:
    return [f for f in out.facts if f.line_item == line and f.fiscal_year == year
            and (Flag.INTERIM in f.flags) == interim]


def one(out, line, year, **kw) -> Fact:
    found = facts_of(out, line, year, **kw)
    assert len(found) == 1, found
    return found[0]


def revenue(year: int) -> Decimal:
    return Decimal(1000 + 50 * (year - 2020)) * M


def held_back(out, line, year, **kw) -> set[tuple[str, int]]:
    """(printed, page) of the readings of a figure that passed every check but that no check covers: since
    the final review (finding 6) it is quarantined as no_check, so a test of another check finds it there
    (a row alone on its statement, as Acme's minorities, is covered by nothing)."""
    fact = one(out, line, year, **kw)
    assert (fact.status, fact.value, fact.reason) == (Status.UNVERIFIED, None, "pdf_check_failed:no_check")
    rows = [q for q in out.quarantine if q.line_item == line and q.body.get("year") == year]
    assert rows and {q.check_failed for q in rows} == {"no_check"}
    return {(q.body["printed"], q.body["page"]) for q in rows}


def esef(year: int, *, own: bool, drop=(), change=None, statements=None) -> list[Fact]:
    """Official ESEF figures of Acme for ``year`` (an own year, or the comparative of the first report),
    in the plan's sign, from the same statements the PDFs print; ``change`` adds to a line's value."""
    out = []
    for lines in (statements or acme_statements(year)).values():
        for ln in lines:
            line = {**ACME_LINE, **EXTRA}.get(ln.label)
            if line is None or line in drop or ln.label not in ACME_LINE and line == "revenue":
                continue
            value = ln.current * M
            if ln.label in PRINTED_NEGATIVE:
                value = -value
            value += (change or {}).get(line, 0)
            flow = CHART.line(line).kind == "flow"
            out.append(Fact("esef:LEI0000000000000000", line, year, f"{year}-12-31", Source.ESEF_XBRL,
                            Status.OFFICIAL, period_start=f"{year}-01-01" if flow else None,
                            value=value, unit="EUR", currency="EUR", document=f"esef-{year + (not own)}",
                            detail={} if own else {"fiscal_year_derived": True}))
    return out


def fx_esef(year, *, own):
    """The ESEF figures of the Acme with an exchange-rate effect: its net change is after the effect."""
    facts = esef(year, own=own, statements=with_fx(year))
    return [replace(f, value=Decimal(20) * M) if f.line_item == "net_change_cash" else f for f in facts]


# ---------------------------------------------------------------------------------------------------
# Check 2 and the statuses without ESEF


def test_three_consecutive_reports_give_checked_years_and_a_single_last_year(tmp_path):
    out = run([build(tmp_path, y) for y in (2022, 2023, 2024)], tmp_path)
    for year in (2022, 2023):
        fact = one(out, "revenue", year)
        assert fact.status == Status.PDF_CHECKED_PARTIAL and fact.value == revenue(year)
        assert fact.source == Source.PDF and fact.detail["esef_overlap"] == "no_esef_report"
    last = one(out, "revenue", 2024)
    assert last.status == Status.PDF_SINGLE and last.detail["check2"] == "no_next_report"
    oldest = one(out, "revenue", 2021)  # only the comparative of the first report: nothing pairs it
    assert oldest.status == Status.PDF_SINGLE and oldest.detail["check2"] == "comparative_only"
    assert not [f for f in out.facts if f.status == Status.PDF_CHECKED]
    assert out.summary["years"]["2023"]["statuses"]["pdf_checked_partial"] > 0


def test_a_report_n_plus_1_upgrades_pdf_single_to_pdf_checked(tmp_path):
    first, esef_facts = esef_company(2025), esef(2024, own=False) + esef(2025, own=True)
    reports = [build(tmp_path, y) for y in (2022, 2023)]
    before = run(reports, tmp_path, first, esef_facts=esef_facts)
    assert one(before, "revenue", 2023).status == Status.PDF_SINGLE
    after = run(reports + [build(tmp_path, 2024)], tmp_path, first, esef_facts=esef_facts)
    assert one(after, "revenue", 2023).status == Status.PDF_CHECKED
    assert one(after, "revenue", 2023).detail["esef_overlap"] == "design"
    assert one(after, "revenue", 2024).status == Status.PDF_CHECKED


def test_a_swiss_company_never_gets_pdf_checked(tmp_path):
    out = run([build(tmp_path, y) for y in (2022, 2023, 2024)], tmp_path, SWISS)
    fact = one(out, "revenue", 2023)
    assert fact.status == Status.PDF_CHECKED_PARTIAL and fact.detail["esef_overlap"] == "not_applicable"
    assert not [f for f in out.facts if f.status == Status.PDF_CHECKED]


def test_an_eu_company_without_an_esef_report_is_partial_with_the_reason(tmp_path):
    out = run([build(tmp_path, y) for y in (2023, 2024)], tmp_path)
    passed = [f for f in out.facts if f.fiscal_year == 2023 and f.value is not None]
    assert passed and not [f for f in out.facts if f.status == Status.PDF_CHECKED]
    assert {f.detail["esef_overlap"] for f in passed if f.status == Status.PDF_CHECKED_PARTIAL
            and not f.detail.get("not_converted")} == {"no_esef_report"}
    # a net change left before the exchange-rate effect (Acme prints none) is never compared at all
    assert one(out, "net_change_cash", 2023).detail["esef_overlap"] == "not_compared"


def test_a_mismatch_with_the_comparative_of_the_next_report_quarantines_both_readings(tmp_path):
    # report 2024 prints a 2023 revenue (and so an operating profit) one million above report 2023's
    later = tweak(tweak(acme_statements(2024), "Revenue", comparative=1), "Operating profit",
                  comparative=1)
    reports = [build(tmp_path, 2023), build(tmp_path, 2024, statements=later)]
    out = run(reports, tmp_path)
    fact = one(out, "revenue", 2023)
    assert (fact.status, fact.value, fact.reason) == (Status.UNVERIFIED, None,
                                                       "pdf_check_failed:comparative")
    rows = [q for q in out.quarantine if q.line_item == "revenue" and q.body["year"] == 2023]
    assert {q.report_id for q in rows} == {reports[0][0].report_id, reports[1][0].report_id}
    assert {q.check_failed for q in rows} == {"comparative"}


# ---------------------------------------------------------------------------------------------------
# Check 3, the ESEF overlap


def test_check_3_passes_when_the_last_pre_esef_year_matches_the_first_esef_comparative(tmp_path):
    reports = [build(tmp_path, y) for y in (2019, 2020, 2021)]
    out = run(reports, tmp_path, esef_company(2020),
              esef_facts=esef(2019, own=False) + esef(2020, own=True))
    fact = one(out, "revenue", 2019)
    assert fact.status == Status.PDF_CHECKED and fact.detail["esef_overlap"] == "direct"
    later = one(out, "revenue", 2020)  # a year ESEF reports itself: the PDF only fills it
    assert later.status == Status.PDF_CHECKED_PARTIAL and later.detail["esef_overlap"] == "esef_year"


def test_a_year_that_shares_the_layout_of_a_passing_check_3_is_checked_by_design(tmp_path):
    reports = [build(tmp_path, y) for y in (2018, 2019)]
    out = run(reports, tmp_path, esef_company(2020), esef_facts=esef(2019, own=False))
    fact = one(out, "revenue", 2018)
    assert fact.status == Status.PDF_CHECKED and fact.detail["esef_overlap"] == "design"
    assert fact.detail["esef_vouched"] == {"year": 2019, "direct": False}


def _layouts(tmp_path, labels: dict[int, str]):
    """One report a year, revenue printed under the label of the year."""
    out = []
    for year, label in labels.items():
        statements = acme_statements(year)
        out.append(build(tmp_path, year, statements=relabel(statements, "Revenue", label)))
    return out


def test_check_3_failing_leaves_the_years_that_share_the_layout_unverified(tmp_path):
    reports = _layouts(tmp_path, {2016: "Net sales", 2017: "Net sales", 2018: "Revenue",
                                  2019: "Revenue"})
    wrong = esef(2019, own=False, change={"revenue": 7 * M})
    out = run(reports, tmp_path, esef_company(2020), esef_facts=wrong)
    for year in (2017, 2018, 2019):  # 2017 is printed «Revenue» as the comparative of 2018
        fact = one(out, "revenue", year)
        assert (fact.status, fact.reason) == (Status.UNVERIFIED, "pdf_check_failed:esef_overlap")
    kept = one(out, "revenue", 2016)  # «Net sales» in both of its reports: another layout
    assert kept.status == Status.PDF_CHECKED_PARTIAL and kept.detail["esef_overlap"] == "other_layout"
    assert one(out, "total_assets", 2019).status == Status.PDF_CHECKED  # line by line
    assert {q.check_failed for q in out.quarantine if q.line_item == "revenue"} == {"esef_overlap"}


def test_check_3_failing_with_an_indistinguishable_layout_leaves_every_pdf_year_unverified(tmp_path):
    reports = _layouts(tmp_path, {2016: "Net sales", 2019: "Revenue", 2020: "Net sales"})
    wrong = esef(2019, own=False, change={"revenue": 7 * M}) + esef(2020, own=True)
    out = run(reports, tmp_path, esef_company(2020), esef_facts=wrong)
    revenue_facts = [f for f in out.facts if f.line_item == "revenue"]
    assert {f.fiscal_year for f in revenue_facts} == {2015, 2016, 2018, 2019, 2020}
    assert {(f.status, f.reason) for f in revenue_facts} == {
        (Status.UNVERIFIED, "pdf_check_failed:esef_overlap")}


def test_a_year_with_another_layout_is_partial_not_checked(tmp_path):
    reports = _layouts(tmp_path, {2017: "Net sales", 2018: "Net sales", 2019: "Revenue"})
    out = run(reports, tmp_path, esef_company(2020), esef_facts=esef(2019, own=False))
    assert one(out, "revenue", 2019).status == Status.PDF_CHECKED
    for year in (2017, 2018):  # 2018: «Net sales» in its own report, «Revenue» in the next one
        fact = one(out, "revenue", year)
        assert fact.status == Status.PDF_CHECKED_PARTIAL
        assert fact.detail["esef_overlap"] == "other_layout"


def test_a_line_the_esef_comparative_does_not_tag_is_partial_not_checked(tmp_path):
    reports = [build(tmp_path, y) for y in (2018, 2019)]
    out = run(reports, tmp_path, esef_company(2020), esef_facts=esef(2019, own=False, drop={"cfo"}))
    fact = one(out, "cfo", 2018)
    assert fact.status == Status.PDF_CHECKED_PARTIAL and fact.detail["esef_overlap"] == "not_compared"
    assert one(out, "cfi", 2018).status == Status.PDF_CHECKED


def test_the_last_pre_esef_year_line_the_esef_comparative_does_not_tag_is_single_with_its_reason(
        tmp_path):
    out = run([build(tmp_path, 2019)], tmp_path, esef_company(2020),
              esef_facts=esef(2019, own=False, drop={"cfo"}))
    fact = one(out, "cfo", 2019)
    assert fact.status == Status.PDF_SINGLE
    assert fact.detail["check2"] == "esef_comparative_untagged"


def test_the_placeholders_of_a_year_before_the_first_esef_report_do_not_make_it_an_esef_year(tmp_path):
    # a real fetch stores every line of a year no report presents as missing/no_filing_for_year, not as
    # a comparative: that year is still the last before the first ESEF report, and check 3 runs on it
    holes = [Fact("esef:LEI0000000000000000", f.line_item, 2019, f.period_end, Source.ESEF_XBRL,
                  Status.MISSING, period_start=f.period_start, reason="no_filing_for_year")
             for f in esef(2019, own=True)]
    wrong = esef(2019, own=False, change={"revenue": 7 * M}) + holes
    out = run([build(tmp_path, 2019)], tmp_path, esef_company(2020), esef_facts=wrong)
    assert (out.summary["check3"]["year"], out.summary["check3"]["lines"]["revenue"]) == (2019, "fail")
    assert one(out, "revenue", 2019).reason == "pdf_check_failed:esef_overlap"


def test_a_mismatch_against_the_first_esef_comparative_is_esef_overlap_never_restated(tmp_path):
    wrong = esef(2019, own=False, change={"revenue": 7 * M})
    out = run([build(tmp_path, 2019)], tmp_path, esef_company(2020), esef_facts=wrong)
    fact = one(out, "revenue", 2019)
    assert (fact.status, fact.reason) == (Status.UNVERIFIED, "pdf_check_failed:esef_overlap")
    assert Flag.RESTATED not in fact.flags and not fact.detail.get("restated")
    assert [q.check_failed for q in out.quarantine if q.line_item == "revenue"
            and q.body["year"] == 2019] == ["esef_overlap"]


def test_a_note_only_year_filled_from_the_pdf_is_partial_with_esef_year(tmp_path):
    reports = [build(tmp_path, y, statements={**acme_statements(y), "notes": da_note(y)})
               for y in (2020, 2021)]
    official = [f for f in esef(2020, own=True) + esef(2021, own=True)]  # no da_total tagged
    out = run(reports, tmp_path, esef_company(2020), esef_facts=official)
    fact = one(out, "dep_ppe", 2020)
    assert fact.status == Status.PDF_CHECKED_PARTIAL and fact.detail["esef_overlap"] == "esef_year"


def test_a_note_table_that_ties_to_the_official_figure_counts_as_check_3(tmp_path):
    reports = [build(tmp_path, y, statements={**acme_statements(y), "notes": da_note(y)})
               for y in (2020, 2021)]
    da = Fact("esef:LEI0000000000000000", "da_total", 2020, "2020-12-31", Source.ESEF_XBRL,
              Status.OFFICIAL, period_start="2020-01-01", value=Decimal(80) * M, unit="EUR",
              currency="EUR", document="esef-2020")
    out = run(reports, tmp_path, esef_company(2020), esef_facts=esef(2020, own=True) + [da])
    fact = one(out, "dep_ppe", 2020)
    assert fact.status == Status.PDF_CHECKED and fact.detail["esef_overlap"] == "tied_to_official"
    assert one(out, "dep_ppe", 2021).detail.get("esef_overlap") != "tied_to_official"
    assert one(out, "da_total", 2020).value == Decimal(80) * M  # the note total that ties stands


def test_no_pre_esef_year_in_the_pdfs_gives_partial_no_overlap_year(tmp_path):
    reports = [build(tmp_path, y) for y in (2016, 2017)]
    out = run(reports, tmp_path, esef_company(2020), esef_facts=esef(2019, own=False))
    fact = one(out, "revenue", 2016)
    assert fact.status == Status.PDF_CHECKED_PARTIAL and fact.detail["esef_overlap"] == "no_overlap_year"


def test_a_pass_of_check_3_says_which_year_it_vouches_for_directly(tmp_path):
    reports = [build(tmp_path, y) for y in (2017, 2018, 2019, 2020)]
    out = run(reports, tmp_path, esef_company(2020),
              esef_facts=esef(2019, own=False) + esef(2020, own=True))
    assert one(out, "revenue", 2019).detail["esef_vouched"] == {"year": 2019, "direct": True}
    for year in (2017, 2018):
        assert one(out, "revenue", year).detail["esef_vouched"] == {"year": 2019, "direct": False}
    assert "esef_vouched" not in one(out, "revenue", 2020).detail
    assert out.summary["check3"]["year"] == 2019


def test_the_last_pre_esef_year_is_checked_directly_by_the_first_esef_comparative_without_a_second_pdf_report(
        tmp_path):
    out = run([build(tmp_path, 2019)], tmp_path, esef_company(2020), esef_facts=esef(2019, own=False))
    fact = one(out, "revenue", 2019)
    assert fact.status == Status.PDF_CHECKED and fact.detail["esef_overlap"] == "direct"
    assert fact.detail["check2"] == "esef_comparative" and fact.detail["check2_is_check3"] is True
    assert out.summary["years"]["2019"]["check2_is_check3"] is True


# ---------------------------------------------------------------------------------------------------
# The net change of cash, after the exchange-rate effect


def test_a_net_change_declared_before_fx_is_stored_after_fx_with_the_printed_value_in_as_printed(
        tmp_path):
    out = run([build(tmp_path, 2024, statements=with_fx(2024))], tmp_path)
    fact = one(out, "net_change_cash", 2024)
    assert fact.value == Decimal(20) * M and fact.value is not None
    assert fact.detail["as_printed"] == str(Decimal(25) * M)
    assert fact.detail["net_change_includes_fx"] is False
    assert one(out, "fx_effect", 2024).value == Decimal(-5) * M


def test_check_3_compares_the_converted_net_change_directly_with_the_esef_one(tmp_path):
    out = run([build(tmp_path, 2019, statements=with_fx(2019))], tmp_path, esef_company(2020),
              esef_facts=fx_esef(2019, own=False))
    fact = one(out, "net_change_cash", 2019)
    assert fact.status == Status.PDF_CHECKED and fact.detail["esef_overlap"] == "direct"
    assert fact.value == Decimal(20) * M


def test_a_net_change_before_fx_without_a_read_fx_effect_is_not_converted_and_is_not_compared(tmp_path):
    unread = {("Effect of exchange rate changes", "current"), ("Effect of exchange rate changes",
                                                               "comparative")}
    reports = [build(tmp_path, y, statements=with_fx(y), drop=unread) for y in (2018, 2019)]
    out = run(reports, tmp_path, esef_company(2020), esef_facts=fx_esef(2019, own=False))
    for year in (2018, 2019):
        fact = one(out, "net_change_cash", year)
        assert fact.detail["not_converted"] == "no_fx_effect" and fact.value == Decimal(25) * M
    assert one(out, "net_change_cash", 2018).status == Status.PDF_CHECKED_PARTIAL
    assert one(out, "net_change_cash", 2018).detail["esef_overlap"] == "not_compared"
    assert one(out, "net_change_cash", 2019).status == Status.PDF_SINGLE  # nothing compared it


# ---------------------------------------------------------------------------------------------------
# A figure read twice in one report


def _profit_twice(year, delta=0):
    statements = acme_statements(year)
    net = next(ln for ln in statements["income"] if ln.label == "Net profit")
    flows = [Line("Profit for the year", net.current + delta, net.comparative), *statements["cash_flow"]]
    return {**statements, "cash_flow": flows}


def test_the_same_figure_twice_in_a_report_is_one_figure_with_its_twin_in_also_read(tmp_path):
    out = run([build(tmp_path, 2024, statements=_profit_twice(2024))], tmp_path)
    fact = one(out, "net_profit", 2024)
    assert fact.value is not None and fact.detail["statement"] == "income"
    twins = fact.detail["also_read"]
    assert [(t["statement"], t["label"]) for t in twins] == [("cash_flow", "Profit for the year")]
    assert fact.detail["checks"]["1"] == ["twin"]  # the agreeing twin is its cross-check


def test_two_readings_that_disagree_quarantine_both(tmp_path):
    out = run([build(tmp_path, 2024, statements=_profit_twice(2024, delta=1))], tmp_path)
    fact = one(out, "net_profit", 2024)
    assert (fact.status, fact.value, fact.reason) == (Status.UNVERIFIED, None,
                                                       "pdf_check_failed:duplicate_disagrees")
    rows = [q for q in out.quarantine if q.line_item == "net_profit" and q.body["year"] == 2024]
    assert len(rows) == 2 and {q.check_failed for q in rows} == {"duplicate_disagrees"}


# ---------------------------------------------------------------------------------------------------
# The derived lines


def test_gross_profit_is_derived_in_a_pdf_year_from_two_checked_figures_and_is_checked(tmp_path):
    report = build(tmp_path, 2019)
    out = run([report], tmp_path, esef_company(2020), esef_facts=esef(2019, own=False))
    fact = one(out, "gross_profit", 2019)
    assert fact.status == Status.PDF_CHECKED and fact.source == Source.PDF
    assert fact.value == revenue(2019) - revenue(2019) * 6 / 10
    assert set(fact.detail["components"]) == {"revenue", "cost_of_sales"}
    assert fact.detail["derived"] and fact.detail["esef_overlap"] == "direct"
    assert fact.detail["report"] == report[0].report_id


def test_a_line_derived_from_a_partial_input_is_partial_and_names_why_in_esef_overlap(tmp_path):
    reports = [build(tmp_path, y) for y in (2018, 2019)]
    out = run(reports, tmp_path, esef_company(2020),
              esef_facts=esef(2019, own=False, drop={"cost_of_sales"}))
    assert one(out, "revenue", 2018).status == Status.PDF_CHECKED
    assert one(out, "cost_of_sales", 2018).status == Status.PDF_CHECKED_PARTIAL
    fact = one(out, "gross_profit", 2018)
    assert fact.status == Status.PDF_CHECKED_PARTIAL and fact.detail["esef_overlap"] == "not_compared"


def test_a_derived_line_is_not_a_reading_so_it_covers_no_identity_and_no_cross_check(tmp_path):
    out = run([build(tmp_path, 2024)], tmp_path)
    derived = one(out, "gross_profit", 2024)
    assert derived.detail["derived"] and "checks" not in derived.detail
    for line in ("revenue", "cost_of_sales"):
        assert "is_gross_profit" not in one(out, line, 2024).detail["checks"]["1"]
    assert not [q for q in out.quarantine if q.line_item == "gross_profit"]


def test_a_quarantined_input_leaves_the_line_without_a_derived_figure_and_says_why(tmp_path):
    out = run([build(tmp_path, 2024, misprint={("Cost of sales", "current"): "(601)"})], tmp_path)
    cost = one(out, "cost_of_sales", 2024)
    assert (cost.status, cost.reason) == (Status.UNVERIFIED, "pdf_check_failed:text_lookup")
    fact = one(out, "gross_profit", 2024)
    # the misprinted cost leaves the EBIT table with a row unread, so no check covers the revenue either:
    # it is quarantined as no_check (final review, finding 6) and is the first input the line misses
    assert (fact.status, fact.value, fact.reason) == (Status.MISSING, None, "component_unusable:revenue")
    assert one(out, "revenue", 2024).reason == "pdf_check_failed:no_check"


def test_the_derived_figure_of_a_carve_out_or_interim_year_keeps_the_flags_and_the_period(tmp_path):
    out = run([build(tmp_path, 2019, kind="prospectus", carve_out=True)], tmp_path)
    assert Flag.CARVE_OUT in one(out, "gross_profit", 2019).flags
    half = run([interim(tmp_path / "h", 2024)], tmp_path / "h")
    fact = one(half, "gross_profit", 2024, interim=True)
    assert Flag.INTERIM in fact.flags and fact.period_start == "2024-01-01"
    assert fact.period_end == "2024-06-30"
    assert (fact.detail["months"], fact.detail["form"]) == (6, "pdf-interim")


# ---------------------------------------------------------------------------------------------------
# The quarantine and the labels


def test_a_candidate_that_fails_check_0_is_quarantined_and_its_year_line_unverified(tmp_path):
    out = run([build(tmp_path, 2024, misprint={("Revenue", "current"): "1,201"})], tmp_path)
    fact = one(out, "revenue", 2024)
    assert (fact.status, fact.value, fact.reason) == (Status.UNVERIFIED, None,
                                                       "pdf_check_failed:text_lookup")
    assert fact.page == 2 and fact.label == "Revenue"
    # the other column is another figure: it passes check 0, but the EBIT table holds the unread 2024 row,
    # so no check covers it and it is quarantined as no_check, not as text_lookup (final review, finding 6)
    other = [q.check_failed for q in out.quarantine if q.line_item == "revenue" and q.body["year"] == 2023]
    assert other == ["no_check"]


def test_the_quarantined_candidate_keeps_its_body_and_the_failing_check(tmp_path):
    report, bodies = build(tmp_path, 2024, misprint={("Revenue", "current"): "1,201"})
    out = run([(report, bodies)], tmp_path)
    body = next(b for _, b in bodies if b["label"] == "Revenue" and b["column"] == "current")
    row = next(q for q in out.quarantine if q.cid == body["id"])
    assert (row.report_id, row.line_item, row.check_failed) == (report.report_id, "revenue",
                                                                "text_lookup")
    assert row.body == body and "value_not_in_row" in row.why


def test_an_unmapped_label_goes_to_the_quarantine_and_the_summary_and_is_no_fact(tmp_path):
    report, bodies = build(tmp_path, 2024, skip=SKIP - {"Share capital"})
    out = run([(report, bodies)], tmp_path)
    rows = [q for q in out.quarantine if q.check_failed == "label_not_mapped"]
    assert {q.body["label"] for q in rows} == {"Share capital"} and len(rows) == 2
    assert {q.line_item for q in rows} == {None}
    assert sorted(e["cid"] for e in out.summary["label_not_mapped"]) == sorted(q.cid for q in rows)
    assert {e["label"] for e in out.summary["label_not_mapped"]} == {"Share capital"}
    assert not [f for f in out.facts if f.label == "Share capital"]


def test_two_unmapped_labels_in_one_report_do_not_collide(tmp_path):
    report, bodies = build(tmp_path, 2024, skip=SKIP - {"Share capital", "Retained earnings"})
    out = run([(report, bodies)], tmp_path)
    rows = [q for q in out.quarantine if q.check_failed == "label_not_mapped"]
    assert len(rows) == 4 and len({q.cid for q in rows}) == 4
    assert len(out.summary["label_not_mapped"]) == 4
    assert not [f for f in out.facts if f.label in ("Share capital", "Retained earnings")]


def test_a_label_override_maps_the_row_marks_it_j_and_names_the_override(tmp_path):
    statements = relabel(acme_statements(2024), "Revenue", "Sales of goods")
    report = build(tmp_path, 2024, statements=statements)
    override = Override(7, EU.company_id, "label", "Sales of goods", "revenue", date(2000, 1, 1),
                        date(2100, 12, 31), "printed as sales of goods", "2026-11-17", sign=1)
    out = run([report], tmp_path, overrides=[override])
    fact = one(out, "revenue", 2024)
    assert fact.value == revenue(2024) and Flag.JUDGEMENT in fact.flags
    assert fact.detail["override_id"] == 7
    without = run([report], tmp_path)
    assert not facts_of(without, "revenue", 2024)


def test_two_label_overrides_that_disagree_quarantine_the_row_never_crash(tmp_path):
    statements = relabel(acme_statements(2024), "Revenue", "Sales of goods")
    report = build(tmp_path, 2024, statements=statements)
    overrides = [Override(n, EU.company_id, "label", "Sales of goods", line, date(2000, 1, 1),
                          date(2100, 12, 31), "why", "2026-11-17") for n, line in
                 ((7, "revenue"), (8, "other_operating"))]
    out = run([report], tmp_path, overrides=overrides)
    rows = [q for q in out.quarantine if q.body["label"] == "Sales of goods"]
    assert {q.check_failed for q in rows} == {"label_override_conflict"} and len(rows) == 2
    assert not facts_of(out, "revenue", 2024)


def test_a_label_override_of_a_continuing_only_profit_to_net_profit_quarantines_the_row(tmp_path):
    # an override stored before add_override refused it: the reading is refused, never the profit for the year
    statements = relabel(acme_statements(2024), "Net profit", "Profit from continuing operations")
    report = build(tmp_path, 2024, statements=statements)
    override = Override(7, EU.company_id, "label", "Profit from continuing operations", "net_profit",
                        date(2000, 1, 1), date(2100, 12, 31), "why", "2026-11-17")
    out = run([report], tmp_path, overrides=[override])
    rows = [q for q in out.quarantine if q.body["label"] == "Profit from continuing operations"]
    assert {q.check_failed for q in rows} == {"label_override_continuing"} and len(rows) == 2
    assert not [f for f in facts_of(out, "net_profit", 2024) if f.value is not None]


# ---------------------------------------------------------------------------------------------------
# Carve-out, interims, and a year read twice


def test_a_prospectus_with_carve_out_marks_its_years_and_its_check_2_is_the_first_standalone_comparative(
        tmp_path):
    reports = [build(tmp_path, 2019, kind="prospectus", carve_out=True), build(tmp_path, 2020)]
    out = run(reports, tmp_path)
    for year in (2018, 2019):
        assert Flag.CARVE_OUT in one(out, "revenue", year).flags
    assert Flag.CARVE_OUT not in one(out, "revenue", 2020).flags
    assert one(out, "revenue", 2019).status == Status.PDF_CHECKED_PARTIAL
    assert out.summary["years"]["2019"]["carve_out"] is True
    assert out.summary["years"]["2020"]["carve_out"] is False


def test_a_carve_out_year_without_the_first_standalone_report_is_pdf_single(tmp_path):
    out = run([build(tmp_path, 2019, kind="prospectus", carve_out=True)], tmp_path)
    fact = one(out, "revenue", 2019)
    assert fact.status == Status.PDF_SINGLE and Flag.CARVE_OUT in fact.flags


def test_an_interim_report_is_flagged_interim_and_carries_months_filed_form_and_period_start(tmp_path):
    report = interim(tmp_path, 2024)
    out = run([report], tmp_path)
    fact = one(out, "revenue", 2024, interim=True)
    assert Flag.INTERIM in fact.flags and fact.period_start == "2024-01-01"
    assert fact.period_end == "2024-06-30"
    assert fact.detail["months"] == 6 and fact.detail["filed"] == "2024-06-28"
    assert fact.detail["form"] == "pdf-interim" and fact.detail["fiscal_year"] == 2024
    assert fact.detail["report"] == report[0].report_id
    balance = one(out, "total_assets", 2024, interim=True)
    assert balance.period_start is None and Flag.INTERIM in balance.flags


def test_an_interim_that_passes_check_2_is_partial_and_one_without_the_previous_year_is_single(tmp_path):
    alone = run([interim(tmp_path / "a", 2025)], tmp_path / "a")
    assert one(alone, "revenue", 2025, interim=True).status == Status.PDF_SINGLE
    both = run([interim(tmp_path, 2024), interim(tmp_path, 2025)], tmp_path)
    for year in (2024, 2025):  # a pair that matches vouches for the current figures of both reports
        fact = one(both, "revenue", year, interim=True)
        assert fact.status == Status.PDF_CHECKED_PARTIAL
        assert fact.detail["esef_overlap"] == "not_applicable_interim"


def test_an_interim_never_reaches_pdf_checked_even_when_both_reports_are_present(tmp_path):
    reports = [interim(tmp_path, 2019), interim(tmp_path, 2020), build(tmp_path, 2019),
               build(tmp_path, 2020)]
    out = run(reports, tmp_path, esef_company(2020),
              esef_facts=esef(2019, own=False) + esef(2020, own=True))
    assert one(out, "revenue", 2019).status == Status.PDF_CHECKED  # the annual one can
    halves = [f for f in out.facts if Flag.INTERIM in f.flags]
    assert halves and not [f for f in halves if f.status == Status.PDF_CHECKED]


def test_an_interim_and_the_annual_of_the_same_close_are_two_facts_not_a_collision(tmp_path):
    reports = [build(tmp_path, 2024), interim(tmp_path, 2024, end_month=12)]
    out = run(reports, tmp_path)
    flows = [f for f in out.facts if f.line_item == "revenue" and f.period_end == "2024-12-31"]
    assert sorted(f.period_start for f in flows) == ["2024-01-01", "2024-07-01"]
    keys = [(f.line_item, f.period_start, f.period_end, f.document) for f in out.facts]
    assert len(keys) == len(set(keys))
    assert len([f for f in out.facts if f.line_item == "total_assets"
                and f.period_end == "2024-12-31"]) == 2


def test_a_year_in_two_reports_takes_the_most_recent_and_keeps_the_other_as_also_read(tmp_path):
    older, newer = build(tmp_path, 2023), build(tmp_path, 2024)
    out = run([newer, older], tmp_path)  # the order they come in does not matter
    fact = one(out, "revenue", 2023)
    assert fact.document == newer[0].report_id and fact.detail["column"] == "comparative"
    assert [(t["report"], t["column"]) for t in fact.detail["also_read"]] == [
        (older[0].report_id, "current")]


def test_the_same_inputs_give_the_same_output(tmp_path):
    reports = [build(tmp_path, y) for y in (2018, 2019)]
    kw = dict(esef_facts=esef(2019, own=False))
    first = run(reports, tmp_path, esef_company(2020), **kw)
    second = run(list(reversed(reports)), tmp_path, esef_company(2020), **kw)
    assert first.facts == second.facts and first.quarantine == second.quarantine
    assert first.summary == second.summary


@pytest.mark.parametrize("bad", ["—", "1.2.3"])
def test_a_figure_that_is_not_a_number_is_quarantined_as_printed(tmp_path, bad):
    out = run([build(tmp_path, 2024, misprint={("Revenue", "current"): bad})], tmp_path)
    fact = one(out, "revenue", 2024)
    assert (fact.status, fact.reason) == (Status.UNVERIFIED, "pdf_check_failed:printed")
    rows = [q for q in out.quarantine if q.line_item == "revenue" and q.body["year"] == 2024]
    assert [q.check_failed for q in rows] == ["printed"]


# ---------------------------------------------------------------------------------------------------
# Fix round 1: what the review found


def _together(tmp_path, *parts):
    """Reports built apart (two PDFs of one year) and gathered in one PDF folder."""
    for part in parts:
        for pdf in (tmp_path / part).glob("*.pdf"):
            pdf.rename(tmp_path / pdf.name)
    return tmp_path


@pytest.mark.parametrize("column", ["current", "comparative"])
def test_two_reports_of_one_period_that_disagree_quarantine_every_reading(tmp_path, column):
    # two reports of 2024 and no 2025 one: nothing pairs them, yet they say two things of one year
    year = 2024 if column == "current" else 2023
    other = tweak(tweak(acme_statements(2024), "Revenue", **{column: 1}), "Operating profit",
                  **{column: 1})
    a = build(tmp_path / "a", 2024)
    b = build(tmp_path / "b", 2024, statements=other, published="2025-05-01")
    out = run([a, b], _together(tmp_path, "a", "b"))
    fact = one(out, "revenue", year)
    assert (fact.status, fact.value, fact.reason) == (Status.UNVERIFIED, None,
                                                       "pdf_check_failed:duplicate_disagrees")
    rows = [q for q in out.quarantine if q.line_item == "revenue" and q.body["year"] == year]
    assert {q.report_id for q in rows} == {a[0].report_id, b[0].report_id}
    assert {q.check_failed for q in rows} == {"duplicate_disagrees"}


def test_two_reports_of_one_period_that_agree_are_one_figure(tmp_path):
    a = build(tmp_path / "a", 2024)
    b = build(tmp_path / "b", 2024, published="2025-05-01")
    out = run([a, b], _together(tmp_path, "a", "b"))
    fact = one(out, "revenue", 2024)
    assert fact.value == revenue(2024) and fact.document == b[0].report_id
    assert not [q for q in out.quarantine if q.line_item == "revenue"]


def test_the_same_cell_read_twice_is_no_twin_and_no_cross_check(tmp_path):
    report, bodies = build(tmp_path, 2024)
    base = run([(report, bodies)], tmp_path)
    source = next(b for _, b in bodies if b["label"] == "Net profit" and b["column"] == "comparative")
    copy = {**source, "id": "dup1"}
    out = run([(report, [*bodies, ("dup1", copy)])], tmp_path)
    fact, before = one(out, "net_profit", 2023), one(base, "net_profit", 2023)
    # the copy is no twin: the figure stays without a check and is quarantined as before (finding 6)
    assert (fact.reason, before.reason) == ("pdf_check_failed:no_check", "pdf_check_failed:no_check")
    assert [t["cid"] for t in fact.detail["also_read"]] == ["dup1"]
    rows = [q for q in out.quarantine if q.line_item == "net_profit" and q.body["year"] == 2023]
    assert {(q.cid, q.check_failed) for q in rows} == {(source["id"], "no_check"), ("dup1", "no_check")}


FX = "Effect of exchange rate changes"


def test_a_net_change_that_is_not_converted_is_never_vouched_by_design(tmp_path):
    r18 = build(tmp_path, 2018, statements=with_fx(2018), drop={(FX, "current"), (FX, "comparative")})
    r19 = build(tmp_path, 2019, statements=with_fx(2019), drop={(FX, "comparative")})
    out = run([r18, r19], tmp_path, esef_company(2020), esef_facts=fx_esef(2019, own=False))
    assert one(out, "net_change_cash", 2019).detail["esef_overlap"] == "direct"  # converted, it passes
    fact = one(out, "net_change_cash", 2018)
    assert fact.detail["not_converted"] == "no_fx_effect" and fact.value == Decimal(25) * M
    assert fact.status == Status.PDF_CHECKED_PARTIAL and fact.detail["esef_overlap"] == "not_compared"


def test_a_net_change_that_is_not_converted_is_not_compared_in_an_esef_year_too(tmp_path):
    reports = [build(tmp_path, y, statements=with_fx(y), drop={(FX, "current"), (FX, "comparative")})
               for y in (2020, 2021)]
    out = run(reports, tmp_path, esef_company(2020), esef_facts=fx_esef(2020, own=True))
    fact = one(out, "net_change_cash", 2020)
    assert fact.detail["not_converted"] == "no_fx_effect"
    assert fact.detail["esef_overlap"] == "not_compared" and fact.status == Status.PDF_CHECKED_PARTIAL


def test_a_net_change_converted_with_an_exchange_effect_that_fails_fails_with_it(tmp_path):
    # ESEF tags the net change after the effect as the PDF converts it, but another effect: the effect
    # fails check 3, and the net change computed from it cannot stand
    official = fx_esef(2019, own=False)
    official = [replace(f, value=f.value - M) if f.line_item == "fx_effect" else f for f in official]
    out = run([build(tmp_path, 2019, statements=with_fx(2019))], tmp_path, esef_company(2020),
              esef_facts=official)
    assert one(out, "fx_effect", 2019).reason == "pdf_check_failed:esef_overlap"
    fact = one(out, "net_change_cash", 2019)
    assert (fact.status, fact.reason) == (Status.UNVERIFIED, "pdf_check_failed:esef_overlap")
    assert "esef_overlap" in {q.check_failed for q in out.quarantine if q.line_item == "net_change_cash"}


def test_a_net_change_converted_with_an_effect_that_fails_check_2_fails_with_it(tmp_path):
    # report 2020 prints the 2019 effect one million apart, the net change it prints the same
    later = tweak(tweak(with_fx(2020), FX, comparative=-1), "Net cash from financing activities",
                  comparative=1)
    reports = [build(tmp_path, 2019, statements=with_fx(2019)), build(tmp_path, 2020, statements=later)]
    out = run(reports, tmp_path)
    assert one(out, "fx_effect", 2019).reason == "pdf_check_failed:comparative"
    fact = one(out, "net_change_cash", 2019)
    assert fact.status == Status.UNVERIFIED and fact.value is None


def test_a_net_change_of_another_layout_fails_with_an_effect_that_check_3_refuses_by_design(tmp_path):
    # ESEF tags another 2019 effect: check 3 refuses the effect, and by design the effect of 2017,
    # printed alike. The net change of 2017 is printed under another label (no shared layout), but
    # it was converted with the 2017 effect, so it fails with it
    def other(year):
        return build(tmp_path, year, statements=relabel(with_fx(year), "Net change in cash", NEW_CHANGE))

    reports = [other(2017), other(2018), build(tmp_path, 2019, statements=with_fx(2019))]
    official = [replace(f, value=f.value - M) if f.line_item == "fx_effect" else f
                for f in fx_esef(2019, own=False)]
    out = run(reports, tmp_path, esef_company(2020), esef_facts=official,
              labels=_labels({NEW_CHANGE: "net_change_cash"}))
    # no check of check 1 covers the 2017 effect, yet check 3 still compares its layout and its failure
    # spreads to it (final re-review, I-1); the net change converted with it fails with it
    assert one(out, "fx_effect", 2017).reason == "pdf_check_failed:esef_overlap"
    assert one(out, "fx_effect", 2019).reason == "pdf_check_failed:esef_overlap"
    fact = one(out, "net_change_cash", 2017)
    assert (fact.status, fact.value) == (Status.UNVERIFIED, None)
    assert fact.reason == "pdf_check_failed:esef_overlap"
    assert fact.detail["why"].startswith("converted with an exchange-rate effect that failed")


NEW_CHANGE = "Net increase in cash"


def test_a_derived_line_is_refused_when_its_statement_holds_an_unmapped_row(tmp_path):
    # the gross profit is not printed, so it is derived from the revenue and the cost of sales (the EBIT
    # table covers both). A total liabilities derived the same way needs a total equity no check covers once
    # the total liabilities is not printed, so it is refused anyway (final review, finding 6): the
    # unmapped row is shown on the income statement, and a row of the balance sheet leaves it alone
    clean = run([build(tmp_path / "a", 2024)], tmp_path / "a")
    assert one(clean, "gross_profit", 2024).detail["derived"]  # derived when nothing is unmapped
    sundry = build_statements(acme_statements(2024), "income", Line("Sundry items", Decimal(3), Decimal(2)))
    out = run([build(tmp_path / "b", 2024, statements=sundry)], tmp_path / "b")
    fact = one(out, "gross_profit", 2024)
    assert (fact.status, fact.value, fact.reason) == (Status.MISSING, None, "component_unmapped")
    assert fact.detail["unmapped"] == ["Sundry items"]
    out = run([build(tmp_path, 2024, skip=SKIP - {"Share capital"})], tmp_path)
    assert one(out, "gross_profit", 2024).value is not None  # another statement: derived as before


# ---------------------------------------------------------------------------------------------------
# Fix round 2


def test_an_interim_comparative_balance_that_disagrees_with_the_annual_one_is_quarantined(tmp_path):
    # the half-year of 2025 prints its comparative balance at the close of 2024, one million above
    # the annual reports of that close
    half = acme_statements(2025)
    for label in ("Trade receivables", "Total assets", "Trade payables", "Total liabilities",
                  "Total equity and liabilities"):
        half = tweak(half, label, comparative=1)
    reports = [build(tmp_path, 2024), build(tmp_path, 2025),
               interim(tmp_path, 2025, statements=half, balance_comparative_end="2024-12-31")]
    out = run(reports, tmp_path)
    for kw in ({}, {"interim": True}):
        fact = one(out, "total_assets", 2024, **kw)
        assert (fact.status, fact.reason) == (Status.UNVERIFIED, "pdf_check_failed:duplicate_disagrees")
    rows = [q for q in out.quarantine if q.line_item == "total_assets" and q.body["year"] == 2024]
    assert {q.report_id for q in rows} == {r[0].report_id for r in reports}
    assert {q.check_failed for q in rows} == {"duplicate_disagrees"}


def test_an_interim_comparative_balance_that_agrees_with_the_annual_one_stands(tmp_path):
    reports = [build(tmp_path, 2024), interim(tmp_path, 2025, balance_comparative_end="2024-12-31")]
    out = run(reports, tmp_path)
    assert one(out, "total_assets", 2024).value is not None
    assert one(out, "total_assets", 2024, interim=True).value is not None
    assert not [q for q in out.quarantine if q.line_item == "total_assets"]


OLD_FX = "Exchange differences on cash"


def test_a_net_change_refused_through_its_exchange_effect_vouches_for_no_other_year(tmp_path):
    # 2017 and 2018 print the effect under an older label; ESEF tags another 2019 effect, so the 2019
    # effect fails check 3 and the 2019 net change with it: it vouches for nothing by design
    def old(year):
        return build(tmp_path, year, statements=relabel(with_fx(year), FX, OLD_FX))

    reports = [old(2017), old(2018), build(tmp_path, 2019, statements=with_fx(2019))]
    official = [replace(f, value=f.value - M) if f.line_item == "fx_effect" else f
                for f in fx_esef(2019, own=False)]
    out = run(reports, tmp_path, esef_company(2020), esef_facts=official,
              labels=_labels({OLD_FX: "fx_effect"}))
    assert one(out, "net_change_cash", 2019).reason == "pdf_check_failed:esef_overlap"
    assert out.summary["check3"]["lines"]["net_change_cash"] == "fail"
    for year in (2017, 2018):  # refused through their own effect, which check 3's failure spreads to (I-1)
        fact = one(out, "net_change_cash", year)
        assert (fact.status, fact.value) == (Status.UNVERIFIED, None)
        assert fact.reason == "pdf_check_failed:esef_overlap"
        assert fact.detail["why"].startswith("converted with an exchange-rate effect that failed")
        assert "esef_vouched" not in fact.detail


def test_a_restatement_that_check_2_accepts_is_one_figure_with_the_original_in_also_read(tmp_path):
    def income(cost, previous):
        return {"income": [Line("Revenue", Decimal(1000), Decimal(1000)),
                           Line("Cost of sales", Decimal(-cost), Decimal(-previous)),
                           Line("Gross profit", Decimal(1000 - cost), Decimal(1000 - previous))]}

    older = build(tmp_path, 2023, statements=income(600, 600), skip=set())
    row, bodies = build(tmp_path, 2024, statements=income(600, 630), skip=set())
    cited = ("Cost of sales", "Gross profit")  # every changed figure cites the restatement note
    bodies = [(cid, {**b, "restatement_page": 7} if b["label"] in cited and b["column"] == "comparative"
               else b) for cid, b in bodies]
    out = run([older, (row, bodies)], tmp_path, labels=_labels({"Gross profit": "gross_profit"}))
    fact = one(out, "cost_of_sales", 2023)
    assert fact.value == Decimal(630) * M and Flag.RESTATED in fact.flags
    assert fact.detail["checks"]["2"] == "restated" and fact.detail["original"] == str(600 * M)
    assert [(t["report"], t["printed"]) for t in fact.detail["also_read"]] == [
        (older[0].report_id, "(600)")]
    assert not [q for q in out.quarantine if q.line_item == "cost_of_sales"]


# ---- the statement guard: equality, with an explicit allowlist of crossings (Plan 6, Task 12 fix 1) ----


def build_statements(statements, table, line):
    return {**statements, table: [*statements[table], line]}


def test_a_label_shared_with_another_statement_is_refused_in_a_cash_flow_table(tmp_path):
    # «Income tax» maps to the income statement's tax line; read in a cash flow table it is the tax PAID
    # (cash against accrual): the row is no fact and is said
    statements = build_statements(acme_statements(2024), "cash_flow", Line("Income tax", 40, 38))
    out = run([build(tmp_path, 2024, statements=statements)], tmp_path)
    rows = [q for q in out.quarantine if q.check_failed == "label_not_mapped"]
    assert {q.body["label"] for q in rows} == {"Income tax"} and len(rows) == 2
    assert all("another statement" in q.why for q in rows)
    assert one(out, "income_tax", 2024).detail["statement"] == "income"  # the income statement's stays


def _with(text: str) -> LabelTable:
    """Acme's generic labels and the entries of ``text`` (a table of its own, checked as it loads)."""
    return LabelTable(LABELS.version, LABELS.entries + LabelTable.load(CHART, text=text).entries)


def test_a_label_keyed_by_statement_gives_each_statement_its_own_line(tmp_path):
    # «Non-controlling interests» is the minorities' profit in the income statement and their equity in the
    # balance sheet: two entries of the company, one per statement, read each row as its own line
    income, balance = (f'[[label]]\nlabel = "Non-controlling interests"\nlanguage = "en"\nline = "{line}"\n'
                       f'sign = 1\ncompany = "{EU.company_id}"\nstatement = "{statement}"\n'
                       for statement, line in (("income", "minorities_pl"), ("balance", "minorities_bs")))
    statements = build_statements(acme_statements(2024), "income", Line("Non-controlling interests", 5, 4))
    statements = build_statements(statements, "balance", Line("Non-controlling interests", 30, 28))
    report = build(tmp_path, 2024, statements=statements)
    out = run([report], tmp_path, labels=_with(f'version = "t"\n{income}{balance}'))
    assert not [q for q in out.quarantine if q.body.get("label") == "Non-controlling interests"
                and q.check_failed == "label_not_mapped"]
    pl, bs = facts_of(out, "minorities_pl", 2024), facts_of(out, "minorities_bs", 2024)
    assert pl and {f.detail["statement"] for f in pl} == {"income"}
    assert bs and {f.detail["statement"] for f in bs} == {"balance"}
    # keyed on the income statement only, the balance sheet row has no line
    out = run([report], tmp_path, labels=_with(f'version = "t"\n{income}'))
    rows = [q for q in out.quarantine if q.body.get("label") == "Non-controlling interests"]
    assert rows and {(q.check_failed, q.body["statement"]) for q in rows} == {
        ("label_not_mapped", "balance"), ("no_check", "income")}  # the income row is read: nothing covers it


def test_a_company_that_unmaps_a_generic_label_gets_no_figure_from_it(tmp_path):
    unmapped = f'version = "t"\n[[label]]\nlabel = "Revenue"\nlanguage = "en"\nunmapped = true\n' \
               f'company = "{EU.company_id}"\n'
    report = build(tmp_path, 2024)
    out = run([report], tmp_path, labels=_with(unmapped))
    rows = [q for q in out.quarantine if q.body.get("label") == "Revenue"]
    assert rows and {q.check_failed for q in rows} == {"label_not_mapped"}
    assert not [f for f in facts_of(out, "revenue", 2024) if f.value is not None]
    other = run([report], tmp_path, company=SWISS, labels=_with(unmapped))  # another company: the generic
    assert one(other, "revenue", 2024).value == revenue(2024)


NCI = "Non-controlling interests"


def _nci(tmp_path):
    """Acme with Diageo's shape: «Non-controlling interests» is printed on the income statement (5, 4) and
    on the balance sheet (30, 28), and the company's table keys each on its statement."""
    text = "".join(f'[[label]]\nlabel = "{NCI}"\nlanguage = "en"\nline = "{line}"\nsign = 1\n'
                   f'company = "{EU.company_id}"\nstatement = "{statement}"\n'
                   for statement, line in (("income", "minorities_pl"), ("balance", "minorities_bs")))
    statements = build_statements(acme_statements(2024), "income", Line(NCI, 5, 4))
    statements = build_statements(statements, "balance", Line(NCI, 30, 28))
    return build(tmp_path, 2024, statements=statements), _with(f'version = "t"\n{text}')


def declared(report, label, statement, as_statement):
    """The report with the rows of ``label`` read on ``statement`` declared as ``as_statement``."""
    row, bodies = report
    return row, [(cid, {**b, "statement": as_statement} if b["label"] == label and b["statement"] == statement
                  else b) for cid, b in bodies]


def test_a_balance_sheet_row_declared_as_the_income_statement_is_refused_never_the_income_line(tmp_path):
    # the candidate says income, its page is the balance sheet's: keyed on the statement it claims, the
    # minorities' equity would be read as their share of the profit
    report, labels = _nci(tmp_path)
    out = run([declared(report, NCI, "balance", "income")], tmp_path, labels=labels)
    rows = [q for q in out.quarantine if q.body["label"] == NCI and q.body["page"] == 3]
    assert len(rows) == 2 and {(q.check_failed, q.line_item) for q in rows} == {("outside_statement", None)}
    assert "income" in rows[0].why and "3" in rows[0].why
    assert held_back(out, "minorities_pl", 2024) == {("5", 2)}  # the income statement's own row, alone
    assert not [f for f in facts_of(out, "minorities_bs", 2024) if f.value is not None]
    # with the income statement's row not read, nothing disagrees with it: it would be the only figure
    row, bodies = declared(report, NCI, "balance", "income")
    alone = run([(row, [(c, b) for c, b in bodies if not (b["label"] == NCI and b["page"] == 2)])], tmp_path,
                labels=labels)
    assert not [f for f in facts_of(alone, "minorities_pl", 2024) if f.value is not None]
    # its twin: the same row declared as the balance sheet it is on is the minorities' equity
    twin = run([report], tmp_path, labels=labels)
    assert not [q for q in twin.quarantine if q.check_failed == "outside_statement"]
    assert held_back(twin, "minorities_bs", 2024) == {("30", 3)}
    assert held_back(twin, "minorities_pl", 2024) == {("5", 2)}


def laid_out(pdf_dir, year, pages, starts) -> tuple[PdfReport, list[tuple[str, dict]]]:
    """A report of Acme whose PDF is a cover and then ``pages``: each a title and its rows, a row being the
    statement its candidates declare and the printed ``Line``. ``starts`` maps each declared statement to the
    PDF page it starts on (the shapes ``build`` cannot draw: a spread, an undeclared statement)."""
    drawn = [Page("Acme Holdings annual report", (), years=None, note="Annual report and accounts.")]
    bodies = []
    for number, (title, rows) in enumerate(pages, start=2):
        drawn.append(Page(title, tuple((ln.label, ln.current, ln.comparative) for _, ln in rows),
                          footer=str(number - 1), years=(year, year - 1)))
        for statement, ln in rows:
            if ln.label in SKIP:
                continue
            for column, value, cyear in (("current", ln.current, year), ("comparative", ln.comparative,
                                                                         year - 1)):
                body = {"id": f"c{len(bodies) + 1}", "statement": statement, "label": ln.label,
                        "printed": EN.render(value), "column": column, "year": cyear, "page": number,
                        "scale": "millions", "currency": "EUR"}
                if ln.table:
                    body.update(table=ln.table, role=ln.role, in_total=ln.in_total)
                bodies.append(body)
    pdf_dir.mkdir(parents=True, exist_ok=True)
    scratch = make_pdf(pdf_dir / "scratch.pdf", drawn, EN)
    sha = hashlib.sha256(scratch.read_bytes()).hexdigest()
    path = scratch.rename(pdf_dir / f"{sha}.pdf")
    doc = acme_candidates(path, year, candidates=bodies)
    doc["report"]["statements"] = {name: {"printed_page": page - 1, "pdf_page": page}
                                   for name, page in starts.items()}
    check = pdf_dir / f"{sha}.json"
    check.write_text(json.dumps(doc), encoding="utf-8")
    load(check)
    r = doc["report"]
    report = PdfReport(company_id="", report_id=sha, kind="annual", fiscal_year=year,
                       period_end=r["period_end"], months=r["months"], language="en", carve_out=False,
                       url="", file_name=path.name, published=r["published"], header=r,
                       imported_at="2026-11-18T00:00:00")
    return report, [(b["id"], b) for b in bodies]


SOCE = "Consolidated statement of changes in equity (EUR million)"
SPREAD = "Consolidated income statement and balance sheet (EUR million)"


def _rows(statement, year=2024):
    return [(statement, ln) for ln in acme_statements(year)[statement]]


def _company(label, *entries):
    """The company's table for ``label``: each entry a (statement, line, sign), "" for no statement."""
    text = "".join(f'[[label]]\nlabel = "{label}"\nlanguage = "en"\nline = "{line}"\nsign = {sign}\n'
                   f'company = "{EU.company_id}"\n' + (f'statement = "{statement}"\n' if statement else "")
                   for statement, line, sign in entries)
    return _with(f'version = "t"\n{text}')


NCI_BY_STATEMENT = (("income", "minorities_pl", 1), ("balance", "minorities_bs", 1))
DIVIDENDS_BY_STATEMENT = (("cash_flow", "dividends_paid", 1), ("notes", "dps", 1))
# each shape: its pages, the starts it declares, the probe row (the statement it declares, its line), the
# entries by statement, the twin's statement-free line (with the statement its row then declares), and
# the line the probe gives when its declared statement is taken on trust (a wrong figure: the NCI's equity
# as their profit, a movement of equity as the cash of a line, a note's figure as the cash flow's)
SHAPES = {
    "spread": (
        lambda probe: [(SPREAD, [*_rows("income"), *_rows("balance"), probe]),
                       (ACME_TITLES["cash_flow"], _rows("cash_flow"))],
        dict(income=2, balance=2, cash_flow=3), ("income", Line(NCI, 30, 28)),
        NCI_BY_STATEMENT, ("balance", "minorities_bs"), "minorities_pl"),
    "changes_in_equity_after_the_balance_sheet": (
        lambda probe: [(ACME_TITLES["income"], _rows("income")), (ACME_TITLES["balance"], _rows("balance")),
                       (SOCE, [probe]), (ACME_TITLES["cash_flow"], _rows("cash_flow")),
                       (NOTES_TITLE, [("notes", ln) for ln in da_note(2024)])],
        dict(income=2, balance=3, cash_flow=5, notes=6), ("balance", Line(NCI, 3, 2)),
        NCI_BY_STATEMENT, ("balance", "minorities_bs"), "minorities_bs"),
    # its twin reads «Dividends» of a changes-in-equity page as dividends_paid (-40M): the residual the
    # ruling accepts for a label of one mapping, whose line is checked against its own statement elsewhere
    # (STATEMENT_OF, CROSSINGS); not a figure this check proves
    "changes_in_equity_after_the_cash_flow": (
        lambda probe: [(ACME_TITLES["income"], _rows("income")), (ACME_TITLES["balance"], _rows("balance")),
                       (ACME_TITLES["cash_flow"], _rows("cash_flow")), (SOCE, [probe]),
                       (NOTES_TITLE, [("notes", ln) for ln in da_note(2024)])],
        dict(income=2, balance=3, cash_flow=4, notes=6), ("cash_flow", Line("Dividends", -40, -35)),
        DIVIDENDS_BY_STATEMENT, ("cash_flow", "dividends_paid"), "dividends_paid"),
    "notes_not_declared": (
        lambda probe: [(ACME_TITLES["income"], _rows("income")), (ACME_TITLES["balance"], _rows("balance")),
                       (ACME_TITLES["cash_flow"], _rows("cash_flow")), (NOTES_TITLE, [probe])],
        dict(income=2, balance=3, cash_flow=4), ("cash_flow", Line("Dividends", -40, -35)),
        DIVIDENDS_BY_STATEMENT, ("cash_flow", "dividends_paid"), "dividends_paid"),
}


@pytest.mark.parametrize("shape", SHAPES)
def test_a_statement_scoped_label_on_a_page_that_does_not_prove_its_statement_is_refused(tmp_path, shape):
    pages, starts, probe, scoped, _, line = SHAPES[shape]
    report = laid_out(tmp_path, 2024, pages(probe), starts)
    label = probe[1].label
    out = run([report], tmp_path, labels=_company(label, *scoped))
    rows = [q for q in out.quarantine if q.body["label"] == label]
    assert len(rows) == 2 and {(q.check_failed, q.line_item) for q in rows} == {("statement_unproven", None)}
    assert probe[0] in rows[0].why
    assert not [f for f in facts_of(out, line, 2024) if f.value is not None]  # never the wrong figure


@pytest.mark.parametrize("shape", SHAPES)
def test_the_same_shapes_read_a_label_that_has_one_mapping(tmp_path, shape):
    pages, starts, probe, _, (statement, line), _ = SHAPES[shape]
    report = laid_out(tmp_path, 2024, pages((statement, probe[1])), starts)
    label = probe[1].label
    out = run([report], tmp_path, labels=_company(label, ("", line, 1)))
    rows = [q for q in out.quarantine if q.body["label"] == label]
    assert rows and {q.check_failed for q in rows} == {"no_check"}  # read as the line; alone, nothing covers
    assert EN.render(Decimal(probe[1].current)) in {printed for printed, _ in held_back(out, line, 2024)}


def test_a_label_keyed_on_one_statement_only_needs_its_statement_proven_too(tmp_path):
    # only the income statement's entry: on the balance sheet the label maps to nothing, which is a
    # different answer, so a balance-sheet row declared income on the spread is refused all the same
    pages, starts, probe, _, _, line = SHAPES["spread"]
    report = laid_out(tmp_path, 2024, pages(probe), starts)
    out = run([report], tmp_path, labels=_company(NCI, ("income", "minorities_pl", 1)))
    rows = [q for q in out.quarantine if q.body["label"] == NCI]
    assert len(rows) == 2 and {q.check_failed for q in rows} == {"statement_unproven"}
    assert not [f for f in facts_of(out, line, 2024) if f.value is not None]


def test_a_row_whose_declared_statement_has_no_line_still_needs_its_statement_proven(tmp_path):
    # fix round 3: an income-statement NCI row declared balance on the spread, the company keyed on income
    # only. Read as label_not_mapped it would count unread in the balance sheet alone, and an absent
    # minorities_pl would be an assumed zero
    pages, starts, _, _, _, _ = SHAPES["spread"]
    report = laid_out(tmp_path, 2024, pages(("balance", Line(NCI, 5, 4))), starts)
    out = run([report], tmp_path, labels=_company(NCI, ("income", "minorities_pl", 1)))
    rows = [q for q in out.quarantine if q.body["label"] == NCI]
    assert len(rows) == 2 and {(q.check_failed, q.line_item) for q in rows} == {("statement_unproven", None)}


def _override(label, line):
    return Override(1, EU.company_id, "label", label, line, date(2020, 1, 1), date(2030, 12, 31), "why",
                    "2026-11-18T00:00:00")


SCOPED_BELOW = {
    "an override over the company's entries by statement": (
        lambda: _company(NCI, *NCI_BY_STATEMENT), [_override(NCI, "minorities_pl")]),
    "a company entry with no statement over generic entries by statement": (
        lambda: _with('version = "t"\n' + "".join(
            f'[[label]]\nlabel = "{NCI}"\nlanguage = "en"\nline = "{line}"\nsign = 1\nstatement = "{st}"\n'
            for st, line, _ in NCI_BY_STATEMENT)
            + f'[[label]]\nlabel = "{NCI}"\nlanguage = "en"\nline = "minorities_pl"\nsign = 1\n'
              f'company = "{EU.company_id}"\n'), []),
}


@pytest.mark.parametrize("name", SCOPED_BELOW)
def test_a_higher_tier_with_no_statement_does_not_hide_a_lower_tier_keyed_by_statement(tmp_path, name):
    # the balance-sheet NCI (30, 28) declared income on the spread: the answer that wins is the same on
    # every statement, but a lower tier says the statement decides the line, so it must be proven
    tables, overrides = SCOPED_BELOW[name]
    pages, starts, probe, _, _, _ = SHAPES["spread"]
    report = laid_out(tmp_path, 2024, pages(probe), starts)
    out = run([report], tmp_path, labels=tables(), overrides=overrides)
    rows = [q for q in out.quarantine if q.body["label"] == NCI]
    assert len(rows) == 2 and {(q.check_failed, q.line_item) for q in rows} == {("statement_unproven", None)}
    assert not [f for f in facts_of(out, "minorities_pl", 2024) if f.value is not None]


def test_a_row_whose_statement_is_unproven_refuses_the_derived_lines_of_every_statement_of_its_year(tmp_path):
    # «Total liabilities» is not printed; «Trade payables» on the spread is keyed on the
    # balance sheet by the company, so its statement is unproven: it may be any statement's row
    def spread(drop_total):
        balance = [r for r in _rows("balance") if not (drop_total and r[1].label == "Total liabilities")]
        return [(SPREAD, [*_rows("income"), *balance]), (ACME_TITLES["cash_flow"], _rows("cash_flow"))]
    starts = dict(income=2, balance=2, cash_flow=3)
    labels = _company("Trade payables", ("balance", ACME_LINE["Trade payables"], 1))
    out = run([laid_out(tmp_path, 2024, spread(True), starts)], tmp_path, labels=labels)
    assert {q.check_failed for q in out.quarantine if q.body["label"] == "Trade payables"} == {
        "statement_unproven"}
    fact = one(out, "gross_profit", 2024)  # a balance sheet row that may be the income statement's
    assert (fact.value, fact.reason) == (None, "component_unmapped")
    assert fact.detail["unmapped"] == ["Trade payables"]
    # the total liabilities is refused before that: not printed, it leaves the total equity covered by no
    # check (final review, finding 6)
    assert one(out, "total_liabilities", 2024).reason == "component_unusable:total_equity"


def test_the_diageo_nci_declared_balance_on_its_own_closed_page_is_read(tmp_path):
    report, labels = _nci(tmp_path)  # the balance sheet starts on page 3, the cash flow on page 4
    out = run([report], tmp_path, labels=labels)
    assert not [q for q in out.quarantine if q.check_failed == "statement_unproven"]
    assert held_back(out, "minorities_bs", 2024) == {("30", 3)}  # read as the balance sheet's (finding 6)


def test_a_row_cited_above_the_page_where_its_statement_starts_is_refused(tmp_path):
    # a balance sheet row cited on the income statement's page, which comes first
    report = build(tmp_path, 2024)
    row, bodies = report
    moved = [(cid, {**b, "page": 2} if b["label"] == "Trade receivables" else b) for cid, b in bodies]
    out = run([(row, moved)], tmp_path)
    rows = [q for q in out.quarantine if q.body["label"] == "Trade receivables"]
    assert len(rows) == 2 and {q.check_failed for q in rows} == {"outside_statement"}


def test_a_note_row_is_read_from_the_page_where_the_notes_start_onwards(tmp_path):
    report = build(tmp_path, 2024, statements={**acme_statements(2024), "notes": da_note(2024)})
    assert one(run([report], tmp_path), "dep_ppe", 2024).value is not None  # on the notes page: read
    row, bodies = report
    label = "Depreciation of property, plant and equipment"
    moved = [(cid, {**b, "page": 4} if b["label"] == label else b) for cid, b in bodies]  # the cash flow's
    out = run([(row, moved)], tmp_path)
    rows = [q for q in out.quarantine if q.body["label"] == label]
    assert len(rows) == 2 and {q.check_failed for q in rows} == {"outside_statement"}
    assert not [f for f in facts_of(out, "dep_ppe", 2024) if f.value is not None]


def test_a_row_of_no_known_statement_refuses_the_derived_lines_of_every_statement_of_its_period(tmp_path):
    # «Total liabilities» is not read; a row whose page and statement disagree may be any statement's row,
    # so no statement of its period derives a line without it
    unread = {("Total liabilities", "current"), ("Total liabilities", "comparative")}
    clean = run([build(tmp_path, 2024, drop=unread)], tmp_path)
    assert one(clean, "gross_profit", 2024).detail["derived"]
    row, bodies = build(tmp_path, 2024, drop=unread)
    moved = [(cid, {**b, "statement": "income"} if b["label"] == "Trade payables" else b)
             for cid, b in bodies]
    out = run([(row, moved)], tmp_path)
    fact = one(out, "gross_profit", 2024)  # a balance sheet row that may be the income statement's
    assert (fact.value, fact.reason) == (None, "component_unmapped")
    assert fact.detail["unmapped"] == ["Trade payables"]
    # the total liabilities is refused before that: not printed, it leaves the total equity covered by no
    # check (final review, finding 6)
    assert one(out, "total_liabilities", 2024).reason == "component_unusable:total_equity"


def test_interest_and_a_balance_row_cannot_cross_either(tmp_path):
    for table, label in (("income", "Cash and cash equivalents"), ("cash_flow", "Finance costs"),
                         ("balance", "Revenue")):
        statements = build_statements(acme_statements(2024), table, Line(label, 5, 4))
        out = run([build(tmp_path, 2024, statements=statements)], tmp_path)
        assert [q for q in out.quarantine if q.check_failed == "label_not_mapped"
                and q.body["label"] == label and q.body["statement"] == {"cash_flow": "cash_flow",
                                                                       "income": "income",
                                                                       "balance": "balance"}[table]], (
            table, label)


def test_profit_before_tax_read_in_a_cash_flow_table_is_refused_never_stored_as_the_income_figure(tmp_path):
    # IFRS 5: the cash flow may open with a profit before tax that includes discontinued operations (233)
    # while the income statement prints the continuing figure (220): the two are not one quantity
    statements = build_statements(acme_statements(2024), "cash_flow", Line("Profit before tax", 233, 215))
    out = run([build(tmp_path, 2024, statements=statements)], tmp_path)
    rows = [q for q in out.quarantine if q.check_failed == "label_not_mapped"
            and q.body["label"] == "Profit before tax" and q.body["statement"] == "cash_flow"]
    assert len(rows) == 2 and all("another statement" in q.why for q in rows)
    stored = facts_of(out, "pretax_profit", 2024)
    assert stored and {f.detail["statement"] for f in stored} == {"income"}  # the income statement's only
    assert ("cash_flow", "pretax_profit") not in asm.CROSSINGS


def test_a_note_row_cannot_give_a_face_line_a_profit_before_tax_with_discontinued_operations_is_refused(
        tmp_path):
    # the income statement prints «Profit before tax from continuing operations» (no label: unmapped); a tax
    # note prints «Profit before tax» that includes discontinued operations (+13): it is no pretax_profit
    reports = []
    for year in (2023, 2024, 2025):
        face = relabel(acme_statements(year), "Profit before tax",
                       "Profit before tax from continuing operations")
        pbt = next(ln for ln in acme_statements(year)["income"] if ln.label == "Profit before tax")
        notes = [Line("Profit before tax", pbt.current + 13, pbt.comparative + 13)]
        reports.append(build(tmp_path, year, statements={**face, "notes": notes}))
    out = run(reports, tmp_path)
    for year in (2023, 2024, 2025):
        assert not [f for f in facts_of(out, "pretax_profit", year) if f.value is not None]
    rows = [q for q in out.quarantine if q.check_failed == "label_not_mapped"
            and q.body["label"] == "Profit before tax"]
    assert rows and all(q.body["statement"] == "notes" and "face of its statement" in q.why
                        for q in rows)


def test_a_note_row_for_a_line_a_note_gives_still_maps(tmp_path):
    statements = {**acme_statements(2024), "notes": [Line("Current lease liabilities", 7, 6)]}
    out = run([build(tmp_path, 2024, statements=statements)], tmp_path,
              labels=_labels({"Current lease liabilities": "lease_current"}))
    fact = one(out, "lease_current", 2024)
    # mapped, read and found on the page; alone in its note, no check covers it, so it is quarantined as
    # no_check (final review, finding 6), never refused as a line of the face
    assert fact.reason == "pdf_check_failed:no_check" and fact.detail["statement"] == "notes"
    rows = [q for q in out.quarantine if q.body.get("label") == "Current lease liabilities"]
    assert rows and {(q.line_item, q.check_failed) for q in rows} == {("lease_current", "no_check")}


def test_the_note_lines_are_given_a_reason_and_are_lines_of_the_chart_never_a_headline_figure():
    assert all(reason for reason in asm.NOTE_LINES.values())
    assert set(asm.NOTE_LINES) <= set(CHART.ids())
    for headline in ("revenue", "pretax_profit", "income_tax", "net_profit", "ebit", "cash", "total_assets",
                     "cfo", "net_change_cash"):
        assert headline not in asm.NOTE_LINES
    # every line a mapping says a report gives only in its notes may be read from one
    from valor.chart import load_us_gaap
    for _, mapping in (load_ifrs(), load_us_gaap()):
        assert set(mapping.options.get("note_only", [])) <= set(asm.NOTE_LINES)


def test_the_crossings_are_the_two_quantities_that_are_the_same_on_both_statements():
    assert set(asm.CROSSINGS) == {("income", "da_total"), ("cash_flow", "net_profit")}
    assert all(reason for reason in asm.CROSSINGS.values())
    for (statement, line), _ in asm.CROSSINGS.items():  # each really is a line of the other statement
        assert CHART.line(line).statement != asm.STATEMENT_OF[statement]


def test_da_total_on_a_by_nature_income_statement_is_read(tmp_path):
    statements = build_statements(acme_statements(2024), "income",
                                  Line("Total depreciation and amortisation", 90, 85))
    out = run([build(tmp_path, 2024, statements=statements)], tmp_path)
    assert one(out, "da_total", 2024).detail["statement"] == "income"
    assert not [q for q in out.quarantine if q.check_failed == "label_not_mapped"
                and q.body["label"] == "Total depreciation and amortisation"]


def _da_note_with(year: int, *, impairment: bool) -> list[Line]:
    """``da_note`` with, if asked, an «Impairment of assets» row (no line) that the total includes."""
    rows = da_note(year)
    if not impairment:
        return rows
    total = rows[-1]
    return [*rows[:-1], Line("Impairment of assets", 10, 10, role="part", table="da"),
            replace(total, current=total.current + 10, comparative=total.comparative + 10)]


@pytest.mark.parametrize("impairment", [False, True])
def test_a_note_da_total_with_no_tie_that_ran_is_quarantined(tmp_path, impairment):
    # no face da_total and no ESEF figure: the tie of the note total never runs, so nothing says the note
    # total is the cash flow's (with the impairment row it is 10 wider, and checks 0, 2 and 4 still pass)
    reports = [build(tmp_path, y, statements={**acme_statements(y),
                                              "notes": _da_note_with(y, impairment=impairment)})
               for y in (2023, 2024, 2025)]
    out = run(reports, tmp_path)
    for year in (2023, 2024, 2025):
        facts = facts_of(out, "da_total", year)
        assert facts and not [f for f in facts if f.value is not None], year
        assert {(f.status, f.reason) for f in facts} == {(Status.UNVERIFIED, "pdf_check_failed:no_check")}
    rows = [q for q in out.quarantine if q.line_item == "da_total"]
    assert rows and all(q.check_failed == "no_check" and "tie" in q.why for q in rows)
    if impairment:  # the impairment row reads no line, so the table of the components proves nothing
        assert one(out, "dep_ppe", 2024).reason == "pdf_check_failed:no_check"  # either (finding 6)
    else:
        assert one(out, "dep_ppe", 2024).value == Decimal(70) * M  # the components are not touched


def test_a_note_da_total_that_ties_to_the_face_still_stands(tmp_path):
    reports = []
    for year in (2023, 2024, 2025):
        total = da_note(year)[-1]
        face = build_statements(acme_statements(year), "income",
                                Line("Total depreciation and amortisation", total.current, total.comparative))
        reports.append(build(tmp_path, year, statements={**face, "notes": da_note(year)}))
    out = run(reports, tmp_path)
    fact = one(out, "da_total", 2024)
    assert fact.value == Decimal(108) * M and fact.status != Status.UNVERIFIED
    assert not [q for q in out.quarantine if q.line_item == "da_total"]
    note = [r for r in [fact.detail, *fact.detail["also_read"]] if r["statement"] == "notes"]
    assert note  # the note reading is one of the figure's, and its tie passed


def test_a_stored_header_whose_dates_break_the_rule_quarantines_every_candidate(tmp_path):
    """A header stored before the date rule (final review, finding 1) is held to it at every assembly: a
    report declared a year off stores nothing, every candidate goes to the quarantine."""
    report, bodies = build(tmp_path, 2023)
    off = {**report.header, "fiscal_year": 2024}
    moved = [(cid, {**b, "year": b["year"] + 1}) for cid, b in bodies]
    out = run([(replace(report, header=off, fiscal_year=2024), moved)], tmp_path)
    assert out.facts == []
    assert {q.check_failed for q in out.quarantine} == {"candidates_invalid"}
    assert len(out.quarantine) == len(bodies) and "2023" in out.quarantine[0].why
    out = run([(report, bodies)], tmp_path)  # the same report as declared
    assert {q.check_failed for q in out.quarantine} == {"no_check"}  # only Acme's lines no check covers


def test_a_stored_header_with_carve_out_on_a_report_that_is_not_a_prospectus_quarantines_every_candidate(
        tmp_path):
    """The rule of ``candidates.load`` holds for a header stored before it, at every recheck."""
    report, bodies = build(tmp_path, 2023)
    out = run([(replace(report, header={**report.header, "carve_out": True}), bodies)], tmp_path)
    assert out.facts == []
    assert {q.check_failed for q in out.quarantine} == {"candidates_invalid"}
    assert len(out.quarantine) == len(bodies) and "carve_out" in out.quarantine[0].why


def test_a_figure_no_check_covers_is_quarantined_never_stored(tmp_path):
    """Final review, finding 6: a reading that only check 0 vouches for (no identity, table, tie or twin
    covers it) goes to the quarantine with ``no_check``; nothing says it is right, so it is never stored."""
    report, bodies = build(tmp_path, 2024)
    out = run([(report, bodies)], tmp_path)
    assert not [f for f in out.facts if (f.detail or {}).get("checks", {}).get("1") == "no_check"]
    for year in (2023, 2024):  # Acme's income statement adds up to the EBIT only: the profit is uncovered
        fact = one(out, "net_profit", year)
        assert (fact.status, fact.value) == (Status.UNVERIFIED, None)
        assert fact.reason == "pdf_check_failed:no_check"
        assert one(out, "revenue", year).value == revenue(year)  # a row of the EBIT table stands
    rows = [q for q in out.quarantine if q.line_item == "net_profit"]
    assert len(rows) == 2 and {q.check_failed for q in rows} == {"no_check"} and "check 1" in rows[0].why
