"""A made-up bank taken through the guide of the banks, from ``fetch`` to ``check-note``, with the kind forced
open (Task 15 of the banks plan opens it). The check of the candidate is the real one. Every figure is
invented."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pytest
from esef_support import LEI, fact, filing_item, page, statements, xbrl_json, year
from pdf_support import Page, make_pdf
from test_kind_cli import run
from test_skill_real_estate import with_pieces
from test_skill_template import fill

from valor import kinds
from valor.cli import main
from valor.delivery import Delivery, check_template
from valor.esef.client import BASE as REGISTER
from valor.esef.client import URL_FILINGS
from valor.http import seed_cache

SKILL = Path(__file__).resolve().parents[1] / "plugin" / "skills" / "value-analyst"
URL = "https://www.ejemplo-banco.example/cuentas-2025.pdf"
PUBLISHED = "2026-02-27"
YEARS = (2023, 2024, 2025)

# measure -> (values by year in millions, options); the order of the three batches of «Recording»
MONEY = {
    "customer_loans": {2023: 560, 2024: 580, 2025: 600},
    "net_interest_income": {2023: 28, 2024: 30, 2025: 32},
    "gross_income": {2023: 38, 2024: 41, 2025: 44},
    "loan_impairment": {2023: 3, 2024: 3, 2025: 4},
    "operating_costs": {2024: 19, 2025: 20},
    "bad_loans": {2024: 13, 2025: 12},
    "bad_loan_base": {2024: 620, 2025: 640},
    "credit_provisions": {2024: 9, 2025: 9},
    "cet1_capital": {2024: 40, 2025: 43},
    "risk_weighted_assets": {2024: 330, 2025: 340},
    "bonds_book": {2024: 120, 2025: 130},
    "bonds_fair_value": {2024: 118, 2025: 129},
    "dividends_paid": {2023: 6, 2024: 7, 2025: 8},
}
PERCENT = {
    "bad_loan_ratio": {2024: "2.10", 2025: "1.88"},
    "cet1_ratio_printed": {2024: "12.12", 2025: "12.65"},
    "cet1_requirement": {2024: "8.40", 2025: "8.50"},
    "lcr": {2024: "170", 2025: "165"},
}
ABSENT = ("hybrid_capital", "hybrid_coupon", "share_repurchases")
SHARES = {2023: 100, 2024: 100, 2025: 100}  # millions
DEFINED = ("customer_loans", "operating_costs", "bad_loans", "bad_loan_base", "bad_loan_ratio",
           "credit_provisions", "regulatory_charges")
INTANGIBLES = ("ifrs-full:Goodwill", "ifrs-full:IntangibleAssetsOtherThanGoodwill")
COUNT = ("Ordinary shares issued and fully paid 101,000,000",
         "Treasury shares held by the company 1,000,000")
DEFINITION = "Counted as the note of the accounts of the invented bank says it"


def per_share(y: int) -> list[dict]:
    """The weighted average shares and the basic earnings per share of a year."""
    start, end = year(y)
    return [fact("ifrs-full:WeightedAverageShares", 100_000_000, end, start=start, unit="xbrli:shares"),
            fact("ifrs-full:BasicEarningsLossPerShare", "0.03", end, start=start,
                 unit="iso4217:EUR/xbrli:shares", decimals=2)]


def label(measure: str, year: int) -> str:
    return f"{measure.replace('_', ' ').capitalize()} of the group in the year {year}"


def options(measure: str, year: int) -> list[str]:
    out = ["--perimeter", "group"]
    if measure in ("cet1_capital", "risk_weighted_assets", "cet1_ratio_printed"):
        out += ["--rules", "full", "--as-of", f"{year}-12-31"]
    if measure in ("bad_loans", "bad_loan_base", "bad_loan_ratio", "credit_provisions"):
        out += ["--base", "loans_and_guarantees"]
    if measure == "lcr":
        out += ["--average", "closing"]
    return out


def records() -> list[tuple[str, int, str, list[str]]]:
    """(measure, year, the line as the page prints it, the options of its figure)."""
    out = []
    for measure, values in MONEY.items():
        out += [(measure, y, f"{label(measure, y)} {v}", ["--value", str(v), "--scale", "millions"])
                for y, v in values.items()]
    for measure, values in PERCENT.items():
        out += [(measure, y, f"{label(measure, y)} {v}%", ["--value", v]) for y, v in values.items()]
    for measure in ABSENT:
        out += [(measure, y, f"{label(measure, y)} there is none of it", ["--absent"]) for y in YEARS]
    out.append(("insurance_liabilities", 2025, f"{label('insurance_liabilities', 2025)} there are none",
                ["--absent"]))
    out += [("shares_outstanding", y, f"{label('shares_outstanding', y)} {v}",
             ["--value", str(v), "--scale", "millions"]) for y, v in SHARES.items()]
    out += [("regulatory_charges", y, f"{label('regulatory_charges', y)} 2",
             ["--part", "2@PAGE:millions/in_costs"]) for y in (2024, 2025)]
    return out


def made_bank(capsys, root, monkeypatch) -> list[tuple[str, int, int, str]]:
    """Fetches the bank and records every figure; (measure, year, page, line) of each record."""
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    facts = {y: statements(y, revenue=revenue, assets=assets, comparative=before,
                           extra=[*(fact(concept, 5_000_000, date(end, 12, 31))
                                    for end in (y, y - 1) for concept in INTANGIBLES),
                                  *(line for end in (y, y - 1) for line in per_share(end))])
             for y, revenue, assets, before in (
                 (2025, 60, 1000, {"revenue": 55, "assets": 950}),
                 (2024, 55, 950, {"revenue": 50, "assets": 900}),
                 (2023, 50, 900, {"revenue": 48, "assets": 880}))}
    items = {y: filing_item(date(y, 12, 31)) for y in facts}
    cache = root / "cache"
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page(list(items.values())), "2026-10-31")
    for y, item in items.items():
        seed_cache(cache, REGISTER + item["attributes"]["json_url"], xbrl_json(facts[y]), "2026-10-31")
    code, out = run(capsys, root, "fetch", LEI, "--years", "12", "--ticker", "BCO", "--kind", "bank",
                    "--kind-reason", "Cuentas 2025, p. 1")
    assert code == 0, out
    code, out = run(capsys, root, "metrics", "BCO")
    assert (code, out["error"]) == (1, "bank_check_pending"), out

    found = [(m, y, n, line, more) for n, (m, y, line, more) in enumerate(records(), start=2)]
    definition_page, shares_page = len(found) + 2, len(found) + 3
    pages = {n: (line,) for _, _, n, line, _ in found} | {definition_page: (DEFINITION,),
                                                          shares_page: COUNT}
    note = "Consolidated annual accounts of the invented bank and of the companies of its group,"
    footer = "in millions of euros unless the page says otherwise, as the directors of the parent approved."
    pdf = make_pdf(root / "cuentas.pdf", [Page(
        title=f"Page {n}", years=None, note=note, footer=footer,
        rows=tuple((line, None, None) for line in pages.get(n, ()))) for n in range(1, shares_page + 1)])
    for measure, y, n, line, more in found:
        argv = ["printed-measure", "BCO", "--measure", measure, "--fiscal-year", str(y), "--pdf", str(pdf),
                "--url", URL, "--published", PUBLISHED, "--reason", "read on the page", "--quote", line,
                *[word.replace("PAGE", str(n)) for word in more], *options(measure, y)]
        if "--part" not in more:
            argv += ["--page", str(n)]
        if measure in DEFINED and "--absent" not in more:
            argv += ["--definition", DEFINITION, "--definition-page", str(definition_page)]
        code, out = run(capsys, root, *argv)
        assert code == 0, (measure, y, out)
    # an ESEF bank has no count on a cover: one near the day of the price, as references/esef.md says
    code, out = run(capsys, root, "share-count", "BCO", "--pdf", str(pdf), "--page", str(shares_page),
                    "--ordinary", "101000000", "--treasury", "1000000", "--as-of", "2026-09-30", "--quote",
                    COUNT[0], "--quote", COUNT[1], "--reason", "note of share capital", "--url", URL,
                    "--published", PUBLISHED)
    assert code == 0, out
    return [(m, y, n, line) for m, y, n, line, _ in found]


def test_the_guide_from_fetch_to_check_note(capsys, tmp_path, monkeypatch):
    printed = made_bank(capsys, tmp_path, monkeypatch)
    code, out = run(capsys, tmp_path, "quote", "BCO", "--price", "4.20", "--date", "2026-10-30",
                    "--currency", "EUR", "--source", "given by the reader")
    assert code == 0, out

    code, metrics = run(capsys, tmp_path, "metrics", "BCO")
    assert code == 0, metrics
    block = metrics["bank"]
    for name in ("rote", "efficiency", "cost_of_risk", "bad_loan_ratio", "coverage", "cet1_ratio", "lcr"):
        assert block["series"][name]["2025"]["value"] is not None, (name, block["series"][name]["2025"])
    for name in ("price_tbv", "per"):
        assert block["market"][name]["value"] is not None, (name, block["market"][name])

    code, graham = run(capsys, tmp_path, "graham", "BCO")
    assert code == 0, graham
    # what `note-bank.md` writes: five criteria are asked of a bank, two say «No aplicable»
    assert (graham["of"], graham["not_applicable"]) == (7, 2), graham
    per = next(c for c in graham["criteria"] if c["id"] == "per")
    assert per["verdict"] != "unknown", per

    path = tmp_path / "bco.json"
    code, out = run(capsys, tmp_path, "report-tables", "BCO", "--run", str(path))
    assert code == 0, out
    code, out = run(capsys, tmp_path, "compare", "BCO", "BCO")
    assert code != 0 and out["error"] == "kind_not_comparable", out
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["judgements"]["restatements"] = []
    path.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    document = next(d for d in saved["documents"] if d.get("address") == URL)

    note = with_pieces((SKILL / "templates" / "note.md").read_text(encoding="utf-8"),
                       (SKILL / "templates" / "note-bank.md").read_text(encoding="utf-8"))
    cost = next((n, line) for m, y, n, line in printed if (m, y) == ("regulatory_charges", 2025))
    said = ("La eficiencia del banco fue {{valor:metric.bank_efficiency:2025}}, con las tasas que "
            f"da el banco [dato: {document['id']}, p. {cost[0]}; «{cost[1]}»].\n\n"
            "El ROTE fue {{valor:metric.bank_rote:2025}} y el precio sobre el valor tangible es "
            "{{valor:market.price_book}}.")
    note = note.replace("## 10. Lo que no sé", f"{said}\n\n## 10. Lo que no sé")
    # the sentence of Graham as `note-bank.md` writes it
    graham_line = re.search(r"«(Graham: cumple \{\{valor:graham\.passed\}\}[^»]*)»",
                            (SKILL / "templates" / "note-bank.md").read_text(encoding="utf-8"))
    note, changed = re.subn(r"Graham: cumple \{\{valor:graham\.passed\}\} de 7 criterios(?: <<.*?>>)?\.",
                            lambda _: graham_line[1], note, flags=re.DOTALL)
    assert changed == 1
    written_to = path.with_suffix(".md")
    written_to.write_text(fill(note, saved), encoding="utf-8")
    env = {"VALOR_DATA_DIR": str(tmp_path), "VALOR_OFFLINE": "1"}
    assert main(["render-note", str(written_to), str(path)], env=env) == 0, capsys.readouterr().out
    capsys.readouterr()
    code = main(["check-note", str(written_to), str(path)], env=env)
    assert code == 0, capsys.readouterr().out
    result = Delivery()
    check_template(written_to.read_text(encoding="utf-8"), saved, result)
    assert [f["code"] for f in result.findings] == ["interrogation_not_written"]


@pytest.mark.parametrize("option", ["--url", "--published"])
def test_the_guide_says_that_a_record_carries_its_address(option):
    recording = (SKILL / "references" / "bank.md").read_text(encoding="utf-8")
    recording = recording[recording.index("## Recording"):recording.index("## Where each figure is")]
    assert len(re.findall(rf"(?m)^ {{4,}}.*{option} ", recording)) >= 1 and f"`{option}`" in recording


def flat(*parts: str) -> str:
    return " ".join(SKILL.joinpath(*parts).read_text(encoding="utf-8").split())


@pytest.mark.parametrize(("where", "said"), [
    ("references/bank.md", "--years 12 --ticker <exchange ticker>"),
    ("references/bank.md", "citation_text_missing"),
    ("references/bank.md", "a ROTE the bank prints"),
    ("references/bank.md", "Quote the basis of ours yourself"),
    ("references/bank.md", "say whether it agrees with ours"),
    ("references/bank.md", "{{valor:market.price_book}}"),
    ("references/bank.md", "(`price_without_rote`), in the same section"),
    ("references/bank.md", "`valor register-print <address> --close 2025-12-31 --lei <LEI>"),
    ("references/bank.md", "Give `--lei` always"),
    ("references/bank.md", "a second `--quote`, a sentence of prose of five words or more"),
    ("references/bank.md", "A row that is only figures is not a quotation"),
    ("references/bank.md", "`hybrid_coupon` takes the same three closings as `hybrid_capital`"),
    ("references/bank.md", "from the report of the year before"),
    ("references/bank.md", "«sin cifra»"),
    ("references/bank.md", "`shares_outstanding` does not do this"),
    ("references/bank.md", "no older than six months before the price"),
    ("references/bank.md", "no `valor compare`"),
    ("references/bank.md", "If it cannot be imported, say so"),
    ("templates/note-bank.md", "de los cinco criterios que se le piden"),
    ("templates/note-bank.md", "«Beneficio que no se convierte en caja»"),
    ("templates/note-bank.md", "«la interpretación del VE y qué líneas se restaron»"),
    ("templates/note-bank.md", "«el destino de la caja y la deuda con sus vencimientos»"),
    ("templates/note-bank.md", "a ROTE the bank prints"),
    ("SKILL.md", "--years 12 --ticker <exchange ticker> --kind bank --kind-reason \"<pasaje y página>\""),
    ("SKILL.md", "without `--peers`, and no `valor compare`"),
    ("references/interrogation.md", "for a bank 1 is check and result, 2 credit, 3 capital and funding")])
def test_the_guide_says_what_a_new_session_would_miss(where, said):
    assert said in flat(*where.split("/"))


@pytest.mark.parametrize("model", ["sonnet", "opus", "fable"])
def test_the_auditors_know_the_groups_of_a_bank(model):
    text = (SKILL.parents[1] / "agents" / f"value-auditor-{model}.md").read_text(encoding="utf-8")
    assert "for a bank 1 is check and result, 2 credit, 3 capital and funding" in " ".join(text.split())


def test_the_description_of_the_skill_names_banks_the_day_the_kind_opens():
    """Task 15 of the banks plan: the description says «not a bank» while `--kind bank` is not answered."""
    description = flat("SKILL.md").split("description:", 1)[1].split("---", 1)[0]
    assert ("is not a bank" in description) == ("bank" in kinds.NOT_READY)


def test_every_example_of_a_record_of_a_pdf_carries_its_address():
    text = (SKILL / "references" / "bank.md").read_text(encoding="utf-8").replace("\\\n", " ")
    examples = [line for line in text.split("\n") if line.startswith("    valor printed-measure ")]
    assert len(examples) >= 7
    assert not [line for line in examples if "--url " not in line or "--published " not in line]


@pytest.mark.parametrize("said", [
    "A row «saldo de apertura» is the balance at the start of its year",
    "plus the foreclosed assets, over tangible equity",
    "often not in the tags: then record it by hand",
    "«prestación patrimonial»",
    "**Loans are net and without bonds.**",
])
def test_the_guide_says_what_the_real_banks_showed(said):
    assert said in flat("references", "bank.md")
