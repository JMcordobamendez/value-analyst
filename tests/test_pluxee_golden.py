"""Pluxee's frozen ESEF reports: what the spec asks of the final test, before the real run (Plan 7, Task 9).

The cache is captured once with the network (tools/capture_esef.py PLUXEE); without it these tests skip, and
under ``VALOR_REQUIRE_ESEF_GOLDEN=1`` they fail.
"""

import io
import json
import os
import shutil
from contextlib import redirect_stdout
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from valor import cli, sharecount
from valor.calc import Grid
from valor.config import load_config
from valor.fx import FxBook
from valor.metrics import blocks, ratios
from valor.metrics.market import build_market, conservative_ev
from valor.sharecount import ShareCountError
from valor.store import QuoteRow

GOLDEN = Path(__file__).parent / "golden" / "esef" / "PLUXEE"
LEI = "213800RQNIQT48SEEO85"
ID = f"lei:{LEI}"
ISIN = "NL0015001W49"  # the only NL ISIN GLEIF links to the LEI in the capture (the other 18 are FR)
FETCH = [LEI, "--isin", ISIN, "--ticker", "PLX", "--years", "12"]
M = Decimal(10**6)
FLOAT = [
    ["override", "PLX", "plx:ValueInCirculationAndRelatedPayables", "client_funds_obligations", "--from",
     "2023-08-31", "--to", "2026-08-31", "--reason",
     "value in circulation and funds payable: the vouchers' float, owed to clients"],
    ["override", "PLX", "plx:RestrictedCashRelatedToTheFloat", "client_funds_assets", "--from", "2023-08-31",
     "--to", "2026-08-31", "--reason", "cash restricted to the float: it backs the value in circulation"],
]
QUOTE = QuoteRow(ID, "2026-11-18T17:35:00", "agreed", Decimal("20"), "EUR", "2026-11-18", None,
                 {"reason": None})
OFFICIAL = {"status": "ok", "shares": "137640289", "as_of": "2026-08-31", "source": "annual_report_pdf",
            "pdf_sha256": "ab" * 32, "pdf_page": 4, "share_count_id": 1}


def _cache() -> Path:
    cache = GOLDEN / "cache"
    if not cache.is_dir():
        message = "no frozen ESEF fixture for PLUXEE: Plan 7, Task 9 (tools/capture_esef.py)"
        if os.environ.get("VALOR_REQUIRE_ESEF_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    return cache


def run(env, *argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = cli.main(list(argv), env=env)
    return code, json.loads(out.getvalue())


class Pluxee:
    """A data folder of its own: Pluxee fetched from the frozen cache, with the overrides given and fetched
    again after them."""

    def __init__(self, root: Path, overrides=()):
        self.env = {"VALOR_DATA_DIR": str(root / "data"), "VALOR_OFFLINE": "1"}
        shutil.copytree(_cache(), root / "data" / "cache")
        self.fetched = run(self.env, "fetch", *FETCH)
        assert self.fetched[0] == 0, self.fetched[1]
        for argv in overrides:
            code, out = run(self.env, *argv)
            assert code == 0, out
        if overrides:
            assert run(self.env, "fetch", *FETCH)[0] == 0
        ctx = cli.build_context(load_config(self.env))
        self.company = ctx.store.company(ID)
        self.all_facts = cli._facts(ctx, self.company)
        self.facts = {(f.line_item, f.fiscal_year): f for f in self.all_facts}
        self.grid = Grid(self.all_facts, ())
        self.gaps = ctx.store.gaps(ID)

    def market(self, official=None):
        company = self.company
        if official is not None:
            company = replace(company, detail={**(company.detail or {}), "official_count": official})
        return build_market(company, QUOTE, FxBook({}), date(2026, 11, 19))


@pytest.fixture(scope="module")
def pluxee(tmp_path_factory):
    return Pluxee(tmp_path_factory.mktemp("pluxee"))


@pytest.fixture(scope="module")
def pluxee_with_float(tmp_path_factory):
    return Pluxee(tmp_path_factory.mktemp("pluxee-float"), FLOAT)


def test_pluxee_is_an_august_company_with_a_short_history_and_not_a_financial_one(pluxee):
    assert pluxee.fetched[0] == 0 and "out_of_scope" not in json.dumps(pluxee.fetched[1])
    history = run(pluxee.env, "accounts", "PLX", "--years", "10")[1]["history"]
    assert history["short"] is True and history["first"] == 2023
    assert {f.period_end[5:] for f in pluxee.all_facts if f.value is not None} == {"08-31"}


def test_pluxee_2023_is_the_comparative_of_a_later_report_with_no_report_of_its_own(pluxee):
    of_2023 = {f.document for f in pluxee.all_facts if f.fiscal_year == 2023 and f.value is not None}
    later = {f.document for f in pluxee.all_facts if f.fiscal_year > 2023 and f.value is not None}
    assert of_2023 and of_2023 <= later


def test_pluxee_client_funds_stay_out_of_cash_net_debt_and_the_ev(pluxee, pluxee_with_float):
    funds, plain = pluxee_with_float, pluxee
    assert funds.facts[("client_funds_obligations", 2026)].value == 3906 * M
    assert funds.facts[("client_funds_assets", 2026)].value == 922 * M
    assert funds.facts[("cash", 2026)].value == plain.facts[("cash", 2026)].value == 1306 * M
    assert [ratios.client_float(funds.grid, y).value for y in (2023, 2024)] == [-2607 * M, -2755 * M]
    assert blocks.liquid(funds.grid, 2026).value == blocks.liquid(plain.grid, 2026).value  # never cash
    with_float = conservative_ev(funds.grid, 2026, funds.market(OFFICIAL)).value
    without = conservative_ev(plain.grid, 2026, plain.market(OFFICIAL)).value
    assert without - with_float == 3906 * M  # the obligations to clients come out of the conservative EV


def test_pluxee_unmapped_short_term_debt_is_a_gap_not_a_silent_zero(pluxee):
    gaps = [g for g in pluxee.gaps if g["concept"] == "plx:CurrentBorrowingsAndFinancialDebts"]
    assert any(g["period_end"] == "2026-08-31" for g in gaps)
    assert gaps[0]["detail"].get("label")  # its evidence: the extension's own label


def test_pluxee_esef_share_counts_are_not_the_ordinary_shares_and_never_make_the_market_cap(pluxee):
    assert pluxee.facts[("shares_issued", 2026)].value == 204_371_997
    m = pluxee.market()
    assert m.shares.reason == "cover_share_count_not_available" and m.cap.value is None


def test_a_share_count_from_the_esef_issued_line_is_refused_by_the_cross_check(pluxee):
    with pytest.raises(ShareCountError, match="1.455") as refused:
        sharecount.cross_check(pluxee.all_facts, 2026, 204_371_997)
    assert refused.value.code == "share_count_cross_check"


def test_pluxee_short_history_rows_leave_the_growth_and_stability_tables_and_are_named(pluxee):
    """C3 on a real short history: four stored years, so the CAGR rows and the ROIC stability row go."""
    code, out = run(pluxee.env, "report-tables", "PLX", "--years", "10")
    assert code == 0
    growth = out["tables"]["metrics_growth"]
    for label in ("Ventas, CAGR 5 años", "Ventas, CAGR 10 años", "BPA diluido, CAGR 5 años",
                  "BPA diluido, CAGR 10 años"):
        assert f"| {label} |" not in growth
    assert "| Ventas, variación anual |" in growth
    assert ("- Sin datos por historia corta (4 ejercicios guardados): Ventas, CAGR 5 años; "
            "Ventas, CAGR 10 años; BPA diluido, CAGR 5 años; BPA diluido, CAGR 10 años") in growth
    stability = out["tables"]["metrics_stability"]
    assert "| ROIC |" not in stability
    assert "- Sin datos por historia corta (4 ejercicios guardados): ROIC" in stability


def test_pluxee_short_history_notes_say_cuentas_only_for_the_years_it_has_none_of(pluxee):
    """2023 is stored: its missing line is named; 2020-2022 have no accounts at all."""
    code, out = run(pluxee.env, "report-tables", "PLX", "--years", "10")
    assert code == 0
    growth = out["tables"]["metrics_growth"].splitlines()
    assert "- [1] no hay cuentas de 2020-2022: la historia guardada es más corta" in growth
    # the row that only 2023's missing lines leave empty is named below, with those words
    (line,) = [x for x in growth if x.endswith("): FCF normalizado, variación anual")]
    assert "no hay cuentas de 2022: " in line
    assert "no están guardadas todas las líneas de 2023: la historia guardada es más corta" in line
