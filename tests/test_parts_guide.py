"""The commands of ``valor group-part`` as the guide writes them, run with their slots filled in."""

import re
import shlex
from decimal import Decimal
from pathlib import Path

from pdf_support import make_pdf
from test_parts_group import CLOSE, FOUNDED, GROUP, NONE_LENDS, SUB, millions
from test_printed import LEI, page
from test_printed_cli import run

from valor.chart import load_ifrs, load_us_gaap
from valor.model import Fact, Source, Status
from valor.store import Company, Store

GUIDE = Path(__file__).parents[1] / "plugin/skills/value-analyst/references/sum-of-parts.md"
BASIS = "Valued by an independent appraiser at the year end"
AUDITED = "Fair value in the audited accounts of the year"
# what the guide leaves open, and the passage of the invented report that prints it
ROWS = {"shares": (f"Shares owned {CLOSE}", "40,000,000"), "price": (f"Share price {CLOSE}", "10.00"),
        "carrying": ("Carrying amount of the stake", "150"),
        "issued": (f"Shares in issue {CLOSE}", "100,000,000"),
        "stake": ("Owned of the subsidiary in per cent", "80"),
        "goodwill": ("Goodwill of the subsidiary", "300"),
        "value": (f"Value of the asset {CLOSE}", "400"),
        "treasury": (f"Own shares held {CLOSE}", "1,000,000")}
PAGES = [page("Report", (NONE_LENDS, None), (BASIS, None), (AUDITED, None), (FOUNDED, None), *ROWS.values())]
NAMES = {"<name>": "Asociada", "<subsidiary name>": "Filial", "<property>": "Edificio", "<stake>": "Fondo",
         "<book name>": "Otra"}
OPTIONS = {"--shares": "40,000,000", "--price": "10.00", "--carrying": "150", "--issued": "100,000,000",
           "--share": "80", "--group-goodwill": "300", "--value": "400", "--treasury": "1,000,000",
           "--fiscal-year": "2025", "--page": "1", "--definition-page": "1", "--from": "FIL",
           "--reason": "report"}


def commands():
    text = GUIDE.read_text(encoding="utf-8").replace("\\\n", " ")
    return [line.strip() for line in text.split("\n") if line.startswith("    valor group-part")]


def filled(command, pdf, ident):
    words = shlex.split(command)[1:]
    out, option = [], None
    for word in words:
        if word == "<company>":
            word = "GRP"
        elif word == "<report.pdf>":
            word = str(pdf)
        elif word == "<id>":
            word = str(ident)
        elif option == "--quote":  # before the names: «<stake>» is a name and the quotation of the stake
            slot = word.strip("<>")
            word = NONE_LENDS if slot == "passage" else " ".join(ROWS[slot])
        elif word in NAMES:
            word = NAMES[word]
        elif option == "--definition":
            word = BASIS if "appraised" in words else AUDITED
        elif option in OPTIONS and word.startswith("<"):
            word = OPTIONS[option]
        elif re.fullmatch(r"<[^<>]+\|[^<>]+>", word):  # one of a list: --scale, --line
            word = "millions" if option == "--scale" else word.strip("<>").split("|")[0]
        assert not word.startswith("<"), (command, word)
        out.append(word)
        option = word
    return out


def test_each_command_of_the_guide_runs_as_written(tmp_path):
    pdf = make_pdf(tmp_path / "report.pdf", PAGES)
    data = tmp_path / "data"
    store = Store(data / "valor.sqlite")
    chart = load_us_gaap()[0]
    detail = {"source": Source.ESEF_XBRL.value, "chart_version": chart.version,
              "mapping_version": load_ifrs(chart)[1].version}
    group = GROUP | {"associates_investments": 1000, "investment_property": 1000}
    for company, name, ticker, lines in ((LEI, "Grupo", "GRP", group), ("lei:SUB", "Filial", "FIL", SUB)):
        store.upsert_company(Company(company, name, ticker=ticker, currency="EUR",
                                     accounting_standard="ifrs-full", detail=detail))
        store.replace_facts(company, Source.ESEF_XBRL, [
            Fact(company, line, 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(v))
            for line, v in millions(lines).items()])
    store.close()
    env = {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}
    found = commands()
    assert {("lender" in c, "--self" in c, " remove " in c) for c in found} >= {
        (True, False, False), (False, True, False), (False, False, True)}
    methods = [re.search(r"--method (\w+)", c)[1] for c in found if "--method" in c]
    assert set(methods) == {"market", "appraised", "stated", "book"}
    [undo] = [c for c in found if " remove " in c]
    for command in (c for c in found if c != undo):
        code, out = run(env, *filled(command, pdf, None))
        assert code == 0, (command, out)
        if "id" in out:  # each on an empty sheet: the commands print the same figures
            code, gone = run(env, *filled(undo, pdf, out["id"]))
            assert code == 0, (undo, gone)


def said(name):
    text = (GUIDE.parents[1] / name).read_text(encoding="utf-8")
    return " ".join(text.split())


def test_the_judgement_of_the_parts_is_never_of_the_price():
    assert "judges how far the outside values can be relied on, never the price" in said(
        "references/sum-of-parts.md")
    assert "Never whether the price paid for the rest of the group is high or low." in said(
        "references/research.md")


def test_a_holding_is_what_step_2_says():
    assert "most of its value" not in said("references/sum-of-parts.md")
    assert "the test of step 2 of `SKILL.md`" in said("references/sum-of-parts.md")


def test_what_the_guide_says_of_scale_and_of_a_removal():
    assert all(f"`--{name.replace('_', '-')}`" in said("references/sum-of-parts.md").split(
        "is compulsory when the command has")[1][:100] for name in ("value", "carrying", "group_goodwill",
                                                                     "adjusted"))
    after = said("references/interrogation.md")
    assert "`group_part_not_asked`" in after
    assert "`reference_without_value`" in after and "`{{valor-table:sources}}`" in after


def test_the_lender_is_judged_in_one_place():
    skill, note = said("SKILL.md"), said("templates/note.md")
    assert "[juicio: limite.financiera_cautiva=<<no_material|no_lo_se>>" in note
    assert "With parts, the marker goes in the subsection of the parts and nowhere else" in skill
    assert "material|no_material" not in said("references/sum-of-parts.md")
