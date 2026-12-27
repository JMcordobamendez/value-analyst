"""The holding test of a PDF: a PDF has no tags, so total assets less the lines that are not stakes."""

import json
import tomllib
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from esef_support import ISIN as ESEF_ISIN
from esef_support import LEI
from pdf_support import ACME_PDF_PAGES, ACME_TITLES, EN, Line, Page, acme_statements
from test_pdf_cli import (  # noqa: F401 - labels and esef_env are fixtures
    COMPANY,
    ISIN,
    esef_env,
    imported,
    labels,
    report,
    run,
    store_of,
)

from valor import stakes
from valor.model import Source
from valor.pdf.labels import normalise

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "src/valor/data"
PPE = "Property, plant and equipment"
SHARES = "Shares in listed companies"  # a label no table knows


def test_total_assets_less_the_lines_that_are_not_stakes():
    balance = {2024: {"total_assets": Decimal(100), "cash": Decimal(3), "goodwill": Decimal(3)}}
    assert stakes.pdf_evidence(balance) == {"fiscal_year": 2024, "stakes": "0.9400"}
    assert stakes.pdf_evidence({2024: {"total_assets": Decimal(100), "ppe_net": Decimal(60)}}) is None
    assert stakes.pdf_evidence({2024: {"cash": Decimal(3)}}) is None
    assert stakes.pdf_evidence({}) is None


def test_half_is_enough_and_the_share_is_cut_never_rounded_up():
    half = {2024: {"total_assets": Decimal(100), "ppe_net": Decimal(50)}}
    assert stakes.pdf_evidence(half) == {"fiscal_year": 2024, "stakes": "0.5000"}
    thirds = {2024: {"total_assets": Decimal(3), "cash": Decimal(1)}}
    assert stakes.pdf_evidence(thirds)["stakes"] == "0.6666"
    negative = {2024: {"total_assets": Decimal(100), "ppe_net": Decimal(-60)}}  # a sign takes nothing away
    assert stakes.pdf_evidence(negative) is None


def test_the_latest_year_that_reads_a_total_is_the_one_asked():
    stakes_heavy = {"total_assets": Decimal(100)}
    plant_heavy = {"total_assets": Decimal(100), "ppe_net": Decimal(90)}
    assert stakes.pdf_evidence({2023: stakes_heavy, 2024: plant_heavy}) is None
    assert stakes.pdf_evidence({2023: plant_heavy, 2024: stakes_heavy})["fiscal_year"] == 2024
    no_total = {"cash": Decimal(1)}
    assert stakes.pdf_evidence({2023: stakes_heavy, 2024: no_total})["fiscal_year"] == 2023


def balance_of(year, *, plant=PPE, more=()):
    """Acme with its plant (56 % of assets in 2024: 820 of 1,460) printed as ``plant``, and the rows of
    ``more`` added above the total of assets."""
    statements = acme_statements(year)
    rows = [replace(ln, label=plant) if ln.label == PPE else ln for ln in statements["balance"]]
    at = [ln.label for ln in rows].index("Total assets")
    rows[at:at] = [Line(label, Decimal(value), Decimal(value)) for label, value in more]
    statements["balance"] = rows
    return statements


def holding_statements(year):
    return balance_of(year, plant=SHARES)


def candidates_of(statements, year):
    """The candidates that read every row of ``statements``, however many they are."""
    made = []
    for name, lines in statements.items():
        for ln in lines:
            cells = (("current", ln.current, year), ("comparative", ln.comparative, year - 1))
            for column, value, cyear in cells:
                cand = {"id": f"c{len(made) + 1}", "statement": name, "label": ln.label,
                        "printed": EN.render(value), "column": column, "year": cyear,
                        "page": ACME_PDF_PAGES[name], "scale": "millions", "currency": "EUR"}
                if ln.table:
                    cand.update(table=ln.table, role=ln.role, in_total=ln.in_total)
                made.append(cand)
    return made


def report_of(tmp_path, year, statements, **more):
    return report(tmp_path, year, lines=statements, candidates=candidates_of(statements, year), **more)


def imported_of(capsys, tmp_path, year, statements, **more):
    return imported(capsys, tmp_path, year, lines=statements,
                    candidates=candidates_of(statements, year), **more)


def asked(out):
    """The share of the stakes a report is asked about, or ``None`` when it asks nothing."""
    kind = out.get("kind")
    return kind["evidence"]["stakes"] if kind and kind["candidate"] else None


def edited(capsys, tmp_path, path, change):
    """``pdf-import`` of the candidates file after ``change(data)``."""
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")
    code, out = run(capsys, tmp_path, "pdf-import", ISIN, str(path))
    assert code == 0, out
    return out


def quarantined(out, label, data_path):
    """The checks the candidates of the row ``label`` were quarantined by."""
    candidates = json.loads(data_path.read_text(encoding="utf-8"))["candidates"]
    ids = {c["id"] for c in candidates if c["label"] == label}
    return {q["check"] for q in out["quarantine"] if q["cid"] in ids}


# ---- the labels that are surely no stake ------------------------------------------------------------------


def test_the_labels_of_no_stake_name_lines_that_are_not_stakes_and_never_two():
    data = tomllib.loads((DATA / "not_stakes_pdf.toml").read_text(encoding="utf-8"))
    assert set(data) <= set(stakes.NOT_STAKES)
    seen: dict[tuple[str, str], str] = {}
    for line, by_language in data.items():
        assert set(by_language) == {"en", "es", "fr", "de"}, line
        for language, found in by_language.items():
            for label in found:
                key = (language, normalise(label))
                assert seen.setdefault(key, line) == line, key
    for entry in tomllib.loads((DATA / "labels_pdf.toml").read_text(encoding="utf-8"))["label"]:
        key = (entry["language"], normalise(entry["label"]))
        if key in seen and "line" in entry:  # the list never takes for no stake what the table calls one
            assert entry["line"] in stakes.NOT_STAKES, key


def test_an_unmapped_row_of_no_stake_is_taken_away_for_the_question_alone(capsys, tmp_path):
    path = report_of(tmp_path, 2024, balance_of(2024, plant="INTANGIBLE ASSETS"))
    out = edited(capsys, tmp_path, path, lambda data: None)
    assert "kind" not in out
    assert quarantined(out, "INTANGIBLE ASSETS", path) == {"label_not_mapped"}  # still no figure
    store = store_of(tmp_path)
    assert not [f for f in store.facts(COMPANY, source=Source.PDF) if f.line_item == "other_intangibles"]


@pytest.mark.parametrize("label", ["Investments in property companies", "Intangible assets held as stakes",
                                   "Sachanlagen"])  # the German property, in an English report
def test_a_label_is_matched_whole_and_in_the_language_of_the_report(capsys, tmp_path, label):
    assert asked(imported_of(capsys, tmp_path, 2024, balance_of(2024, plant=label))) == "0.5616"


def test_a_balance_sheet_with_one_line_of_stakes_is_asked(capsys, tmp_path):
    statements = acme_statements(2024)
    stake = Line("Investments accounted for at equity", Decimal(1372), Decimal(1307))
    cash = Line("Cash and cash equivalents", Decimal(88), Decimal(88))
    rest = [ln for ln in statements["balance"] if ln.label not in (
        "Cash and cash equivalents", "Trade receivables", "Inventories", PPE)]
    statements["balance"] = [cash, stake, *rest]
    assert asked(imported_of(capsys, tmp_path, 2024, statements)) == "0.9397"


def test_a_total_and_its_breakdown_are_taken_away_once(capsys, tmp_path):
    more = [("Intangible assets", 50), ("Other intangible assets", 40)]
    out = imported_of(capsys, tmp_path, 2024, balance_of(2024, plant=SHARES, more=more))
    assert asked(out) == "0.5273"  # (820 - 50) / 1460: the larger one alone


def test_a_line_already_read_is_not_taken_away_again(capsys, tmp_path):
    more = [("Trade and other receivables", 100)]  # «Trade receivables» is read
    out = imported_of(capsys, tmp_path, 2024, balance_of(2024, plant=SHARES, more=more))
    assert asked(out) == "0.5616"


@pytest.mark.parametrize(("field", "value"), [("scale", "billions"), ("currency", "USD")])
def test_a_row_in_another_unit_than_the_total_is_not_taken_away(capsys, tmp_path, field, value):
    path = report_of(tmp_path, 2024, balance_of(2024, plant="Intangible assets"))

    def other_unit(data):
        for c in data["candidates"]:
            if c["label"] == "Intangible assets":
                c[field] = value

    assert asked(edited(capsys, tmp_path, path, other_unit)) == "0.5616"


def test_a_row_of_the_parent_company_is_not_taken_away(capsys, tmp_path):
    statements = holding_statements(2024)
    pages = [Page("Acme Holdings annual report", (), years=None, note="Annual report and accounts.")]
    for name, pdf_page in ACME_PDF_PAGES.items():
        rows = tuple((ln.label, ln.current, ln.comparative) for ln in statements[name])
        pages.append(Page(ACME_TITLES[name], rows, footer=str(pdf_page - 1), years=(2024, 2023)))
    pages.append(Page("Balance sheet of the parent company (EUR million)",
                      (("Intangible assets", Decimal(500), Decimal(500)),), footer="4", years=(2024, 2023)))
    path = report_of(tmp_path, 2024, statements, pages=pages)

    def of_the_parent(data):
        data["candidates"].append({"id": "parent", "statement": "balance", "label": "Intangible assets",
                                   "printed": "500", "column": "current", "year": 2024, "page": 5,
                                   "scale": "millions", "currency": "EUR"})

    out = edited(capsys, tmp_path, path, of_the_parent)
    assert quarantined(out, "Intangible assets", path) == {"label_not_mapped"}
    assert asked(out) == "0.5616"


def test_a_row_of_another_statement_than_the_balance_sheet_is_not_taken_away(capsys, tmp_path):
    statements = holding_statements(2024)
    statements["cash_flow"].append(Line("Intangible assets", Decimal(500), Decimal(500)))
    assert asked(imported_of(capsys, tmp_path, 2024, statements)) == "0.5616"


def test_a_row_that_is_no_figure_takes_nothing_away_and_stops_nothing(capsys, tmp_path):
    path = report_of(tmp_path, 2024, balance_of(2024, plant="Intangible assets"))

    def no_figure(data):
        for c in data["candidates"]:
            if c["label"] == "Intangible assets":
                c["printed"] = "see note 9"

    assert asked(edited(capsys, tmp_path, path, no_figure)) == "0.5616"


def test_a_row_is_held_to_no_more_than_the_total_of_assets_it_is_set_against(capsys, tmp_path):
    """A layout that defeats the page checks (a spread of two statements) quarantines every reading, which
    still counts for the question; so do the rows of no stake, or the company is asked for its layout."""
    statements = balance_of(2024, plant="Intangible assets")
    pages = [Page("Acme Holdings annual report", (), years=None, note="Annual report and accounts.")]
    for name, pdf_page in ACME_PDF_PAGES.items():
        rows = tuple((ln.label, ln.current, ln.comparative) for ln in statements[name])
        title = "Balance sheet (EUR million)" if name == "balance" else ACME_TITLES[name]
        pages.append(Page(title, rows, footer=str(pdf_page - 1), years=(2024, 2023)))
    path = report_of(tmp_path, 2024, statements, pages=pages)
    out = edited(capsys, tmp_path, path, lambda data: None)
    assert "not_consolidated" in quarantined(out, "Total assets", path)
    assert "kind" not in out


def test_a_row_of_an_interim_report_is_not_taken_away(capsys, tmp_path):
    imported(capsys, tmp_path, 2023, lines=holding_statements(2023))
    half = balance_of(2024, more=[("Intangible assets", 500)])
    out = imported_of(capsys, tmp_path, 2024, half, name="acme-half", kind="interim", months=6,
                      period_end="2024-06-30",
                      comparative={"period_start": "2023-01-01", "period_end": "2023-06-30"},
                      balance_comparative_end="2023-12-31")
    assert out["interim"] and out["kind"]["candidate"] == {"kind": "holding"}


def test_the_guide_says_how_a_pdf_only_company_takes_its_kind_back():
    path = ROOT / "plugin/skills/value-analyst/references/interrogation.md"
    guide = " ".join(path.read_text(encoding="utf-8").split())
    assert '`valor pdf-import <company> "<candidates file>" --kind auto`' in guide


def test_an_ordinary_report_asks_nothing_even_with_its_cash_in_quarantine(capsys, tmp_path):
    out = imported(capsys, tmp_path, 2024)
    assert "kind" not in out
    assert "kind" not in store_of(tmp_path).company(COMPANY).detail


def test_a_line_whose_reading_failed_is_still_no_stake(capsys, tmp_path):
    path = report(tmp_path, 2024)
    data = json.loads(path.read_text(encoding="utf-8"))
    for c in data["candidates"]:
        if c["label"] == "Property, plant and equipment" and c["column"] == "current":
            c["printed"] = "821"  # not what the page prints
    path.write_text(json.dumps(data), encoding="utf-8")
    code, out = run(capsys, tmp_path, "pdf-import", ISIN, str(path))
    assert code == 0, out
    assert ("ppe_net", "text_lookup") in {(q["line_item"], q["check"]) for q in out["quarantine"]}
    assert "kind" not in out


def test_a_report_that_is_mostly_stakes_is_asked_and_then_answered(capsys, tmp_path):
    out = imported(capsys, tmp_path, 2024, lines=holding_statements(2024))
    assert out["kind"]["candidate"] == {"kind": "holding"}
    assert any("participaciones son el" in n for n in out["notes"])
    assert run(capsys, tmp_path, "report-tables", COMPANY)[1]["error"] == "kind_undecided"
    code, again = run(capsys, tmp_path, "pdf-recheck", COMPANY)  # says it as the import does
    assert code == 0 and again["kind"]["candidate"] == {"kind": "holding"}
    assert any("participaciones son el" in n for n in again["notes"])

    path = str(report(tmp_path, 2024, lines=holding_statements(2024)))
    code, err = run(capsys, tmp_path, "pdf-import", ISIN, path, "--kind", "holding", "--kind-reason", "r")
    assert (code, err["error"]) == (1, "kind_not_ready")
    for business in ("property_owner", "developer"):
        code, err = run(capsys, tmp_path, "pdf-import", ISIN, path, "--kind", business, "--kind-reason", "r")
        assert (code, err["error"]) == (1, "kind_refused"), business

    out = imported(capsys, tmp_path, 2024, "--kind", "general", "--kind-reason", "they serve it",
                   lines=holding_statements(2024))
    assert out["kind"]["set_by_hand"]["reason"] == "they serve it" and out["kind"]["candidate"] is None
    assert not any("participaciones son el" in n for n in out["notes"])
    assert run(capsys, tmp_path, "report-tables", COMPANY)[1].get("error") != "kind_undecided"

    code, again = run(capsys, tmp_path, "pdf-recheck", COMPANY)  # the answer survives a recheck
    assert code == 0 and again["kind"]["set_by_hand"]["reason"] == "they serve it"
    assert not any("participaciones son el" in n for n in again["notes"])
    assert store_of(tmp_path).company(COMPANY).detail["kind"]["set_by_hand"]

    out = imported(capsys, tmp_path, 2023, lines=holding_statements(2023))  # and another import
    assert out["kind"]["set_by_hand"]["reason"] == "they serve it" and out["kind"]["candidate"] is None

    out = imported(capsys, tmp_path, 2024, "--kind", "auto", lines=holding_statements(2024))
    assert out["kind"]["candidate"] == {"kind": "holding"}


def test_a_general_answered_before_there_were_stakes_does_not_answer_for_them(capsys, tmp_path):
    out = imported(capsys, tmp_path, 2024, "--kind", "general", "--kind-reason", "ordinary")
    assert out["kind"]["set_by_hand"]["reason"] == "ordinary"
    out = imported(capsys, tmp_path, 2025, lines=holding_statements(2025))
    assert out["kind"]["candidate"] == {"kind": "holding"} and out["kind"]["set_by_hand"] is None


def test_auto_takes_back_the_answer_of_a_company_nothing_is_asked_about(capsys, tmp_path):
    imported(capsys, tmp_path, 2024, "--kind", "general", "--kind-reason", "ordinary")
    out = imported(capsys, tmp_path, 2024, "--kind", "auto")
    assert "kind" not in out
    assert "kind" not in store_of(tmp_path).company(COMPANY).detail


def test_the_balance_sheet_of_an_interim_report_asks_nothing(capsys, tmp_path):
    imported(capsys, tmp_path, 2023)
    out = imported(capsys, tmp_path, 2024, lines=holding_statements(2024), name="acme-half", kind="interim",
                   months=6, period_end="2024-06-30",
                   comparative={"period_start": "2023-01-01", "period_end": "2023-06-30"},
                   balance_comparative_end="2023-12-31")
    assert out["interim"] and "kind" not in out


def test_the_kind_of_a_fetched_company_is_not_answered_at_the_import(
        capsys, tmp_path, esef_env):  # noqa: F811 - the fixture
    assert run(capsys, tmp_path, "fetch", ESEF_ISIN, "--years", "3", **esef_env)[0] == 0
    path = str(report(tmp_path, 2021, company={"isin": ESEF_ISIN, "country": "ES"}))
    code, err = run(capsys, tmp_path, "pdf-import", LEI, path, "--kind", "general", "--kind-reason", "r",
                    **esef_env)
    assert (code, err["error"]) == (1, "usage") and "valor fetch" in err["message"]
    assert store_of(tmp_path).pdf_reports(f"lei:{LEI}") == []
