"""Acceptance 1 of the sum of the parts: Prosegur 2025, with synthetic filings that carry the real figures
(thousands of euros) and a synthetic PDF with the passages."""

import json
from datetime import date
from decimal import Decimal

import pytest
from esef_support import fact, filing_item, lei_record, page, xbrl_json, year
from pdf_support import make_pdf
from test_printed import page as pdf_page

from valor.cli import main
from valor.esef.client import BASE as REGISTER
from valor.esef.client import URL_FILINGS
from valor.gleif import URL_RECORD
from valor.http import seed_cache
from valor.store import Store
from valor.tablesyntax import open_tag

PSG = "529900PROSEGURTEST08"
CASH = "529900PROSEGURCASH74"
START, END = year(2025)


def lines(lei, flows, stocks):
    out = []
    for y in (2025, 2024):
        start, end = year(y)
        out += [fact(f"ifrs-full:{c}", v * 1000, end, start=start, lei=lei) for c, v in flows.items()]
        out += [fact(f"ifrs-full:{c}", v * 1000, end, lei=lei) for c, v in stocks.items()]
    return out


GROUP = lines(
    PSG,
    {"Revenue": 4_930_329, "ProfitLossFromOperatingActivities": 326_722, "ProfitLoss": 140_141,
     "ProfitLossAttributableToOwnersOfParent": 119_322,
     "ProfitLossAttributableToNoncontrollingInterests": 20_819,
     "CashFlowsFromUsedInOperatingActivities": 500_000},
    {"Assets": 4_911_685, "EquityAndLiabilities": 4_911_685, "Equity": 802_099,
     "EquityAttributableToOwnersOfParent": 720_544, "NoncontrollingInterests": 81_555,
     "Liabilities": 4_109_586, "CashAndCashEquivalents": 1_180_348, "Goodwill": 703_388,
     "CurrentLeaseLiabilities": 47_504, "NoncurrentLeaseLiabilities": 88_548,
     "InvestmentAccountedForUsingEquityMethod": 260_716, "InvestmentProperty": 49_368,
     "NoncurrentFinancialAssets": 220_084})
SUBSIDIARY = lines(
    CASH,
    {"Revenue": 1_987_329, "ProfitLossFromOperatingActivities": 216_236, "ProfitLoss": 90_000,
     "ProfitLossAttributableToOwnersOfParent": 80_000,
     "ProfitLossAttributableToNoncontrollingInterests": 10_000,
     "CashFlowsFromUsedInOperatingActivities": 250_000},
    {"Assets": 2_746_061, "EquityAndLiabilities": 2_746_061, "Equity": 220_104,
     "EquityAttributableToOwnersOfParent": 175_806, "NoncontrollingInterests": 44_298,
     "Liabilities": 2_525_957, "CashAndCashEquivalents": 1_019_741, "Goodwill": 467_840,
     "CurrentLeaseLiabilities": 34_371, "NoncurrentLeaseLiabilities": 64_603})

CLOSE = "at 31 December 2025"
NO_LENDER = "The group does not lend to its customers"
APPRAISER = "An independent expert appraised the Buenos Aires property"
FLOATED = "The group floated Prosegur Cash in 2017"
PAGES = [
    pdf_page("Business", (NO_LENDER, None), (FLOATED, None), (APPRAISER, None)),
    pdf_page("Shares", ("Shares issued at the close of the year", "545,026,866"),
             ("Treasury shares held at the close", "12,295,374"), (f"Share price closed {CLOSE} at", "2.60")),
    pdf_page("Prosegur Cash", ("Shares of Prosegur Cash in issue", "1,484,913,487"),
             (f"Prosegur Cash share price closed {CLOSE}", "0.63"),
             ("The group owns of its shares in per cent", "81.45")),
    pdf_page("Adjusted", ("Adjusted EBITA of the group in millions", "356.7"),
             ("Adjusted EBITA of Prosegur Cash in millions", "238.2")),
    pdf_page("Telefonica", (f"Telefonica stake valued {CLOSE}", "172,812"),
             ("Share of Telefonica held in per cent", "0.87")),
    pdf_page("Buenos Aires", (f"Appraised value of the property {CLOSE}", "67,759"),
             ("Carrying amount of the Buenos Aires property", "49,368")),
    pdf_page("Other figures", ("Telefonica stake valued at 31 December 2024", "150,000"),
             (f"Telefonica stake in dollars {CLOSE}", "200,000")),
]
# the debt notes, in a file of their own: the PDF of the parts has to reach the run by them alone
DEBT = [pdf_page("Debt", ("Total financial debt of the group", "2,646,812"),
                 ("Total financial debt of Prosegur Cash", "1,804,352"))]


def run(capsys, root, *argv):
    code = main(list(argv), env={"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1"})
    out = json.loads(capsys.readouterr().out)
    assert code == 0, out
    return out


def seed(capsys, root, lei, name, facts):
    """The filing of ``lei`` and its name in the cache, and fetched."""
    record = json.dumps({"data": lei_record(lei, name)}).encode()
    seed_cache(root / "cache", URL_RECORD.format(lei=lei), record, "2026-10-31")
    item = filing_item(END, lei=lei)
    seed_cache(root / "cache", URL_FILINGS.format(lei=lei), page([item]), "2026-10-31")
    seed_cache(root / "cache", REGISTER + item["attributes"]["json_url"], xbrl_json(facts),
               "2026-10-31")
    run(capsys, root, "fetch", lei)


@pytest.fixture
def world(capsys, tmp_path):
    for lei, name, facts in ((PSG, "Prosegur", GROUP), (CASH, "Prosegur Cash", SUBSIDIARY)):
        seed(capsys, tmp_path, lei, name, facts)
    pdf = str(make_pdf(tmp_path / "passages.pdf", PAGES))
    notes = str(make_pdf(tmp_path / "debt.pdf", DEBT))
    for lei, debt, label in ((PSG, "2,646,812", "the group"), (CASH, "1,804,352", "Prosegur Cash")):
        run(capsys, tmp_path, "printed-measure", lei, "--measure", "total_debt", "--fiscal-year", "2025",
            "--value", debt.replace(",", ""), "--scale", "thousands", "--page", "1", "--pdf", notes,
            "--quote", f"Total financial debt of {label} {debt}", "--reason", "note on debt")
    return tmp_path, pdf


def record(capsys, root, pdf, *argv, quotes):
    args = ["group-part", PSG, "--fiscal-year", "2025", "--pdf", pdf, "--reason", "annual report",
            "--scale", "thousands", *argv]
    for quote in quotes:
        args += ["--quote", quote]
    return run(capsys, root, *args)


def parts_of_prosegur(capsys, root, pdf):
    run(capsys, root, "group-part", PSG, "lender", "none", "--pdf", pdf, "--page", "1", "--quote", NO_LENDER)
    record(capsys, root, pdf, "--self", "--method", "market", "--shares", "545,026,866@2",
           "--treasury", "12,295,374@2", "--price", "2.60@2", "--adjusted", "356.7@4:millions",
           "--adjusted-name", "EBITA ajustado",
           quotes=["Shares issued at the close of the year 545,026,866",
                   "Treasury shares held at the close 12,295,374", f"Share price closed {CLOSE} at 2.60",
                   "Adjusted EBITA of the group in millions 356.7"])
    record(capsys, root, pdf, "--name", "Prosegur Cash", "--method", "market", "--held", "consolidated",
           "--from", CASH, "--share", "81.45@3", "--issued", "1,484,913,487@3", "--price", "0.63@3",
           "--created-by-group", FLOATED, "--created-by-group-page", "1", "--adjusted", "238.2@4:millions",
           "--adjusted-name", "EBITA ajustado",
           quotes=["Shares of Prosegur Cash in issue 1,484,913,487",
                   f"Prosegur Cash share price closed {CLOSE} 0.63",
                   "The group owns of its shares in per cent 81.45",
                   "Adjusted EBITA of Prosegur Cash in millions 238.2"])
    record(capsys, root, pdf, "--name", "Telefónica", "--method", "market", "--held", "financial",
           "--line", "noncurrent", "--value", "172,812", "--carrying", "172,812", "--share", "0.87",
           "--page", "5",
           quotes=[f"Telefonica stake valued {CLOSE} 172,812", "Share of Telefonica held in per cent 0.87"])
    record(capsys, root, pdf, "--name", "Inmuebles de Buenos Aires", "--method", "appraised", "--held",
           "property", "--line", "investment_property", "--value", "67,759", "--carrying", "49,368",
           "--page", "6", "--definition", APPRAISER,
           "--definition-page", "1",
           quotes=[f"Appraised value of the property {CLOSE} 67,759",
                   "Carrying amount of the Buenos Aires property 49,368"])


def test_prosegur_2025_gets_its_table(capsys, world):
    root, pdf = world
    before = run(capsys, root, "report-tables", PSG, "--run", str(root / "plain.json"))
    assert "sum_of_parts" not in before["tables"]
    plain = json.loads((root / "plain.json").read_text(encoding="utf-8"))
    # a run without parts asks the note for no table of them and holds no judgement of them
    assert "sum_of_parts" not in plain["required"] and "group_parts" not in plain["judgements"]
    parts_of_prosegur(capsys, root, pdf)
    out = run(capsys, root, "report-tables", PSG, "--run", str(root / "run.json"))
    table = out["tables"]["sum_of_parts"]
    assert table.startswith(open_tag("sum_of_parts"))
    for text in ("31-12-2025, M EUR", "Prosegur Cash (81,45 %)", "Precio de cierre, 0,63 €", "143,2", "762,0",
                 "Telefónica (0,87 %)", "172,8", "Tasación independiente", "49,4", "67,8", "**365,4",
                 "**1.002,5", "1.385,1", "723,6", "**1.078,7", "**1.106,1", "110,5", "10,0x",
                 "el 93 % se valora con precio de mercado y el 7 % con tasación",
                 "participaciones por puesta en equivalencia, 260,7", "otros activos financieros, 47,3",
                 "la diferencia entre valor y libros es de 637,2", "antes de eliminar las operaciones",
                 "(EBITA ajustado) sería de 118,5"):
        assert text in table, text
    assert "Descuento" not in table
    # the two market values whose number of shares no row was checked for (the appraisal is none)
    assert "- En Prosegur Cash y Telefónica no hay un número de acciones cotejado" in table
    for name, text in before["tables"].items():  # nothing else moves: only the sources gain the PDF
        assert name == "sources" or out["tables"][name] == text, name
    written = json.loads((root / "run.json").read_text(encoding="utf-8"))
    assert [e["name"] for e in written["judgements"]["group_parts"]][1] == "Prosegur Cash"
    entries = written["judgements"]["group_parts"]
    assert len({e["id"] for e in entries}) == 4 and all(isinstance(e["id"], int) for e in entries)
    assert [e["lender"] for e in entries] == ["none"] * 4
    assert "sum_of_parts" in written["required"]
    cited = entries[0]["pdf_sha256"]
    assert cited in [d["id"] for d in written["documents"]]  # a figure of the run traces to its source
    assert written["references"]["parts.times"]["values"]["current"]["text"].startswith("10,0")


def judged(capsys, root):
    out = run(capsys, root, "report-tables", PSG, "--run", str(root / "run.json"))
    written = json.loads((root / "run.json").read_text(encoding="utf-8"))
    return out["tables"]["sum_of_parts"], written["judgements"]["group_parts"]


def test_the_judgements_of_the_run_are_the_parts_of_the_year_of_the_table(capsys, world):
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf)
    record(capsys, root, pdf, "--fiscal-year", "2024", "--name", "Telefónica", "--method", "market",
           "--held", "financial", "--line", "noncurrent", "--value", "150,000", "--carrying", "150,000",
           "--page", "7", quotes=["Telefonica stake valued at 31 December 2024 150,000"])
    table, entries = judged(capsys, root)
    assert [e["fiscal_year"] for e in entries] == [2025] * 4
    assert "150,0" not in table


def test_a_part_in_another_currency_is_converted_at_the_rate_of_the_close(capsys, world):
    root, pdf = world
    Store(root / "valor.sqlite").replace_fx("USD", [(date(2025, 12, 31), Decimal("1.25"))], "2026-10-31")
    run(capsys, root, "group-part", PSG, "lender", "none", "--pdf", pdf, "--page", "1", "--quote", NO_LENDER)
    record(capsys, root, pdf, "--name", "Telefónica", "--method", "market", "--held", "financial",
           "--line", "noncurrent", "--value", "200,000", "--currency", "USD", "--carrying", "172,812@5",
           "--page", "7", quotes=[f"Telefonica stake in dollars {CLOSE} 200,000",
                                  f"Telefonica stake valued {CLOSE} 172,812"])
    table, entries = judged(capsys, root)
    assert "160,0" in table and [e["currency"] for e in entries] == ["USD"]


PLX = "529900PLUXEETEST0093"
PLUXEE = lines(
    PLX,
    {"Revenue": 1_287_000, "ProfitLossFromOperatingActivities": 371_000, "ProfitLoss": 200_000,
     "ProfitLossAttributableToOwnersOfParent": 195_000,
     "ProfitLossAttributableToNoncontrollingInterests": 5_000,
     "CashFlowsFromUsedInOperatingActivities": 400_000},
    {"Assets": 3_000_000, "EquityAndLiabilities": 3_000_000, "Equity": 600_000,
     "EquityAttributableToOwnersOfParent": 590_000, "NoncontrollingInterests": 10_000,
     "Liabilities": 2_400_000, "CashAndCashEquivalents": 900_000, "Goodwill": 500_000,
     "InvestmentAccountedForUsingEquityMethod": 0})


def test_a_company_with_nothing_recorded_keeps_its_report_byte_for_byte(capsys, tmp_path):
    """Acceptance 6 (Pluxee): the engine offers nothing on its own, and the answer about lenders alone moves
    nothing."""
    seed(capsys, tmp_path, PLX, "Pluxee", PLUXEE)
    first = run(capsys, tmp_path, "report-tables", PLX, "--run", str(tmp_path / "a.json"))
    assert "sum_of_parts" not in first["tables"]
    a = json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))
    assert "group_parts" not in a["judgements"] and "sum_of_parts" not in a["required"]
    assert not [r for r in a["references"] if r.startswith("parts.")]
    pdf = str(make_pdf(tmp_path / "passages.pdf", PAGES))
    run(capsys, tmp_path, "group-part", PLX, "lender", "none", "--pdf", pdf, "--page", "1",
        "--quote", NO_LENDER)
    assert run(capsys, tmp_path, "report-tables", PLX)["tables"] == first["tables"]

