"""No yearly table says «FCF» alone and no mean is called «normalizado», on every frozen company."""

from datetime import date
from decimal import Decimal

import pytest
from golden_support import fetch_and_read, golden_cache, stored_company, stored_facts
from test_esef_golden import COMPANIES, World

from valor.analysis import analyse
from valor.fx import FxBook
from valor.report import market_table, metrics_tables
from valor.store import QuoteRow

REF = {"AAPL": "sec:0000320193", "KO": "sec:0000021344", "WMT": "sec:0000104169", "MU": "sec:0000723125"}


def first_cells(analysis):
    text = "\n".join([*metrics_tables(analysis).values(), market_table(analysis)])
    return [line.split("|")[1].strip() for line in text.splitlines() if line.startswith("| ")]


def check(analysis):
    labels = first_cells(analysis)
    tables = metrics_tables(analysis)
    # the cash table has four rows more than before and must still fit one block (40 lines): a second
    # table would rename the pins of the order of the tables (``metrics_cash_1``, ``metrics_cash_2``)
    assert "metrics_cash" in tables and "metrics_cash_2" not in tables
    assert "FCF" not in labels
    lines = [line for text in tables.values() for line in text.splitlines()]
    omitted = [name for line in lines if line.startswith("- Sin dato en ningún año (")
               for name in line.partition("): ")[2].split("; ")]
    assert "FCF normalizado" in labels + omitted  # with no figure in any year it is named below
    for label in labels:
        if "(5 años)" in label or "(periodo completo)" in label or "(ventana por criterio" in label:
            assert "normalizado" not in label.lower(), label  # a mean is the cash one


@pytest.mark.parametrize("ticker", sorted(REF))
def test_the_us_companies_label_the_cash_figure_and_never_call_a_mean_normalised(capsys, tmp_path, ticker):
    fetch_and_read(capsys, tmp_path, golden_cache(ticker), ticker)
    firm = stored_company(tmp_path, REF[ticker])
    price = QuoteRow(firm.company_id, "2026-10-22T09:00:00", "agreed", Decimal("100"), firm.currency,
                     "2026-10-21", None, {"reason": None})
    check(analyse(firm, stored_facts(tmp_path, firm.company_id), price, FxBook({}), today=date(2026, 10, 22)))


@pytest.mark.parametrize("name", sorted(COMPANIES))
def test_the_esef_companies_label_the_cash_figure_and_never_call_a_mean_normalised(tmp_path, name):
    world = World(name, tmp_path)
    facts = world.store.facts(world.company.company_id)
    check(analyse(world.company, facts, None, FxBook({}), today=date(2026, 10, 31)))
