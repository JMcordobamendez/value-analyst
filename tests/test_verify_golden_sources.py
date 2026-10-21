"""tools/verify_golden_sources.py end to end against a fake SEC (no network, a fake HOME)."""

import pytest
from golden_support import ascii_locale, load_tool
from golden_tables import Cell

from valor.sec.client import URL_SUBMISSIONS, pad_cik

from factories import ACME_CIK, ACME_FILINGS, acme_document_url, submissions_payload

UA = "Test Agent test@example.invalid"
CIK = str(ACME_CIK)

OPS = "CONSOLIDATED STATEMENTS OF OPERATIONS"
CASH = "CONSOLIDATED STATEMENTS OF CASH FLOWS"


def filing(columns, capex="(8", eps="1.25"):
    """A 10-K reduced to its statements: revenue by year (latest first), capex, diluted EPS."""
    revenue = "".join(f"<td>$</td><td>{v}</td>" for v in columns)
    return (f"<html><head><meta charset=\"utf-8\"/></head><body>"
            f"<p>The company had sales of 120 in the narrative.</p><p>{OPS}</p>"
            f"<table><tr><td>Total net sales</td>{revenue}</tr>"
            f"<tr><td>Total cost of sales</td><td>70</td></tr>"
            f"<tr><td>Diluted</td><td>$</td><td>{eps}</td></tr></table><p>{CASH}</p>"
            f"<table><tr><td>Payments for acquisition of property, plant and equipment</td>"
            f"<td>{capex}</td><td>)</td></tr></table>"
            f"<p>CONSOLIDATED BALANCE SHEETS</p><table><tr><td>Total shareholders\u2019 equity</td>"
            f"<td>$</td><td>42</td></tr></table></body></html>").encode()


class FakeSec:
    def __init__(self):
        self.urls = []
        year = {2019: ("100",), 2020: ("110", "100"), 2021: ("120", "110", "100")}
        self.bodies = {URL_SUBMISSIONS.format(cik=pad_cik(ACME_CIK)): submissions_payload(
            ACME_CIK, "Acme Corp", "ACME", "3571", ACME_FILINGS)}
        for y, columns in year.items():
            self.bodies[acme_document_url(y)] = filing(columns)

    def __call__(self, url, headers):
        self.urls.append(url)
        return (200, self.bodies[url]) if url in self.bodies else (404, b"")


def cell(line, year, value, *, restated=False, per_share=False):
    return Cell("ACME", CIK, line, year, value, per_share, restated)


@pytest.fixture(autouse=True)
def fake_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))


def verify(tmp_path, monkeypatch, golden):
    tool = load_tool("verify_golden_sources")
    monkeypatch.setattr(tool, "cells", lambda: iter(golden))
    out = tmp_path / "SOURCES.md"
    code = tool.main([], env={"VALOR_SEC_USER_AGENT": UA}, transport=FakeSec(), out=out,
                     min_interval=0)
    rows = {}
    for line in out.read_text(encoding="utf-8").splitlines():
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) == 7 and parts[2].isdigit():
            rows[(parts[1], int(parts[2]))] = parts
    return code, rows, out


def test_a_figure_is_found_in_its_own_10k_with_the_statement_and_row_it_sits_in(
        tmp_path, monkeypatch, capsys):
    code, rows, out = verify(tmp_path, monkeypatch, [cell("revenue", 2021, "120")])
    assert code == 0
    assert rows[("revenue", 2021)][4:] == [
        "0000999999-21-000001 (2021-09-30)", OPS, "Total net sales"]
    assert f"1 cells, 0 not found: {out}" in capsys.readouterr().out


def test_the_year_column_is_pinned_so_a_neighbouring_years_figure_is_not_accepted(
        tmp_path, monkeypatch):
    # 110 is printed in the FY2021 report, but in the PREVIOUS year's column
    code, rows, _ = verify(tmp_path, monkeypatch, [cell("revenue", 2021, "110")])
    assert code == 1 and rows[("revenue", 2021)][4] == "NOT FOUND"


def test_the_row_label_is_pinned_so_another_row_with_the_same_number_is_not_accepted(
        tmp_path, monkeypatch):
    # 70 is printed, but in "Total cost of sales": a revenue cell must not find it there
    code, rows, _ = verify(tmp_path, monkeypatch, [cell("revenue", 2021, "70")])
    assert code == 1 and rows[("revenue", 2021)][4] == "NOT FOUND"


def test_a_figure_found_nowhere_is_written_as_not_found_and_the_exit_status_is_1(
        tmp_path, monkeypatch, capsys):
    golden = [cell("revenue", 2021, "120"), cell("revenue", 2020, "999")]
    code, rows, _ = verify(tmp_path, monkeypatch, golden)
    assert code == 1
    assert rows[("revenue", 2021)][4] != "NOT FOUND" and rows[("revenue", 2020)][4] == "NOT FOUND"
    assert "2 cells, 1 not found" in capsys.readouterr().out


def test_a_restated_figure_is_looked_up_only_two_years_on_and_the_others_in_their_own_report(
        tmp_path, monkeypatch):
    # 100 is printed in the FY2019 report itself and, as a comparative, in the FY2021 one
    _, own, _ = verify(tmp_path, monkeypatch, [cell("revenue", 2019, "100")])
    _, restated, _ = verify(tmp_path, monkeypatch, [cell("revenue", 2019, "100", restated=True)])
    assert own[("revenue", 2019)][4] == "0000999999-19-000001 (2019-09-30)"
    assert restated[("revenue", 2019)][4] == "0000999999-21-000001 (2021-09-30)"


def test_the_printed_figure_has_no_sign_and_a_per_share_figure_keeps_its_decimals(
        tmp_path, monkeypatch):
    golden = [cell("capex_ppe", 2021, "-8"), cell("eps_diluted", 2021, "1.25", per_share=True)]
    code, rows, _ = verify(tmp_path, monkeypatch, golden)
    assert code == 0
    assert rows[("capex_ppe", 2021)][5] == CASH and rows[("eps_diluted", 2021)][6] == "Diluted"


def test_the_sources_file_is_utf8_even_when_the_locale_is_not(tmp_path, monkeypatch):
    # "Total shareholders' equity" is printed with a typographic apostrophe, as in the real 10-Ks
    ascii_locale(monkeypatch)
    code, rows, out = verify(tmp_path, monkeypatch, [cell("equity_attrib", 2021, "42")])
    assert code == 0
    assert "Total shareholders\u2019 equity".encode("utf-8") in out.read_bytes()
    text = out.read_text(encoding="utf-8")
    assert text.startswith("# Golden sources") and "| Ticker | Line | FY |" in text
