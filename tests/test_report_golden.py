"""``valor report-tables`` on the two frozen real companies (Apple, Coca-Cola), offline.

The expected figures are the literals of the frozen filings (checked in the cache bodies) and the
ECB file read with the csv module, never the table the engine prints."""

import shutil
import socket
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from golden_support import golden_cache
from test_compare_golden import APPLE, COCA_COLA, ECB, PRICE_DATE, average, run_cli

import valor.quote as market
from valor.fx import parse_ecb
from valor.report import TABLE_ORDER, spanish
from valor.store import QuoteRow, Store

D = Decimal


@pytest.fixture(scope="module")
def report(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("report")
    shutil.copytree(golden_cache("AAPL"), tmp_path / "cache")
    run_cli(tmp_path, "fetch", "AAPL", "--years", "12")
    shutil.rmtree(tmp_path / "cache")
    shutil.copytree(golden_cache("KO"), tmp_path / "cache")
    run_cli(tmp_path, "fetch", "KO", "--years", "12")
    store = Store(tmp_path / "valor.sqlite")
    store.replace_fx("USD", parse_ecb(ECB.read_bytes()), "2026-10-22")
    for company_id, price in ((APPLE, "250"), (COCA_COLA, "70")):
        store.add_quote(QuoteRow(company_id, "2026-10-22T09:00:00", "agreed", D(price), "USD",
                                 PRICE_DATE.isoformat(), None, {"reason": None}))
    store.close()

    def no_network(*args, **kwargs):
        raise AssertionError("valor report-tables touched the network")

    patch = pytest.MonkeyPatch()
    patch.setattr(market, "now", lambda: datetime(2026, 10, 22, 10, 0, tzinfo=UTC))
    patch.setattr(socket, "socket", no_network)
    patch.setattr(socket, "create_connection", no_network)
    try:
        out = {name: run_cli(tmp_path, "report-tables", name, "--peers", peer, name, "NOPE",
                             "--years", "12")
               for name, peer in (("AAPL", "KO"), ("KO", "AAPL"))}
        again = run_cli(tmp_path, "report-tables", "AAPL", "--peers", "KO", "AAPL", "NOPE",
                        "--years", "12")
    finally:
        patch.undo()
    return out, again


def test_every_table_comes_in_report_order_and_twice_the_same_bytes(report):
    out, again = report
    assert out["AAPL"] == again
    for answer in out.values():
        assert [n for n in TABLE_ORDER if n in answer["order"]] == answer["order"]
        assert answer["markdown"] == "\n\n".join(answer["tables"][n] for n in answer["order"])
        assert answer["order"][-2:] == ["graham", "compare"]
        assert "latest_note" not in answer


def test_apple_quarter_is_the_third_fiscal_quarter_with_the_year_to_date_too(report):
    answer = report[0]["AAPL"]
    assert answer["order"][-5:] == ["latest_quarter", "latest_ytd", "latest_ltm", "graham", "compare"]
    quarter = answer["tables"]["latest_quarter"]
    assert quarter.splitlines()[1] == (
        "**Trimestre 2026-03-29..2026-06-27 frente a 2025-03-30..2025-06-28 (informe 10-Q Q3, "
        "presentado 2026-07-31; cifras intermedias no auditadas)**")
    # 109.417 M against 94.036 M of revenue, 54.770 M of gross profit: from the frozen 10-Q
    change = (D(109_417) - D(94_036)) / D(94_036) * 100
    margin = D(54_770) / D(109_417) * 100
    assert f"| Ventas | 109.417,0 ✓ | 94.036,0 ✓ | {spanish(change, 1)} % ✓ |" in quarter
    assert f"| Margen bruto | {spanish(margin, 1)} % ✓ |" in quarter
    assert "| EBIT | 35.695,0 ✓ | 28.202,0 ✓ |" in quarter


def test_coca_cola_first_quarter_has_no_separate_year_to_date_and_a_zero_denominator_is_a_gap(report):
    answer = report[0]["KO"]
    assert "latest_ytd" not in answer["order"]
    quarter = answer["tables"]["latest_quarter"]
    assert quarter.splitlines()[1].startswith(
        "**Trimestre 2026-01-01..2026-04-03 frente a 2025-01-01..2025-03-28 (informe 10-Q Q1, "
        "presentado 2026-04-30")
    # the cash from operations of the first quarter of 2025 was -5.202 M: no change against it
    assert "| Caja operativa | 2.021,0 ✓ | -5.202,0 ✓ | — [1] |" in quarter
    assert "- [1] denominator<=0:cfo_prior" in quarter
    assert "| Ventas | 12.472,0 ✓ |" in quarter


@pytest.mark.parametrize("name", ["AAPL", "KO"])
def test_graham_has_nine_years_of_history_so_two_criteria_are_covered_not_passed(report, name):
    text = report[0][name]["tables"]["graham"]
    assert ("| Beneficios positivos en cada uno de los últimos 10 años | Cumple (cubierto) "
            "| insufficient_history:9_of_10_years | 2017-2025 (9) |") in text
    assert ("| Dividendos pagados sin interrupción durante 20 años | Cumple (cubierto) "
            "| insufficient_history:9_of_20_years | 2017-2025 (9) |") in text
    assert ("| Crecimiento del BPA de al menos un tercio en 10 años (medias de 3 años) "
            "| Desconocido | insufficient_history:9_of_12_years | 2017-2025 (9) |") in text
    assert "| Tamaño: ventas de al menos 2000 millones de euros | Cumple |  | 2025-2025 (1) |" in text
    assert "- Superados 1 de 7; cubiertos 2; no superados 3; desconocidos 1" in text


def test_the_comparison_converts_each_company_at_the_average_of_its_own_year(report):
    apple = report[0]["AAPL"]["tables"]["compare"]
    one = average(date(2024, 9, 29), date(2025, 9, 27))
    two = average(date(2025, 1, 1), date(2025, 12, 31))
    assert (f"| Ventas | {spanish(D(416_161_000_000) / one / 1_000_000, 1)} Q "
            f"| {spanish(D(47_941_000_000) / two / 1_000_000, 1)} Q |") in apple
    assert "| Cifra | Apple Inc. (2025-09-27; 9 años) | COCA COLA CO (2025-12-31; 9 años) |" in apple
    # Coca-Cola's marketable securities are ambiguous: its net debt is a gap with that reason
    assert "| Deuda financiera neta |" in apple and "— [" in apple
    assert "missing_input:marketable_current@2025(ambiguous_concept:us-gaap:MarketableSecurities)" in apple
    assert "- No cubierta: NOPE (not_fetched:" in apple
    assert "- No cubierta: KO (duplicate)" in report[0]["KO"]["tables"]["compare"]
