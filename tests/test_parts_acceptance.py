"""Acceptance 1 of the sum of the parts: Prosegur 2025, with synthetic filings that carry the real figures
(thousands of euros) and a synthetic PDF with the passages."""

import io
import json
import sys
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
from valor.interrogation import _evidence_problem
from valor.runfile import sha256_file
from valor.store import Document, Store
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


def parts_of_prosegur(capsys, root, pdf, lender="none"):
    run(capsys, root, "group-part", PSG, "lender", lender, "--pdf", pdf, "--page", "1", "--quote", NO_LENDER)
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


# the two judgements a note with the table owes; the second as ``lender unknown`` lets it say without a source
MARKS_OF_PARTS = "[juicio: partes.valoracion=no_lo_se]\n\n[juicio: limite.financiera_cautiva=no_lo_se]"


def note_of_parts(capsys, root, folder):
    """A note with the tables of the run in ``folder`` that passed ``check-note``."""
    note = folder / "note.md"
    note.write_text("{{valor-table:summary_figures}}\n\n### Las partes y lo que paga el precio\n\n"
                    f"{{{{valor-table:sum_of_parts}}}}\n\n{MARKS_OF_PARTS}\n", encoding="utf-8")
    for command in ("render-note", "check-note"):  # the copy asks for a note that passed
        run(capsys, root, command, str(note), str(folder / "run.json"))
    return note


def test_a_run_with_parts_can_be_copied_for_the_auditors(capsys, world, tmp_path_factory):
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf, "unknown")
    folder = root / "analysis"  # the copy goes outside the folder of the note
    run(capsys, root, "report-tables", PSG, "--run", str(folder / "run.json"))
    note = note_of_parts(capsys, root, folder)
    out = tmp_path_factory.mktemp("auditor") / "copy"
    run(capsys, root, "audit-copy", str(note), str(folder / "run.json"), "--out", str(out))
    assert "545,026,866" in (out / "sources" / "group-part-1.txt").read_text(encoding="utf-8")


def subsidiary_report(root):
    """A filing of the subsidiary, as ``valor documents`` stores one."""
    report = root / "cash-annual-report.txt"
    report.write_text("Annual report of Prosegur Cash\n", encoding="utf-8")
    url = "https://example.com/cash-annual-report.xhtml"
    store = Store(root / "valor.sqlite")
    store.upsert_document(Document(url, f"lei:{CASH}", "web", str(report), str(report), sha256_file(report),
                                   "2026-10-31"))
    store.close()
    return url


def copied(capsys, root, out, *, store=True):
    """``report-tables``, a checked note and ``audit-copy`` of the run in ``root/analysis``."""
    folder = root / "analysis"
    run(capsys, root, "report-tables", PSG, "--run", str(folder / "run.json"))
    note = folder / "note.md"
    if "sum_of_parts" in json.loads((folder / "run.json").read_text(encoding="utf-8"))["tables"]:
        note = note_of_parts(capsys, root, folder)
    else:
        note.write_text("{{valor-table:summary_figures}}\n", encoding="utf-8")
        for command in ("render-note", "check-note"):
            run(capsys, root, command, str(note), str(folder / "run.json"))
    extra = ["--store", str(root / "valor.sqlite")] if store else []
    run(capsys, root, "audit-copy", str(note), str(folder / "run.json"), "--out", str(out), *extra)
    return json.loads((out / "run.json").read_text(encoding="utf-8"))


def assert_no_path_of_the_analyst(out, root):
    for path in out.rglob("*"):
        if path.is_file():
            assert str(root).encode() not in path.read_bytes(), path


HELD = "Shares of Prosegur Cash held by the group"
ISSUED = f"Shares in issue {CLOSE}"


# A sentence of the lenders' PDF alone: a page of the report that a part cites must not answer for it.
NO_CREDIT = "No company of the group grants credit to its customers"


STAKE = len(PAGES) + 1  # the page the report of ``settled_cash`` adds after the common ones


def settled_cash(capsys, root):
    """Prosegur Cash, its number of shares in issue settled by its own report, and the answer about lenders
    given with a third PDF."""
    report = str(make_pdf(root / "report.pdf", [*PAGES, pdf_page("Stake", (f"{HELD} {CLOSE}",
                                                                          "1,209,462,035"))]))
    theirs = str(make_pdf(root / "cash-own.pdf", [pdf_page("Prosegur Cash", (ISSUED, "1,484,913,487"))]))
    lending = str(make_pdf(root / "lending.pdf", [pdf_page("Segments", (NO_CREDIT, None))]))
    run(capsys, root, "group-part", PSG, "lender", "unknown", "--pdf", lending, "--page", "1", "--quote",
        NO_CREDIT)
    record(capsys, root, report, "--name", "Prosegur Cash", "--method", "market", "--held", "consolidated",
           "--from", CASH, "--share", "81.45@3", "--shares", f"1,209,462,035@{STAKE}", "--issued",
           "1,484,913,487@1", "--price", "0.63@3", "--created-by-group", FLOATED, "--created-by-group-page",
           "1", "--settled-by", theirs, "--settled-quote", f"{ISSUED} 1,484,913,487",
           quotes=[f"{HELD} {CLOSE} 1,209,462,035", f"Prosegur Cash share price closed {CLOSE} 0.63",
                   "The group owns of its shares in per cent 81.45"])
    return [sha256_file(root / name) for name in ("report.pdf", "cash-own.pdf", "lending.pdf")]


def test_the_copy_opens_what_a_part_cites_and_holds_no_path_of_the_analyst(capsys, world, tmp_path_factory):
    root, _ = world
    url = subsidiary_report(root)
    digests = settled_cash(capsys, root)
    out = tmp_path_factory.mktemp("auditor") / "copy"
    made = copied(capsys, root, out)
    ident = made["judgements"]["group_parts"][0]["id"]
    pages = (out / "sources" / f"group-part-{ident}.txt").read_text(encoding="utf-8")
    assert "[second PDF p. 1]" in pages and "1,484,913,487" in pages
    assert "[lender passage, p. 1]" in pages and NO_CREDIT in pages
    original = json.loads((root / "analysis" / "run.json").read_text(encoding="utf-8"))
    # the report, the document that settles and that of the lenders are sources of the note
    assert set(digests) <= {d["id"] for d in original["documents"]}
    theirs = next(d for d in made["documents"] if d["url"] == url)
    assert (out / "sources" / f"{theirs['id']}.txt").read_text() == "Annual report of Prosegur Cash\n"
    assert_no_path_of_the_analyst(out, root)
    # the read-only commands of the copy give the same table
    assert main(["--copy", str(out), "report-tables", PSG], env={"VALOR_OFFLINE": "1"}) == 0
    assert (json.loads(capsys.readouterr().out)["tables"]["sum_of_parts"]
            == original["tables"]["sum_of_parts"])


def test_an_auditor_saves_a_question_of_the_parts_with_what_it_was_asked(capsys, world, tmp_path_factory,
                                                                         monkeypatch):
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf, "unknown")
    out = tmp_path_factory.mktemp("auditor") / "copy"
    copied(capsys, root, out)
    mine = json.dumps({"thesis": "Una tesis contraria. Sin cifras.", "questions": [
        {"type": "juicio", "anchor": "Las partes y lo que paga el precio",
         "text": "¿Es cada parte lo que dice su nombre?", "mandatory": {"kind": "group_parts", "id": 1}}]},
        ensure_ascii=False)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(mine.encode()), encoding="utf-8"))
    run(capsys, root, "audit-return", "--copy", str(out))
    saved = json.loads((out / "returned.json").read_text(encoding="utf-8"))["questions"][0]["mandatory"]
    assert len(saved["asked"]) == 4 and "Prosegur Cash" in saved["listed"][1]


def test_a_removed_part_keeps_its_page_for_what_was_already_judged(capsys, world, tmp_path_factory):
    root, _ = world
    url = subsidiary_report(root)
    settled_cash(capsys, root)
    run(capsys, root, "report-tables", PSG, "--run", str(root / "analysis" / "run.json"))
    [part] = json.loads((root / "analysis" / "run.json").read_text())["judgements"]["group_parts"]
    run(capsys, root, "group-part", PSG, "remove", str(part["id"]))
    out = tmp_path_factory.mktemp("auditor") / "copy"
    made = copied(capsys, root, out)
    written = json.loads((root / "analysis" / "run.json").read_text(encoding="utf-8"))
    assert "group_parts" not in written["judgements"] and "group_parts" not in made["judgements"]
    assert url in [d["url"] for d in written["documents"]]  # a quotation of its filing still stands
    assert_no_path_of_the_analyst(out, root)
    for found in (written, made):  # the analyst's run reads the PDFs; the copy, its own text
        for quote in (NO_CREDIT, ISSUED, f"{HELD} {CLOSE}"):
            item = {"kind": "cita", "source": f"group-part-{part['id']}", "locator": "", "quote": quote}
            why = _evidence_problem(item, found, root, {"_scratch": str(root)}, asked_parts={part["id"]})
            assert why is None, quote


def test_a_copy_without_parts_gains_no_list_of_them(capsys, world, tmp_path_factory):
    root, _ = world
    out = tmp_path_factory.mktemp("auditor") / "copy"
    made = copied(capsys, root, out, store=False)
    assert "group_parts" not in made["judgements"] and "removed_group_parts" not in made


def test_a_second_document_that_changed_is_not_copied(capsys, world, tmp_path_factory):
    root, _ = world
    settled_cash(capsys, root)
    folder = root / "analysis"
    run(capsys, root, "report-tables", PSG, "--run", str(folder / "run.json"))
    note = note_of_parts(capsys, root, folder)
    with open(root / "cash-own.pdf", "ab") as handle:
        handle.write(b"%changed\n")
    out = tmp_path_factory.mktemp("auditor") / "copy"
    assert main(["audit-copy", str(note), str(folder / "run.json"), "--out", str(out)], env={}) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "audit_copy_source_missing"
    assert not out.exists()


def test_the_copy_of_the_auditors_holds_the_pages_of_each_part_and_the_subsidiary(capsys, world,
                                                                                  tmp_path_factory):
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf, "unknown")
    url = subsidiary_report(root)
    out = tmp_path_factory.mktemp("auditor") / "copy"
    made = copied(capsys, root, out)
    assert url in [d["url"] for d in made["documents"]]
    pages = (out / "sources" / "group-part-1.txt").read_text(encoding="utf-8")
    assert "545,026,866" in pages
    assert_no_path_of_the_analyst(out, root)


def test_a_removed_part_leaves_the_table_and_stays_in_the_run(capsys, world):
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf)
    for ident in (1, 2, 3, 4):
        run(capsys, root, "group-part", PSG, "remove", str(ident))
    out = run(capsys, root, "report-tables", PSG, "--run", str(root / "run.json"))
    assert "sum_of_parts" not in out["tables"]
    written = json.loads((root / "run.json").read_text(encoding="utf-8"))
    assert [e["id"] for e in written["removed_group_parts"]] == [1, 2, 3, 4]
