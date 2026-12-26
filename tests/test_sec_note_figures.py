"""The four frozen SEC companies through the readable summary (Plan 8, Task 16).

None of them keeps client funds, so what must hold is the other half of the rule: the labels and the figures
that were there stay byte for byte, nothing says «toda la caja» or «caja propia», and the only change is the
one the spec asks for: a growth over ten years the filings cannot give falls back to the one over five, and
says so. The figures of the summary are today's (Plan 7), read on the frozen data before this plan touched
anything.
"""

import json
import shutil
from decimal import Decimal
from types import SimpleNamespace

import pytest
from golden_support import golden_cache
from golden_tables import MICRON, MICRON_LEASE_PRINCIPAL
from note_support import labels, note_lines, refs
from summary_support import with_marks
from test_pluxee_golden import run

from valor import cli
from valor.calc import Grid
from valor.config import load_config
from valor.metrics.capex import fcf_simple, fcf_simple_flow
from valor.report import OWN_CASH_HINT

D = Decimal
M = 10**6
NO_FIGURE = "—"  # no quote is stored in these folders: a yield over an EV has no figure to show
LAST = {"AAPL": 2025, "KO": 2025, "WMT": 2026, "MU": 2026}  # the last stored fiscal year of each company


def rows(ticker, roce, roic, debt, cover, sales, eps, roic_label="ROIC medio (5 años)"):
    """The eight rows of the summary: the label of each and where its value cell starts."""
    yields = [f"Rentabilidad FCF normalizado sobre VE ajustado ({LAST[ticker]})",
              f"Rentabilidad FCF normalizado sobre VE conservador ({LAST[ticker]})"]
    return [("ROCE medio (5 años)", roce), (roic_label, roic), (yields[0], NO_FIGURE), (yields[1], NO_FIGURE),
            ("Deuda financiera neta / EBIT", debt), ("Cobertura de intereses", cover),
            ("Ventas, CAGR 5 años", sales), ("BPA diluido, CAGR 5 años", eps)]


# The figures and marks of today's summary on each frozen company, read before this plan changed anything. The
# two growth rows are the five-year fallback of a ten-year figure the filings cannot give (history from 2017).
SUMMARY = {
    "AAPL": rows("AAPL", "58,7 % ✓", "89,2 % ✓J", "0,3x ✓J", "—", "8,7 % ✓", "17,9 % ✓"),
    "KO": rows("KO", "15,0 % ✓", "—", "—", "8,3x ✓", "7,7 % ✓", "11,2 % ✓"),
    "WMT": rows("WMT", "16,5 % ✓", "16,1 % ✓", "1,1x ✓", "12,9x ✓", "4,9 % ✓", "11,5 % ✓"),
    "MU": rows("MU", "21,5 % ✓", "36,0 % ✓JN", "Caja neta 0,4x ✓J", "937,2x ✓J", "36,9 % ✓", "70,6 % ✓",
               roic_label="ROIC medio (4 años)"),
}


def build(ticker: str, factory) -> SimpleNamespace:
    root = factory.mktemp(ticker.lower())
    shutil.copytree(golden_cache(ticker), root / "cache")
    env = {"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1"}
    assert run(env, "fetch", ticker, "--years", "12")[0] == 0
    code, out = run(env, "report-tables", ticker)
    assert code == 0, out
    ctx = cli.build_context(load_config(env))
    try:
        all_facts = cli._facts(ctx, ctx.store.company(ticker))
    finally:
        ctx.store.close()
    facts = {(f.line_item, f.fiscal_year): f.value for f in all_facts}
    return SimpleNamespace(ticker=ticker, tables=out["tables"], all_facts=all_facts, facts=facts)


@pytest.fixture(scope="module", params=sorted(SUMMARY))
def sec(request, tmp_path_factory):
    return build(request.param, tmp_path_factory)


def growth_text(facts, line: str, last: int) -> str:
    """The compound growth over the five years to ``last``, by hand from the two stored figures."""
    ratio = float(facts[(line, last)]) / float(facts[(line, last - 5)])
    return f"{(ratio ** 0.2 - 1) * 100:.1f}".replace(".", ",") + " %"


def last_year(summary: str) -> int:
    return int(summary.split("(ejercicio ")[1].split(")")[0])


def test_the_summary_keeps_the_figures_of_today_and_the_growth_falls_back_to_five_years(sec):
    summary = sec.tables["summary_figures"]
    assert labels(summary) == [label for label, _ in SUMMARY[sec.ticker]]
    shown = with_marks(summary)
    for label, start in SUMMARY[sec.ticker]:
        assert shown[label].startswith(start), (sec.ticker, label, shown[label])


def test_the_growth_rows_are_the_hand_growth_over_five_years_and_say_why_it_is_not_ten(sec):
    summary = sec.tables["summary_figures"]
    last, shown = last_year(summary), with_marks(summary)
    numbered = {number: text for number, text in note_lines(summary) if number is not None}
    for label, line, base in (("Ventas, CAGR 5 años", "revenue", "Ventas"),
                              ("BPA diluido, CAGR 5 años", "eps_diluted", "BPA diluido")):
        assert shown[label].startswith(growth_text(sec.facts, line, last) + " ✓"), (sec.ticker, label)
        prefix = (f"Crecimiento anual compuesto sobre 5 años, no sobre 10: {base}, CAGR 10 años no está "
                  "disponible (")
        assert any(numbered.get(number, "").startswith(prefix) for number in refs(shown[label])), label


def test_a_company_without_client_funds_says_nothing_of_the_cash_basis(sec):
    everything = json.dumps(sec.tables, ensure_ascii=False)
    for text in ("toda la caja", "solo caja propia", "Caja propia", "own-cash", OWN_CASH_HINT):
        assert text not in everything, (sec.ticker, text)
    solidity = set(labels(sec.tables["metrics_solidity"]))
    assert {"Liquidez", "Deuda financiera neta", "Deuda neta / EBIT"} <= solidity


@pytest.fixture(scope="module")
def micron(tmp_path_factory):
    return build("MU", tmp_path_factory)


def test_micron_simple_flow_does_not_charge_the_lease_principal_its_debt_already_holds(micron):
    grid = Grid(micron.all_facts, ())
    for year in (2021, 2022, 2023):
        by_hand = (D(MICRON["cfo"][year]) + D(MICRON["capex_ppe"][year])) * M  # operations less the capex
        flow, simple = fcf_simple_flow(grid, year), fcf_simple(grid, year)
        assert flow.value == by_hand, year
        assert simple.value == by_hand - MICRON_LEASE_PRINCIPAL[year] * M, year  # what the old flow said
        assert flow.mark == "✓J" and "leases_inside_debt" in flow.notes, year
        assert "leases_inside_debt" not in simple.notes, year
    assert D(MICRON["cfo"][2023]) + D(MICRON["capex_ppe"][2023]) == -6117  # no growth capex: 1,559 - 7,676
