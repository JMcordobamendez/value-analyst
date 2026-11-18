"""The seeded failures of the spec, end to end (Plan 6, Task 17): each one is written into fabricated PDFs and
their candidates files, goes through ``valor pdf-import`` (and ``pdf-recheck``, ``override``, ``gaps``,
``accounts`` and ``report-tables``) and must be seen to be refused, by the check that owns it and for its
reason; its good twin, the same report without the fault, must pass. A check is never loosened for a trap:
the layouts keep to the rules of the column finder as they are (two year columns, the heading close above).
"""

import hashlib
import json
from dataclasses import replace
from decimal import Decimal

import pytest
from esef_support import ISIN as ESEF_ISIN
from esef_support import LEI, seed_esef_world, seed_gleif
from pdf_support import (
    ACME_TITLES,
    ACME_UNCOVERED,
    EN,
    SPACE,
    TRAP_KINDS,
    TRAP_WHY,
    TRAP_YEAR,
    Line,
    Page,
    acme_candidates,
    acme_statements,
    make_pdf,
    trap_pdf,
)
from test_pdf_assemble import CHART, EXTRA, PRINTED_NEGATIVE, build_statements, da_note, relabel, tweak
from test_pdf_cli import COMPANY, ISIN, SWISS, env, run, store_of
from test_pdf_identities import ACME_LINE

from valor.cli import main
from valor.interrogation import mandatory_items
from valor.model import Source
from valor.pdf import importer, printed
from valor.pdf.labels import LabelTable

SKIP = {"Share capital", "Retained earnings", "Cash at beginning of the year"}  # no line: never read
# the trap PDFs print «Costs», «Net result» and «Dividends»: (line, sign) as the label table would say
TRAP_LINES = {"Costs": ("cost_of_sales", -1), "Net result": ("net_profit", 1), "Dividends": ("dps", 1)}
TITLES = {**ACME_TITLES, "notes": "Notes to the consolidated financial statements (EUR million)"}
PLAIN_TITLES = {k: v.replace(" (EUR million)", "") for k, v in TITLES.items()}  # pages that print no unit
COVER = Page("Acme Holdings annual report", (), years=None, note="Annual report and accounts.")
PDF_STATES = ("pdf_checked", "pdf_checked_partial", "pdf_single")  # a refused figure is none of these


def _table(more: dict[str, tuple[str, int]] | None = None) -> LabelTable:
    rows = ['version = "test-1"']
    lines = {label: (line, -1 if label in PRINTED_NEGATIVE else 1)
             for label, line in {**ACME_LINE, **EXTRA}.items()}
    for label, (line, sign) in {**lines, **TRAP_LINES, **(more or {})}.items():
        rows.append(f'[[label]]\nlabel = "{label}"\nlanguage = "en"\nline = "{line}"\nsign = {sign}')
    return LabelTable.load(CHART, text="\n".join(rows))


LABELS = _table()


@pytest.fixture(autouse=True)
def labels(monkeypatch):
    monkeypatch.setattr(importer, "label_table", lambda chart: LABELS)


# ---- the reports -----------------------------------------------------------------------------------


def write(tmp_path, name, pages, statements, candidates, *, year, fmt=EN, company=None, **header):
    """A PDF of ``pages`` and its candidates file side by side in ``reports/``; ``statements`` maps each
    statement to its printed and PDF page."""
    folder = tmp_path / "reports"
    folder.mkdir(parents=True, exist_ok=True)
    pdf = make_pdf(folder / f"{name}.pdf", pages, fmt)
    data = acme_candidates(pdf, year, fmt, company={**SWISS, **(company or {})}, candidates=candidates,
                           **header)
    data["report"]["statements"] = statements
    path = folder / f"{name}.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def acme(tmp_path, year, *, lines=None, name=None, fmt=EN, edit=None, extra_pages=(), company=None,
         scanned=(), titles=None, **header):
    """Acme's report of ``year``: a cover, then each statement of ``lines`` on a page of its own, printed
    1, 2... (an image with no text layer for a statement in ``scanned``) and read cell by cell; ``edit``
    may change the list of candidate bodies before it is written; ``titles`` replace ``TITLES``."""
    lines = lines or acme_statements(year)
    order = [name for name in ("income", "balance", "cash_flow", "notes") if name in lines]
    pages, where = [COVER], {}
    for n, statement in enumerate(order, start=1):
        rows = tuple((ln.label, ln.current, ln.comparative) for ln in lines[statement])
        pages.append(Page((titles or TITLES)[statement], rows, footer=str(n), years=(year, year - 1),
                          text_layer=statement not in scanned))
        where[statement] = {"printed_page": n, "pdf_page": n + 1}
    candidates = []
    for statement in order:
        for ln in lines[statement]:
            if ln.label in SKIP:
                continue
            for column, value, cyear in (("current", ln.current, year), ("comparative", ln.comparative,
                                                                         year - 1)):
                body = {"id": f"c{len(candidates) + 1}", "statement": statement, "label": ln.label,
                        "printed": fmt.render(value), "column": column, "year": cyear,
                        "page": where[statement]["pdf_page"], "scale": "millions", "currency": "EUR"}
                if ln.table:
                    body.update(table=ln.table, role=ln.role, in_total=ln.in_total)
                candidates.append(body)
    if edit is not None:
        candidates = edit(candidates)
    return write(tmp_path, name or f"acme-{year}", [*pages, *extra_pages], where, candidates, year=year,
                 fmt=fmt, company=company, **header)


def cells(candidates, label, column=None):
    return [c for c in candidates if c["label"] == label and column in (None, c["column"])]


def pdf_import(capsys, tmp_path, path, ref=ISIN, **more) -> dict:
    code, out = run(capsys, tmp_path, "pdf-import", ref, str(path), **more)
    assert code == 0, out
    return out


def accounts(capsys, tmp_path, ref=COMPANY, **more) -> dict:
    code, out = run(capsys, tmp_path, "accounts", ref, **more)
    assert code == 0, out
    return {line["line_item"]: line["values"] for line in out["lines"]}


def gaps(capsys, tmp_path, ref=COMPANY, **more) -> dict:
    code, out = run(capsys, tmp_path, "gaps", ref, **more)
    assert code == 0, out
    return out


def code_of(why: str) -> str:
    return why.split(":")[0]


UNCOVERED = {ACME_LINE[label] for label in ACME_UNCOVERED}  # Acme's lines no check of check 1 covers


def held(rows: list[dict]) -> list[dict]:
    """The quarantine rows of an import but those every Acme report has since the final review (finding 6):
    its lines no check of check 1 covers, quarantined as ``no_check`` whatever the seeded fault."""
    return [q for q in rows if not (q["check"] == "no_check" and q["line_item"] in UNCOVERED)]


def unverified(out: dict) -> int:
    """The figures an import left unverified but those of Acme's uncovered lines (one per row: a row of the
    import is one column, one figure)."""
    return out["unverified"] - (len(out["quarantine"]) - len(held(out["quarantine"])))


def refused(cell) -> bool:
    """A figure the checks refused: no value, and none of the states of a PDF figure."""
    return cell["value"] is None and cell["status"] not in PDF_STATES


# ---- check 1: the statement adds up ----------------------------------------------------------------


def test_an_unbalanced_statement_is_quarantined_and_the_fixed_one_passes(capsys, tmp_path):
    # the operating expenses printed 5 more than the table allows: the ebit table is off
    wrong = acme(tmp_path, 2024, lines=tweak(acme_statements(2024), "Operating expenses", current=-5))
    out = pdf_import(capsys, tmp_path, wrong)
    off = [q for q in out["quarantine"] if q["check"] == "identity"]
    assert {q["cid"] for q in off} and all("table ebit is off" in q["why"] for q in off)
    assert {q["check"] for q in held(out["quarantine"])} == {"identity"}
    values = accounts(capsys, tmp_path)
    for line in ("revenue", "cost_of_sales", "sga", "ebit"):
        assert values[line]["2024"]["status"] == "unverified" and values[line]["2024"]["value"] is None
        assert values[line]["2024"]["reason"] == "pdf_check_failed:identity"
    assert {u["line_item"] for u in gaps(capsys, tmp_path)["pdf"]["unverified"]} - UNCOVERED == {
        "revenue", "cost_of_sales", "sga", "ebit"}

    twin = tmp_path / "twin"  # the good twin, in a store of its own
    fixed = pdf_import(capsys, twin, acme(twin, 2024))
    assert held(fixed["quarantine"]) == [] and unverified(fixed) == 0
    assert accounts(capsys, twin)["sga"]["2024"]["status"] == "pdf_single"


# ---- check 2: the comparative of report N+1 ----------------------------------------------------------


def _restated_income(cost, previous) -> dict[str, list[Line]]:
    return {"income": [Line("Revenue", Decimal(1000), Decimal(1000)),
                       Line("Cost of sales", Decimal(-cost), Decimal(-previous)),
                       Line("Gross profit", Decimal(1000 - cost), Decimal(1000 - previous))]}


def _two_reports_that_disagree(capsys, tmp_path, *, cited: bool):
    """Report 2024 prints the cost of sales of 2023 as 630, report 2023 as 600; ``cited`` says the restated
    rows of report 2024 cite the restatement note."""
    def cite(candidates):  # the note is PDF page 3, after the cover and the income statement
        return [{**c, "restatement_page": 3} if cited and c["column"] == "comparative"
                and c["label"] in ("Cost of sales", "Gross profit") else c for c in candidates]

    note = Page("Note 2 Restatement", (), years=None, note="The cost of sales of 2023 is restated.")
    pdf_import(capsys, tmp_path, acme(tmp_path, 2023, lines=_restated_income(600, 600)))
    return pdf_import(capsys, tmp_path, acme(tmp_path, 2024, lines=_restated_income(600, 630), edit=cite,
                                             extra_pages=(note,)), ref=COMPANY)


@pytest.fixture
def gross_profit_label(monkeypatch):
    table = _table({"Gross profit": ("gross_profit", 1)})
    monkeypatch.setattr(importer, "label_table", lambda chart: table)


def test_a_comparative_mismatch_without_a_restatement_note_fails_comparative(capsys, tmp_path,
                                                                              gross_profit_label):
    out = _two_reports_that_disagree(capsys, tmp_path, cited=False)
    cost = [q for q in out["quarantine"] if q["line_item"] == "cost_of_sales"]
    assert cost and {q["check"] for q in cost} == {"comparative"}
    assert any("630" in q["why"] and "600" in q["why"] for q in cost)
    rows = [q for q in gaps(capsys, tmp_path)["pdf"]["quarantine"] if q["line_item"] == "cost_of_sales"]
    assert len({q["report_id"] for q in rows}) == 2  # both readings: nothing says which one is right
    cell = accounts(capsys, tmp_path)["cost_of_sales"]["2023"]
    assert refused(cell) and cell["reason"] == "pdf_check_failed:comparative"
    assert "restated" not in cell["flags"]


def test_a_comparative_mismatch_with_a_cited_note_passes_as_restated(capsys, tmp_path, gross_profit_label):
    out = _two_reports_that_disagree(capsys, tmp_path, cited=True)
    assert out["quarantine"] == []
    cell = accounts(capsys, tmp_path)["cost_of_sales"]["2023"]
    assert cell["value"] == str(630 * 10**6) and "restated" in cell["flags"] and "R" in cell["mark"]
    assert cell["detail"]["checks"]["2"] == "restated"
    assert cell["detail"]["original"] == str(600 * 10**6)  # the original is kept
    assert [(a["printed"], a["column"]) for a in cell["detail"]["also_read"]] == [("(600)", "current")]


# ---- check 3: the overlap with the first ESEF report -----------------------------------------------


@pytest.fixture
def esef_env(tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_esef_world(cache)
    seed_gleif(cache)
    return {"VALOR_OFFLINE": "1"}


def _esef_2022(revenue: int) -> dict[str, list[Line]]:
    """A PDF report of 2022, the last year before the first ESEF report (2023), whose comparative tags
    the revenue of 2022 as 700, the operating profit 70, the profit 35, the assets 4,400 and the cash 440.
    The revenue is a part of the table of the operating profit, so check 1 covers it: a figure no check of
    check 1 covers is quarantined before check 3 (final review, finding 6)."""
    def ln(label, current, comparative, **table):
        return Line(label, Decimal(current), Decimal(comparative), **table)

    ebit = dict(table="ebit")
    return {"income": [ln("Revenue", revenue, 650, role="part", **ebit),
                       ln("Cost of sales", 70 - revenue, -585, role="part", **ebit),
                       ln("Operating profit", 70, 65, role="total", **ebit), ln("Net profit", 35, 32)],
            "balance": [ln("Cash and cash equivalents", 440, 420), ln("Total assets", 4400, 4200),
                        ln("Total liabilities", 2200, 2100), ln("Total equity", 2200, 2100),
                        ln("Total equity and liabilities", 4400, 4200)],
            "cash_flow": [ln("Net cash from operating activities", "87.5", "80.0")]}


ESEF = {"isin": ESEF_ISIN, "country": "ES"}


def test_an_esef_overlap_mismatch_leaves_the_pdf_years_unverified(capsys, tmp_path, esef_env):
    code, _ = run(capsys, tmp_path, "fetch", ESEF_ISIN, "--years", "4", **esef_env)  # 2023's comparative
    assert code == 0
    out = pdf_import(capsys, tmp_path, acme(tmp_path, 2022, lines=_esef_2022(705), company=ESEF),
                     ref=ESEF_ISIN, **esef_env)
    assert (out["check3"]["first_esef_year"], out["check3"]["year"]) == (2023, 2022)
    compared = out["check3"].get("lines") or {}
    assert (compared.get("revenue"), compared.get("total_assets")) == ("fail", "pass")
    rows = [q for q in out["quarantine"] if q["line_item"] == "revenue"]
    assert rows and {q["check"] for q in rows} == {"esef_overlap"}
    pdf = [f for f in store_of(tmp_path).facts(f"lei:{LEI}", source=Source.PDF) if f.line_item == "revenue"]
    assert {f.fiscal_year for f in pdf} == {2021, 2022}  # the same layout: the comparative fails with it
    assert {(f.status, f.reason) for f in pdf} == {("unverified", "pdf_check_failed:esef_overlap")}
    assert {f.value for f in pdf} == {None}

    twin = tmp_path / "twin"
    seed_esef_world(twin / "data" / "cache")
    seed_gleif(twin / "data" / "cache")
    code, _ = run(capsys, twin, "fetch", ESEF_ISIN, "--years", "4", **esef_env)
    assert code == 0
    again = pdf_import(capsys, twin, acme(twin, 2022, lines=_esef_2022(700), company=ESEF), ref=ESEF_ISIN,
                       **esef_env)
    assert (again["check3"].get("lines") or {}).get("revenue") == "pass"
    # what stays out are the lines no check of check 1 covers here, alone on their page (finding 6)
    assert {(q["line_item"], q["check"]) for q in again["quarantine"]} == {
        (line, "no_check") for line in ("net_profit", "cash", "cfo")}
    [fact] = [f for f in store_of(twin).facts(f"lei:{LEI}", source=Source.PDF)
              if f.line_item == "revenue" and f.fiscal_year == 2022]
    assert fact.value == Decimal(700) * 10**6 and fact.detail["esef_overlap"] == "direct"


def _balance(current: int, previous: int) -> list[Line]:
    def ln(label, cur, prev):
        return Line(label, Decimal(cur), Decimal(prev))
    cash = {4400: 440, 4200: 420, 4000: 400}
    return [ln("Cash and cash equivalents", cash[current], cash[previous]),
            ln("Total assets", current, previous), ln("Total liabilities", current // 2, previous // 2),
            ln("Total equity", current // 2, previous // 2),
            ln("Total equity and liabilities", current, previous)]


def test_an_uncovered_line_check_3_contradicts_refuses_the_other_years_of_its_layout(capsys, tmp_path,
                                                                                      esef_env):
    """Final re-review, I-1. Report 2022 prints its revenue alone (no check of check 1 covers it) as 705,
    against the 700 the first ESEF report's comparative tags; report 2021 prints its revenue in the table of
    the operating profit. Check 3 still compares the uncovered 2022 revenue, fails it, and its failure spreads
    to the revenue of 2020, which only report 2021 prints: a table that adds up says nothing of what its
    revenue line means. A check 3 pass would not have saved the uncovered line (finding 6)."""
    def ln(label, current, comparative, **table):
        return Line(label, Decimal(current), Decimal(comparative), **table)

    ebit = dict(table="ebit")
    r2021 = {"income": [ln("Revenue", 650, 600, role="part", **ebit),
                        ln("Cost of sales", -585, -540, role="part", **ebit),
                        ln("Operating profit", 65, 60, role="total", **ebit), ln("Net profit", 32, 30)],
             "balance": _balance(4200, 4000),
             "cash_flow": [ln("Net cash from operating activities", "80.0", "75.0")]}
    r2022 = {"income": [ln("Revenue", 705, 650), ln("Operating profit", 70, 65), ln("Net profit", 35, 32)],
             "balance": _balance(4400, 4200),
             "cash_flow": [ln("Net cash from operating activities", "87.5", "80.0")]}
    code, _ = run(capsys, tmp_path, "fetch", ESEF_ISIN, "--years", "4", **esef_env)
    assert code == 0
    pdf_import(capsys, tmp_path, acme(tmp_path, 2021, lines=r2021, company=ESEF), ref=ESEF_ISIN, **esef_env)
    out = pdf_import(capsys, tmp_path, acme(tmp_path, 2022, lines=r2022, company=ESEF), ref=ESEF_ISIN,
                     **esef_env)
    assert (out["check3"].get("lines") or {}).get("revenue") == "fail"
    revenue = {f.fiscal_year: f for f in store_of(tmp_path).facts(f"lei:{LEI}", source=Source.PDF)
               if f.line_item == "revenue"}
    assert set(revenue) == {2020, 2021, 2022}
    assert {(f.value, f.reason) for f in revenue.values()} == {(None, "pdf_check_failed:esef_overlap")}


# ---- check 4 and check 0: the scale and the row ------------------------------------------------------


def test_thousands_for_millions_is_caught_by_the_identity_and_by_check_4(capsys, tmp_path):
    """A figure read in thousands where the page prints «(EUR million)» is refused by the unit the page
    prints. Where the page prints none, one line read in thousands breaks its table (check 1); a whole
    report read in thousands still adds up, and only the jump to the next report's years gives it away
    (check 4)."""
    def in_thousands(label=None):
        def edit(candidates):
            return [{**c, "scale": "thousands"} if label in (None, c["label"]) and (
                label is None or c["column"] == "current") else c for c in candidates]
        return edit

    plain = PLAIN_TITLES
    titled = tmp_path / "titled"  # the revenue of 2024 read as thousands, the rest as millions
    out = pdf_import(capsys, titled, acme(titled, 2024, edit=in_thousands("Revenue")))
    assert ("revenue", "unit_disagrees") in {(q["line_item"], q["check"]) for q in out["quarantine"]}
    one = tmp_path / "one"
    out = pdf_import(capsys, one, acme(one, 2024, edit=in_thousands("Revenue"), titles=plain))
    assert {(q["line_item"], q["check"]) for q in held(out["quarantine"])} == {
        (line, "identity") for line in ("revenue", "cost_of_sales", "sga", "ebit")}
    revenue = accounts(capsys, one)["revenue"]
    assert refused(revenue["2024"]) and revenue["2024"]["reason"] == "pdf_check_failed:identity"

    # all of report 2023 read as thousands: each of its tables adds up, but its pages print «(EUR million)»
    # in the title, so each figure is refused at once (final review, finding 2 (b)), even alone
    printed = tmp_path / "printed"
    alone = pdf_import(capsys, printed, acme(printed, 2023, edit=in_thousands()))
    assert alone["quarantine"] and {q["check"] for q in alone["quarantine"]} == {"unit_disagrees"}
    assert all("millions" in q["why"] and "thousands" in q["why"] for q in alone["quarantine"])
    # where the pages print no unit (decision 0011, «Known limits»), the report alone passes, and only the
    # jump to the next report's years gives it away (check 4)
    whole = tmp_path / "whole"
    alone = pdf_import(capsys, whole, acme(whole, 2023, edit=in_thousands(), titles=plain))
    assert held(alone["quarantine"]) == []
    later = pdf_import(capsys, whole, acme(whole, 2024, titles=plain), ref=COMPANY)
    scale = [q for q in later["quarantine"] if q["check"] == "scale"]
    assert {q["line_item"] for q in scale} >= {"revenue", "total_assets", "cfo"}
    assert not [q for q in later["quarantine"] if q["check"] == "identity"]
    revenue = accounts(capsys, whole)["revenue"]
    for year in ("2022", "2023", "2024"):
        assert refused(revenue[year]) and revenue[year]["reason"] == "pdf_check_failed:scale", year

    twin = tmp_path / "twin"
    pdf_import(capsys, twin, acme(twin, 2023))
    assert held(pdf_import(capsys, twin, acme(twin, 2024), ref=COMPANY)["quarantine"]) == []


def test_a_scale_jump_taints_every_figure_of_the_report_declared_in_that_scale(capsys, tmp_path):
    """Final review, finding 2 (a): report 2024 read in thousands. Most of its lines jump by 10^-3 against
    2023 and fail check 4; the net profit, which grew from 165 to 300, jumps by 1.8 x 10^-3, outside the
    band, and would pass. A scale failure says the declaration is wrong, not only the line: every reading
    of that report under the same declared scale goes with it."""
    pdf_import(capsys, tmp_path, acme(tmp_path, 2023, titles=PLAIN_TITLES))
    lines = tweak(acme_statements(2024), "Net profit", current=300)
    def in_thousands(cands):
        return [{**c, "scale": "thousands"} for c in cands]
    report = acme(tmp_path, 2024, lines=lines, titles=PLAIN_TITLES, edit=in_thousands)
    later = pdf_import(capsys, tmp_path, report, ref=COMPANY)
    profit = [q for q in later["quarantine"] if q["line_item"] == "net_profit"]
    assert {q["check"] for q in profit} == {"scale"}
    assert [q for q in profit if "declared in thousands" in q["why"]], profit  # the 2024 one, tainted
    assert refused(accounts(capsys, tmp_path)["net_profit"]["2024"])
    assert [f for f in store_of(tmp_path).facts(COMPANY, source=Source.PDF)
            if f.fiscal_year == 2024 and f.value is not None] == []


def test_a_currency_jump_taints_every_figure_of_the_report_declared_in_that_currency(capsys, tmp_path):
    """Report 2024 declared in dollars: the inventories, which neither 2023 report prints, have no year to
    jump from, and go with the rest of the report's dollar figures."""
    def no_inventories(cands, columns=("current", "comparative")):
        return [c for c in cands if not (c["label"] == "Inventories" and c["column"] in columns)]
    pdf_import(capsys, tmp_path, acme(tmp_path, 2023, edit=no_inventories, titles=PLAIN_TITLES))
    later = pdf_import(capsys, tmp_path, acme(tmp_path, 2024, titles=PLAIN_TITLES, edit=lambda cands: [
        {**c, "currency": "USD"} for c in no_inventories(cands, ("comparative",))]), ref=COMPANY)
    rows = [q for q in later["quarantine"] if q["line_item"] == "inventories"]
    assert [(q["check"], "declared in USD" in q["why"]) for q in rows] == [("currency", True)], rows
    assert [f for f in store_of(tmp_path).facts(COMPANY, source=Source.PDF)
            if f.document == later["report"]["report_id"] and f.value is not None] == []


def _swapped(*columns):
    """The cost of sales and the operating expenses read the other way round in ``columns``: the ebit
    table still adds up."""
    def edit(candidates):
        out = []
        for c in candidates:
            if c["column"] in columns and c["label"] in ("Cost of sales", "Operating expenses"):
                other = "Operating expenses" if c["label"] == "Cost of sales" else "Cost of sales"
                twin = next(o for o in candidates if o["label"] == other and o["column"] == c["column"])
                c = {**c, "printed": twin["printed"]}
            out.append(c)
        return out
    return edit


def test_two_lines_swapped_in_a_subtotal_are_caught_even_when_repeated_in_report_n_plus_1(capsys, tmp_path):
    first = pdf_import(capsys, tmp_path, acme(tmp_path, 2023, edit=_swapped("current")))
    later = pdf_import(capsys, tmp_path, acme(tmp_path, 2024, edit=_swapped("comparative")), ref=COMPANY)
    for out in (first, later):
        rows = [q for q in out["quarantine"] if q["line_item"] in ("cost_of_sales", "sga")]
        swapped = [q for q in rows if q["check"] == "text_lookup"]
        assert len(swapped) == 2 and {code_of(q["why"]) for q in swapped} == {"value_not_in_row"}
        # a row of the ebit table not read voids the table for both columns: the other column's parts are
        # then covered by no check and are quarantined too (final review, finding 6), never stored
        assert len(rows) == 4 and {q["check"] for q in rows} == {"text_lookup", "no_check"}
    assert not [q for q in first["quarantine"] + later["quarantine"] if q["check"] in ("identity",
                                                                                       "comparative")]
    values = accounts(capsys, tmp_path)
    for line in ("cost_of_sales", "sga"):
        assert values[line]["2023"]["reason"] == "pdf_check_failed:text_lookup"
        assert refused(values[line]["2024"]) and values[line]["2024"]["reason"] == "pdf_check_failed:no_check"

    twin = tmp_path / "twin"
    assert held(pdf_import(capsys, twin, acme(twin, 2023))["quarantine"]) == []
    assert held(pdf_import(capsys, twin, acme(twin, 2024), ref=COMPANY)["quarantine"]) == []
    assert accounts(capsys, twin)["cost_of_sales"]["2023"]["status"] == "pdf_checked_partial"


# a continuation page of the cash flow, the last statement, that prints no row Acme reads
CASH_FLOW_GOES_ON = Page("Consolidated cash flow statement (continued) (EUR million)",
                         (("Dividends paid", 10, 9),), footer="4")


@pytest.mark.parametrize("fault, why", [("page", "label_not_on_page"), ("value", "value_not_in_row")])
def test_a_value_not_on_the_cited_page_fails_the_text_lookup(capsys, tmp_path, fault, why):
    # «page»: a page of the row's own statement that does not print it (one of another statement is
    # refused before any line: outside_statement, the test after this one)
    label, line = ("Net cash from operating activities", "cfo") if fault == "page" else ("Revenue", "revenue")

    def misread(candidates):
        change = {"page": 5} if fault == "page" else {"printed": "1,199"}
        return [{**c, **change} if c["label"] == label and c["column"] == "current" else c
                for c in candidates]

    out = pdf_import(capsys, tmp_path, acme(tmp_path, 2024, edit=misread, extra_pages=[CASH_FLOW_GOES_ON]))
    [row] = [q for q in out["quarantine"] if q["check"] == "text_lookup"]
    assert row["line_item"] == line and code_of(row["why"]) == why
    assert refused(accounts(capsys, tmp_path)[line]["2024"])
    twin = tmp_path / "twin"
    assert held(pdf_import(capsys, twin, acme(twin, 2024))["quarantine"]) == []


def test_a_row_cited_on_another_statements_page_is_refused_before_any_line(capsys, tmp_path):
    # Revenue read on the balance sheet's page: the statement it names is not the page's, so no line is
    # read from it, and the year's absent lines are not taken as zeros
    def misread(candidates):
        balance = next(c["page"] for c in candidates if c["statement"] == "balance")
        return [{**c, "page": balance} if c["label"] == "Revenue" and c["column"] == "current" else c
                for c in candidates]

    out = pdf_import(capsys, tmp_path, acme(tmp_path, 2024, edit=misread))
    [row] = [q for q in out["quarantine"] if q["check"] == "outside_statement"]
    assert row["line_item"] is None and code_of(row["why"]) == "outside_statement"
    assert "income" in row["why"] and not out["label_not_mapped"]
    assert refused(accounts(capsys, tmp_path)["revenue"]["2024"])


def test_a_derived_other_line_is_refused(capsys, tmp_path):
    def other(derived):
        def edit(candidates):
            row = {"id": "c99", "statement": "income", "label": "Other operating items", "printed": "5",
                   "column": "current", "year": 2024, "page": 2, "scale": "millions", "currency": "EUR",
                   "table": "ebit", "role": "part", "in_total": 1}
            return [*candidates, {**row, "derived": True}] if derived else candidates
        return edit

    code, err = run(capsys, tmp_path, "pdf-import", ISIN, str(acme(tmp_path, 2024, edit=other(True))))
    assert (code, err.get("error")) == (1, "candidates_derived") and "c99" in err["message"]
    assert store_of(tmp_path).companies() == []  # nothing is stored
    out = pdf_import(capsys, tmp_path, acme(tmp_path, 2024, name="acme-without", edit=other(False)))
    assert held(out["quarantine"]) == []


# ---- a note total that nothing ties ---------------------------------------------------------------


def test_a_note_da_total_that_nothing_ties_is_refused_and_tied_to_the_face_it_passes(capsys, tmp_path):
    """A note's total of depreciation and amortisation with no face figure and no ESEF one: its table adds
    up, but nothing says it is the total the analysis means (``no_check``). Printed on the face too, the
    note total ties to it and stands."""
    alone = tmp_path / "alone"
    noted = {**acme_statements(2024), "notes": da_note(2024)}
    out = pdf_import(capsys, alone, acme(alone, 2024, lines=noted))
    rows = [q for q in out["quarantine"] if q["line_item"] == "da_total"]
    assert len(rows) == 2 and {q["check"] for q in rows} == {"no_check"}
    assert all("tie" in q["why"] for q in rows)
    values = accounts(capsys, alone)
    for year in ("2023", "2024"):
        assert refused(values["da_total"][year])
        assert values["da_total"][year]["reason"] == "pdf_check_failed:no_check"
    assert values["dep_ppe"]["2024"]["value"] == str(70 * 10**6)  # its parts are not touched

    tied = tmp_path / "tied"
    total = da_note(2024)[-1]
    face = build_statements(acme_statements(2024), "income",
                            Line("Total depreciation and amortisation", total.current, total.comparative))
    out = pdf_import(capsys, tied, acme(tied, 2024, lines={**face, "notes": da_note(2024)}))
    assert held(out["quarantine"]) == []
    cell = accounts(capsys, tied)["da_total"]["2024"]
    assert cell["value"] == str(108 * 10**6) and cell["status"] == "pdf_single"


# ---- the labels -------------------------------------------------------------------------------------


def test_an_unmapped_label_is_unverified_label_not_mapped_in_the_quarantine_and_in_gaps(capsys, tmp_path):
    out = pdf_import(capsys, tmp_path, acme(tmp_path, 2024, lines=relabel(acme_statements(2024), "Revenue",
                                                                           "Turnover")))
    rows = [q for q in out["quarantine"] if q["check"] == "label_not_mapped"]
    assert len(rows) == 2 and {q["line_item"] for q in rows} == {None}
    assert {e["label"] for e in out["label_not_mapped"]} == {"Turnover"}
    pdf = gaps(capsys, tmp_path)["pdf"]
    assert [(e["label"], e["statement"]) for e in pdf["label_not_mapped"]] == [("Turnover", "income")] * 2
    assert {q["label"] for q in pdf["quarantine"] if q["check"] == "label_not_mapped"} == {"Turnover"}
    facts = [f for f in store_of(tmp_path).facts(COMPANY, source=Source.PDF)]
    assert not [f for f in facts if f.label == "Turnover"]  # no fact with a line made up for it
    assert not [f for f in facts if f.line_item == "revenue" and f.value is not None]


def test_a_latest_year_without_report_n_plus_1_is_pdf_single_and_the_ficha_lists_it(capsys, tmp_path):
    pdf_import(capsys, tmp_path, acme(tmp_path, 2023))
    out = pdf_import(capsys, tmp_path, acme(tmp_path, 2024), ref=COMPANY)
    # the lines no check covers stay unverified (final review, finding 6), whatever the next report says
    assert out["years"]["2024"] == {"pdf_single": 24 - len(UNCOVERED), "unverified": len(UNCOVERED)}
    assert "pdf_single" not in out["years"]["2023"]
    singles = gaps(capsys, tmp_path)["pdf"]["single_year"]
    why = {s["fiscal_year"]: s["why"] for s in singles}
    assert set(why) == {2022, 2024} and why[2024] == ["no_next_report"] and "comparative_only" in why[2022]
    run_path = tmp_path / "notes" / "acme.json"
    code = main(["report-tables", COMPANY, "--years", "10", "--run", str(run_path)], env=env(tmp_path))
    capsys.readouterr()
    assert code == 0
    ficha = json.loads(run_path.read_text(encoding="utf-8"))["tables"]["identity"]
    [row] = [line for line in ficha.splitlines() if "Años en PDF por estado" in line]
    assert "parciales (P½): 2023" in row and "únicos (P¹): 2022, 2024" in row


# ---- check 0b, and the page of the index -----------------------------------------------------------


PARENT = "Parent company income statement (EUR million)"


def test_a_candidate_from_the_parent_statements_of_a_report_that_has_both_is_not_consolidated(
        capsys, tmp_path):
    # the parent's own income statement on PDF page 5, after the group's three
    parent = acme_statements(2024)["income"]
    page = Page(PARENT, tuple((ln.label, ln.current / 2, ln.comparative / 2) for ln in parent), footer="4")

    def from_parent(candidates):
        out = []
        for c in candidates:
            if c["label"] == "Revenue":
                value = next(ln for ln in parent if ln.label == "Revenue")
                amount = value.current if c["column"] == "current" else value.comparative
                c = {**c, "page": 5, "printed": EN.render(amount / 2)}
            out.append(c)
        return out

    out = pdf_import(capsys, tmp_path, acme(tmp_path, 2024, edit=from_parent, extra_pages=[page]))
    rows = [q for q in out["quarantine"] if q["line_item"] == "revenue"]
    assert len(rows) == 2 and {(q["check"], code_of(q["why"])) for q in rows} == {
        ("not_consolidated", "not_consolidated")}
    assert refused(accounts(capsys, tmp_path)["revenue"]["2024"])

    twin = tmp_path / "twin"
    right = pdf_import(capsys, twin, acme(twin, 2024, extra_pages=[page]))
    assert held(right["quarantine"]) == []  # the group's revenue, of the same report that has both
    assert accounts(capsys, twin)["revenue"]["2024"]["value"] == str(1200 * 10**6)


FRONT = [Page("Acme Holdings annual report", (), years=None, note="Annual report and accounts."),
         Page("Contents", (("Consolidated income statement", "1", None),
                           ("Consolidated balance sheet", "2", None),
                           ("Consolidated cash flow statement", "3", None)), years=None, note=None),
         Page("Chairman's letter", (("Dear shareholders, a year of growth and of steady work", None, None),),
              years=None, footer="iii", note=None),
         Page("Strategic report", (("Our markets, our people and our plans for the year", None, None),),
              years=None, footer="iv", note=None)]


def test_a_toc_page_number_with_a_front_matter_offset_maps_to_the_right_pdf_page(capsys, tmp_path):
    """The index says the statements are printed 1 to 3; four pages of front matter come first, so the
    PDF pages are 5 to 7. ``pdf-locate`` finds them, and a file that takes the printed page for the PDF
    page is refused (``page``), never read off the cover."""
    statements = acme_statements(2024)
    body = [Page(TITLES[name], tuple((ln.label, ln.current, ln.comparative) for ln in statements[name]),
                 footer=str(n)) for n, name in enumerate(("income", "balance", "cash_flow"), start=1)]
    pages = [*FRONT, *body]
    folder = tmp_path / "reports"
    folder.mkdir()
    pdf = make_pdf(folder / "offset.pdf", pages)
    located = {}
    for printed_page in (1, 2, 3):
        code, out = run(capsys, tmp_path, "pdf-locate", str(pdf), str(printed_page))
        assert code == 0 and out["text_layer"] is True
        located[printed_page] = out["pdf_pages"]
    assert located == {1: [5], 2: [6], 3: [7]}

    def candidates(offset):
        out = []
        for n, name in enumerate(("income", "balance", "cash_flow"), start=1):
            for ln in statements[name]:
                if ln.label in SKIP:
                    continue
                for column, value, year in (("current", ln.current, 2024), ("comparative", ln.comparative,
                                                                            2023)):
                    body = {"id": f"c{len(out) + 1}", "statement": name, "label": ln.label,
                            "printed": EN.render(value), "column": column, "year": year, "page": n + offset,
                            "scale": "millions", "currency": "EUR"}
                    if ln.table:
                        body.update(table=ln.table, role=ln.role, in_total=ln.in_total)
                    out.append(body)
        return out

    def statements_at(offset):
        return {name: {"printed_page": n, "pdf_page": n + offset}
                for n, name in enumerate(("income", "balance", "cash_flow"), start=1)}

    unmoved = write(tmp_path, "offset", pages, statements_at(0), candidates(0), year=2024)
    out = pdf_import(capsys, tmp_path, unmoved)
    assert out["read"] == 0 and {q["check"] for q in out["quarantine"]} == {"page"}
    assert all("the page given is not" in q["why"] for q in out["quarantine"])

    twin = tmp_path / "twin"  # the pages pdf-locate found
    offset = located[1][0] - 1
    out = pdf_import(capsys, twin, write(twin, "offset", pages, statements_at(offset), candidates(offset),
                                         year=2024))
    assert held(out["quarantine"]) == [] and set(out["years"]["2024"]) == {"pdf_single", "unverified"}
    assert accounts(capsys, twin)["revenue"]["2024"]["value"] == str(1200 * 10**6)


# ---- the label overrides ----------------------------------------------------------------------------

TURNOVER = ["--from", "2022-01-01", "--to", "2024-12-31", "--reason", "Acme prints its revenue as Turnover"]


def _turnover(capsys, tmp_path):
    """Acme's reports of 2023 and 2024 with the revenue printed «Turnover», and an override for it."""
    for year in (2023, 2024):
        lines = relabel(acme_statements(year), "Revenue", "Turnover")
        pdf_import(capsys, tmp_path, acme(tmp_path, year, lines=lines), ref=COMPANY if year == 2024 else ISIN)
    code, created = run(capsys, tmp_path, "override", COMPANY, "Turnover", "revenue", *TURNOVER)
    assert code == 0, created
    code, out = run(capsys, tmp_path, "pdf-recheck", COMPANY)
    assert code == 0 and out["label_not_mapped"] == []
    return created


def test_a_label_override_is_a_mandatory_question_of_the_interrogation(capsys, tmp_path):
    created = _turnover(capsys, tmp_path)
    run_path = tmp_path / "notes" / "acme.json"
    code = main(["report-tables", COMPANY, "--years", "10", "--run", str(run_path)], env=env(tmp_path))
    capsys.readouterr()
    assert code == 0
    written = json.loads(run_path.read_text(encoding="utf-8"))
    assert mandatory_items(written) == [("override", created["id"])]
    [judgement] = written["judgements"]["overrides"]
    assert (judgement["key"], judgement["line_item"]) == ("Turnover", "revenue")
    assert judgement["effect"] == "applied"
    assert judgement["figures"] > 0


def test_a_removed_label_override_puts_its_figures_back_to_label_not_mapped(capsys, tmp_path):
    created = _turnover(capsys, tmp_path)
    assert accounts(capsys, tmp_path)["revenue"]["2024"]["value"] == str(1200 * 10**6)
    code, _ = run(capsys, tmp_path, "override", "remove", str(created["id"]))
    assert code == 0
    code, out = run(capsys, tmp_path, "pdf-recheck", COMPANY)
    assert code == 0
    assert {e["label"] for e in out["label_not_mapped"]} == {"Turnover"} and len(out["label_not_mapped"]) == 4
    pdf = gaps(capsys, tmp_path)["pdf"]
    # the unmapped row voids the ebit table, so its other rows are covered by no check (finding 6)
    ebit = {(label, "no_check") for label in ("Cost of sales", "Operating expenses", "Operating profit")}
    assert {(q["label"], q["check"]) for q in held(pdf["quarantine"])} == {
        ("Turnover", "label_not_mapped"), *ebit}
    revenue = [f for f in store_of(tmp_path).facts(COMPANY, source=Source.PDF) if f.line_item == "revenue"]
    assert not [f for f in revenue if f.value is not None or (f.detail or {}).get("override_id")]


def test_every_figure_using_a_label_override_carries_the_mark_J(capsys, tmp_path):
    created = _turnover(capsys, tmp_path)
    values = accounts(capsys, tmp_path)
    using = [(line, year, cell) for line, by_year in values.items() for year, cell in by_year.items()
             if cell["detail"].get("override_id") == created["id"]]
    assert {(line, year) for line, year, _ in using} == {("revenue", "2022"), ("revenue", "2023"),
                                                         ("revenue", "2024")}
    assert all(cell["mark"].endswith("J") and "judgement" in cell["flags"] for _, _, cell in using)
    derived = values["gross_profit"]  # a figure derived from it uses it too
    assert all("J" in derived[year]["mark"] for year in ("2022", "2023", "2024"))
    assert not [cell for cell in values["total_assets"].values() if "J" in cell["mark"]]
    [row] = gaps(capsys, tmp_path)["overrides"]
    assert (row["effect"], row["figures"]) == ("applied", len(using))


def test_two_label_overrides_that_disagree_refuse_the_reading_and_removing_one_passes(capsys, tmp_path):
    _turnover(capsys, tmp_path)
    # the store keeps one override per key as written; the reading matches the label as normalised, so
    # «turnover:» is a second override of the same label, to another line, for 2024
    code, other = run(capsys, tmp_path, "override", COMPANY, "turnover:", "other_operating", "--from",
                      "2024-01-01", "--to", "2024-12-31", "--reason", "Turnover is something else in 2024")
    assert code == 0, other
    code, out = run(capsys, tmp_path, "pdf-recheck", COMPANY)
    assert code == 0
    pdf = gaps(capsys, tmp_path)["pdf"]
    conflict = [q for q in pdf["quarantine"] if q["check"] == "label_override_conflict"]
    assert conflict and {q["label"] for q in conflict} == {"Turnover"}
    # a row in conflict voids the ebit table of its report for both columns: the comparative's rows are then
    # covered by no check and are quarantined too (final review, finding 6)
    assert {(q["label"], q["check"]) for q in held(pdf["quarantine"])
            if q["check"] != "label_override_conflict"} == {
        (label, "no_check")
        for label in ("Turnover", "Cost of sales", "Operating expenses", "Operating profit")}
    assert refused(accounts(capsys, tmp_path)["revenue"]["2024"])

    code, _ = run(capsys, tmp_path, "override", "remove", str(other["id"]))
    assert code == 0
    code, out = run(capsys, tmp_path, "pdf-recheck", COMPANY)
    assert code == 0 and held(gaps(capsys, tmp_path)["pdf"]["quarantine"]) == []
    assert accounts(capsys, tmp_path)["revenue"]["2024"]["value"] == str(1200 * 10**6)


# ---- the trap PDFs of decision 0003 ------------------------------------------------------------------

TRAP_COMPANY = {**acme_candidates("none.pdf", TRAP_YEAR)["company"], **SWISS}


def _trap(tmp_path, kind, *, read=None):
    """A trap PDF, with its printed page number at the foot, and its candidates file in ``reports/``: the
    candidates read what the image shows, or what ``read`` makes of them."""
    folder = tmp_path / "reports"
    folder.mkdir(exist_ok=True)
    trap = trap_pdf(folder / f"{kind}.pdf", kind, footer="1")
    path = folder / f"{kind}.json"
    candidates = read(trap.candidates) if read else trap.candidates
    path.write_text(json.dumps({"format": "valor-pdf-candidates/1", "company": TRAP_COMPANY,
                                "report": trap.header, "candidates": candidates}), encoding="utf-8")
    return trap, path


@pytest.mark.parametrize("kind, why", [("digits", "value_not_in_row"), ("sign", "value_not_in_row"),
                                       ("columns", "value_in_other_column"),
                                       ("missing_line", "label_not_on_page"), ("scale", "value_not_in_row")])
def test_each_trap_pdf_is_rejected_by_the_check_that_seeds_it_with_its_exact_reason(capsys, tmp_path, kind,
                                                                                    why):
    assert TRAP_WHY[kind] == why
    trap, path = _trap(tmp_path, kind)
    out = pdf_import(capsys, tmp_path, path)
    assert out["quarantine"], kind
    # check 0 (stored as text_lookup), with the reason the trap seeds: never a scan, never an unknown column
    seeded = [q for q in out["quarantine"] if q["check"] != "no_check"]
    assert seeded and {(q["check"], code_of(q["why"])) for q in seeded} == {("text_lookup", why)}
    # a row check 0 refuses voids its table for both columns: the rows left with no check of check 1 go to
    # the quarantine too (final review, finding 6), never into the store
    assert all("check 1" in q["why"] for q in out["quarantine"] if q["check"] == "no_check")
    assert not [q for q in out["quarantine"] if "no_text_layer" in q["why"] or "column_unknown" in q["why"]]
    year = {c["id"]: c["year"] for c in trap.candidates}
    stored = {(f.line_item, f.fiscal_year): f for f in store_of(tmp_path).facts(COMPANY, source=Source.PDF)}
    for q in out["quarantine"]:
        if q["line_item"] is not None:
            assert stored[(q["line_item"], year[q["cid"]])].value is None, q


def test_the_control_trap_pdf_passes_every_check(capsys, tmp_path):
    assert set(TRAP_KINDS) == {"control", *TRAP_WHY} and TRAP_WHY["control"] is None
    trap, path = _trap(tmp_path, "control")
    out = pdf_import(capsys, tmp_path, path)
    assert out["quarantine"] == [] and out["read"] == len(trap.candidates) and out["unverified"] == 0
    assert {status for year in out["years"].values() for status in year} == {"pdf_single"}
    checks = accounts(capsys, tmp_path)["revenue"]["2024"]["detail"]["checks"]
    assert (checks["0"], checks["0b"], checks["4"]) == ("pass", "pass", "pass")
    assert "table:income" in checks["1"]


def _as_the_layer_reads(candidates):
    """The figures of the scale trap's text layer, a thousand times those of its image, still read as
    millions: the text layer agrees with them, so check 0 passes."""
    out = []
    for c in candidates:
        value = printed.parse(c["printed"], decimal=".", thousands=",", negative="parentheses")
        out.append({**c, "printed": EN.render(value * 1000)})
    return out


def test_the_scale_trap_is_also_caught_by_check_4_against_a_second_report_that_prints_the_visible_scale(
        capsys, tmp_path):
    trap, path = _trap(tmp_path, "scale", read=_as_the_layer_reads)
    alone = pdf_import(capsys, tmp_path, path)
    assert alone["quarantine"] == []  # alone, the report adds up and its layer agrees: nothing sees it
    visible = {"income": [  # report 2025 prints its comparative, 2024, as the trap's image does
        Line("Revenue", Decimal(1300), Decimal(1234), table="income", role="part"),
        Line("Costs", Decimal(-1080), Decimal(-1024), table="income", role="part"),
        Line("Net profit", Decimal(220), Decimal(210), table="income", role="total")]}
    pdf_import(capsys, tmp_path, acme(tmp_path, 2025, lines=visible), ref=COMPANY)
    pdf = gaps(capsys, tmp_path)["pdf"]
    mine = [q for q in pdf["quarantine"] if q["report_id"] == trap.header["sha256"]]
    assert len(mine) == len(trap.candidates) and {q["check"] for q in mine} == {"scale"}
    values = accounts(capsys, tmp_path)
    for year in ("2023", "2024"):
        assert refused(values["revenue"][year]) and values["revenue"][year]["reason"] == (
            "pdf_check_failed:scale")


def test_the_same_printed_value_in_the_other_year_column_is_refused_and_the_right_column_passes(
        capsys, tmp_path):
    def other_column(candidates):  # the revenue of 2024 cited with the figure printed under 2023
        return [{**c, "printed": "1,150"} if c["label"] == "Revenue" and c["column"] == "current" else c
                for c in candidates]

    out = pdf_import(capsys, tmp_path, acme(tmp_path, 2024, edit=other_column))
    [row] = [q for q in out["quarantine"] if q["check"] == "text_lookup"]
    assert row["line_item"] == "revenue" and code_of(row["why"]) == "value_in_other_column"
    twin = tmp_path / "twin"
    assert held(pdf_import(capsys, twin, acme(twin, 2024))["quarantine"]) == []


def test_a_nestle_style_report_with_a_space_of_thousands_passes_end_to_end(capsys, tmp_path):
    def big(year):  # Acme 77 times larger, so that its figures are grouped by thousands: «92 400»
        return {name: [replace(ln, current=ln.current * 77, comparative=ln.comparative * 77) for ln in lines]
                for name, lines in acme_statements(year).items()}

    path = acme(tmp_path, 2024, lines=big(2024), fmt=SPACE)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["report"]["thousands"] == " "
    assert cells(data["candidates"], "Revenue", "current")[0]["printed"] == "92 400"
    out = pdf_import(capsys, tmp_path, path)
    assert held(out["quarantine"]) == [] and unverified(out) == 0
    revenue = accounts(capsys, tmp_path)["revenue"]["2024"]
    assert revenue["value"] == str(92400 * 10**6) and revenue["detail"]["printed"] == "92 400"
    assert revenue["detail"]["checks"]["0"] == "pass"


# ---- the file and the scan -----------------------------------------------------------------------------


def test_a_candidates_file_written_for_one_version_of_the_pdf_is_refused_when_the_file_is_replaced(
        capsys, tmp_path):
    path = acme(tmp_path, 2024)
    pdf = tmp_path / "reports" / "acme-2024.pdf"
    old = pdf.read_bytes()
    corrected = acme(tmp_path, 2024, name="corrected", lines=tweak(acme_statements(2024), "Inventories",
                                                                     current=1))
    pdf.write_bytes((tmp_path / "reports" / "corrected.pdf").read_bytes())  # the file replaced under it
    code, err = run(capsys, tmp_path, "pdf-import", ISIN, str(path))
    assert (code, err.get("error")) == (1, "pdf_hash_differs") and "read it again" in err["message"]
    assert store_of(tmp_path).companies() == []

    pdf.write_bytes(old)
    out = pdf_import(capsys, tmp_path, path)
    copy = tmp_path / "data" / "documents" / "pdf" / f"{out['report']['report_id']}.pdf"
    copy.write_bytes((tmp_path / "reports" / "corrected.pdf").read_bytes())  # and now the stored copy
    code, err = run(capsys, tmp_path, "pdf-recheck", COMPANY)
    assert (code, err.get("error")) == (1, "pdf_hash_differs")
    assert out["report"]["report_id"] in err["message"]

    copy.write_bytes(old)
    code, again = run(capsys, tmp_path, "pdf-recheck", COMPANY)
    assert code == 0 and again["quarantined"] == 2 * len(UNCOVERED)  # only the rows no check covers
    assert hashlib.sha256(copy.read_bytes()).hexdigest() == out["report"]["report_id"]
    twin = tmp_path / "twin"  # the corrected PDF passes with the candidates written for it
    (twin / "reports").mkdir(parents=True)
    for suffix in (".pdf", ".json"):
        (twin / "reports" / f"corrected{suffix}").write_bytes(corrected.with_suffix(suffix).read_bytes())
    assert held(pdf_import(capsys, twin, twin / "reports" / "corrected.json")["quarantine"]) == []


def test_a_scanned_report_is_never_pdf_checked_whatever_claude_read(capsys, tmp_path):
    """Claude read the right figures off the images, but nothing the engine can check says so. A statement
    whose declared page is a scan is refused as ``page``; a candidate on a scanned continuation page as
    ``text_lookup`` with ``no_text_layer``. Neither leaves a value nor any state of a PDF figure."""
    balance = [ln for ln in acme_statements(2024)["balance"] if ln.label not in SKIP]
    lines = ("cash", "trade_receivables", "total_assets", "total_equity")

    declared = tmp_path / "declared"  # the balance sheet's own page is a scan
    out = pdf_import(capsys, declared, acme(declared, 2024, scanned=("balance",)))
    rows = [q for q in out["quarantine"] if q["cid"] in _ids(declared, "balance")]
    assert len(rows) == 2 * len(balance) and {q["check"] for q in rows} == {"page"}
    assert all("cannot be read" in q["why"] and "PDF page 3" in q["why"] for q in rows)
    _never_checked(capsys, declared, lines)

    continued = tmp_path / "continued"  # read again off a scanned continuation page
    page = Page("Consolidated balance sheet (EUR million), continued",
                tuple((ln.label, ln.current, ln.comparative) for ln in balance), footer="4", text_layer=False)

    def scanned(candidates):
        return [{**c, "page": 5} if c["statement"] == "balance" else c for c in candidates]

    out = pdf_import(capsys, continued, acme(continued, 2024, edit=scanned, extra_pages=[page]))
    rows = [q for q in out["quarantine"] if q["cid"] in _ids(continued, "balance")]
    assert len(rows) == 2 * len(balance) and {q["check"] for q in rows} == {"text_lookup"}
    assert all(code_of(q["why"]) == "no_text_layer" for q in rows)
    _never_checked(capsys, continued, lines)
    assert accounts(capsys, continued)["revenue"]["2024"]["status"] == "pdf_single"  # the rest is read


def _ids(tmp_path, statement) -> set[str]:
    data = json.loads((tmp_path / "reports" / "acme-2024.json").read_text(encoding="utf-8"))
    return {c["id"] for c in data["candidates"] if c["statement"] == statement}


def _never_checked(capsys, tmp_path, lines):
    values = accounts(capsys, tmp_path)
    for line in lines:
        assert values[line], line
        for cell in values[line].values():
            assert cell["value"] is None and cell["status"] not in PDF_STATES, (line, cell)


# ---- final re-review, the one-year shift: a January to March close proves its period_end ----------------


def _shifted(candidates: list[dict], by: int) -> list[dict]:
    return [{**c, "year": c["year"] + by} for c in candidates]


def _dated(when: str) -> dict[str, str]:
    """The statements' titles printing the close in full, as a balance sheet's column heading does."""
    return {name: title.replace(" (EUR million)", f" at {when} (EUR million)")
            for name, title in TITLES.items()}


def _stored(whole) -> list[tuple]:
    return sorted((f.fiscal_year, f.period_end, f.value) for f in store_of(whole).facts(COMPANY)
                  if f.line_item in ("revenue", "total_assets") and f.value is not None)


JANUARY = dict(period_start="2018-02-01", period_end="2019-01-31",
               comparative={"period_start": "2017-02-01", "period_end": "2018-01-31"})
JANUARY_EARLY = dict(fiscal_year=2017, period_start="2017-02-01", period_end="2018-01-31",
                     comparative={"period_start": "2016-02-01", "period_end": "2017-01-31"})


def test_a_january_close_shifted_a_year_early_is_refused_as_date_unproven(capsys, tmp_path):
    """Final re-review (section E): for a period_end in January to March, the years a page prints do not
    tell the two conventions apart (Inditex prints the year to 31 January 2019 as «2018»), so a header
    with every date a year early passed check 0 and stored the year to 2019-01-31 as fiscal year 2017.
    Check 0 now needs period_end printed as a full date on a statement page of the report."""
    right = tmp_path / "right"
    out = pdf_import(capsys, right, acme(right, 2018, titles=_dated("31 January 2019"), **JANUARY))
    assert "date_unproven" not in {q["check"] for q in out["quarantine"]}
    assert (2018, "2019-01-31", Decimal(900) * 10**6) in [(y, str(e), v) for y, e, v in _stored(right)]

    wrong = tmp_path / "wrong"  # every date a year early, the years with them: no page prints its end
    out = pdf_import(capsys, wrong, acme(wrong, 2018, edit=lambda c: _shifted(c, -1), **JANUARY_EARLY))
    assert out["quarantine"] and {q["check"] for q in out["quarantine"]} == {"date_unproven"}
    assert "2018-01-31" in out["quarantine"][0]["why"]
    assert _stored(wrong) == []

    # the page prints both closes, as a balance sheet's heading does: the comparative's is the header's
    # period_end, a year early, and the later close the page prints gives the shift away
    both = tmp_path / "both"
    out = pdf_import(capsys, both, acme(both, 2018, titles=_dated("31 January 2019 and 31 January 2018"),
                                        edit=lambda c: _shifted(c, -1), **JANUARY_EARLY))
    assert out["quarantine"] and {q["check"] for q in out["quarantine"]} == {"date_unproven"}
    assert "2019-01-31" in out["quarantine"][0]["why"]
    assert _stored(both) == []


def test_a_march_close_shifted_a_year_late_is_refused_as_date_unproven(capsys, tmp_path):
    # the UK convention: the year to 31 March 2020 is printed «2020» and is fiscal year 2019
    right = tmp_path / "right"
    pdf_import(capsys, right, acme(right, 2020, fiscal_year=2019, period_start="2019-04-01",
                                   period_end="2020-03-31", titles=_dated("31 March 2020"),
                                   comparative={"period_start": "2018-04-01", "period_end": "2019-03-31"},
                                   edit=lambda c: _shifted(c, -1)))
    assert [y for y, _, _ in _stored(right)] == [2018, 2018, 2019, 2019]
    late = dict(period_start="2020-04-01", period_end="2021-03-31",
                comparative={"period_start": "2019-04-01", "period_end": "2020-03-31"})
    wrong = tmp_path / "wrong"  # every date a year late
    out = pdf_import(capsys, wrong, acme(wrong, 2020, **late))
    assert out["quarantine"] and {q["check"] for q in out["quarantine"]} == {"date_unproven"}
    assert _stored(wrong) == []
    # the same header on pages that print the true close in full: still refused, they print no 2021-03-31
    dated = tmp_path / "dated"
    out = pdf_import(capsys, dated, acme(dated, 2020, titles=_dated("31 March 2020"), **late))
    assert {q["check"] for q in out["quarantine"]} == {"date_unproven"} and _stored(dated) == []


@pytest.mark.parametrize("printed", ["31 January 2019", "January 31, 2019", "31/01/2019", "31.01.2019",
                                     "2019-01-31", "31 Jan 2019"])
def test_the_full_date_is_read_in_the_common_formats(capsys, tmp_path, printed):
    out = pdf_import(capsys, tmp_path, acme(tmp_path, 2018, titles=_dated(printed), **JANUARY))
    assert "date_unproven" not in {q["check"] for q in out["quarantine"]}, printed
    assert _stored(tmp_path), printed


def test_a_december_close_needs_no_full_date(capsys, tmp_path):
    out = pdf_import(capsys, tmp_path, acme(tmp_path, 2024))  # the pages print the years alone
    assert "date_unproven" not in {q["check"] for q in out["quarantine"]}
    assert _stored(tmp_path)


def test_a_stacked_heading_is_read_row_by_row_never_across_rows(tmp_path, monkeypatch):
    """Final re-check, m-1: «At 31 January» printed over the years, oldest first («2018 2019»), joined into
    one string read as the comparative's close alone, so a header a year early found its own period_end
    and passed. Dates are read within each row: such a heading prints no full date, and both headers are
    refused (a refusal, never a pass)."""
    import dataclasses
    from datetime import date

    from valor.pdf import candidates as pdf_candidates
    from valor.pdf import checks
    from valor.pdf.text import Row, Word

    def rows_of(*lines):
        return [Row(20.0 * n, 20.0 * n + 9, tuple(Word(w, 10.0 * i, 10.0 * i + 9, 20.0 * n, 20.0 * n + 9)
                                                  for i, w in enumerate(line.split())))
                for n, line in enumerate(lines)]

    header = pdf_candidates.load(acme(tmp_path, 2018, **JANUARY)).report

    def unproven(end, lines):
        monkeypatch.setattr(checks.text, "rows", lambda pdf, page: rows_of(*lines))
        return checks.date_unproven(tmp_path / "x.pdf", dataclasses.replace(header, period_end=end))

    right, early = date(2019, 1, 31), date(2018, 1, 31)
    for years in ("2018 2019", "2019 2018"):
        stacked = ["Consolidated balance sheet At 31 January At 31 January", years]
        assert unproven(early, stacked) is not None, years
        assert unproven(right, stacked) is not None, years  # no row prints a full date
    flat = ["Consolidated balance sheet 31 January 2019 31 January 2018"]
    assert unproven(right, flat) is None and unproven(early, flat) is not None


def test_a_leap_year_close_shifted_a_year_early_is_still_refused(capsys, tmp_path):
    """Final re-check, m-2: a January close of a leap year is 366 days from the next (31 January 2024 to 31
    January 2025 spans 29 February), so the «close a year later» rule needs its YEAR_GAP_DAYS tolerance."""
    early = dict(fiscal_year=2023, period_start="2023-02-01", period_end="2024-01-31",
                 comparative={"period_start": "2022-02-01", "period_end": "2023-01-31"})
    both = _dated("31 January 2025 and 31 January 2024")
    out = pdf_import(capsys, tmp_path, acme(tmp_path, 2024, titles=both, edit=lambda c: _shifted(c, -1),
                                            **early))
    assert out["quarantine"] and {q["check"] for q in out["quarantine"]} == {"date_unproven"}
    assert "2025-01-31" in out["quarantine"][0]["why"]
    assert _stored(tmp_path) == []
