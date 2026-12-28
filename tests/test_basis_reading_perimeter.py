"""A merger, a purchase or a sale is a break of one company: a reading records it, the series is cut there."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import asdict, replace

import pytest
from metric_support import facts_of
from run_support import APPLE
from test_basis_reading import ADOPTION, env, record, world  # noqa: F401  (world is a fixture)
from test_compare_golden import run_cli

from valor import store as stored
from valor.calc import Grid
from valor.citations import Source
from valor.cli import main
from valor.metrics import growth
from valor.model import Flag
from valor.readings import (
    ReadingError,
    add_reading,
    basis_events_of,
    by_event,
    readings_for,
    remove_reading,
    that_count,
    with_readings,
)
from valor.realestate import Kind
from valor.report import basis_extra
from valor.store import Company, Store

MERGER = "On 30 July 2021 the merger by absorption of Liberbank, S.A. into the Bank took effect"
SALE = "In 2021 the Bank sold the insurance portfolio of Example Vida to a third party"
BANK = {"kind": asdict(Kind("bank", None, None, {}, None))}
DOC = "LEI-2021-12-31-ESEF-ES-0"


@pytest.fixture
def setting(tmp_path):
    text = tmp_path / "report.txt"
    text.write_text(f"Note 6 - Business combinations\n{MERGER}.\n{SALE}.\nNote 7 - Other\n", encoding="utf-8")
    source = Source(DOC, "esef_report", str(text), hashlib.sha256(text.read_bytes()).hexdigest())
    store = Store(tmp_path / "valor.sqlite")
    store.upsert_company(Company("lei:X", "Ejemplo", accounting_standard="ifrs-full"))
    yield store, {DOC: source}
    store.close()


def read(store, sources, **more):
    args = dict(company_id="lei:X", event="perimeter", first_fiscal_year=2021, name="Liberbank", quote=MERGER,
                document=DOC, section="Note 6", reason="the merger of the year", filed="2022-02-28",
                standard="ifrs-full", kind="bank")
    return add_reading(store, sources, **{**args, **more})


def test_a_change_of_perimeter_is_recorded_without_a_method_and_cuts_every_total(setting):
    store, sources = setting
    made = read(store, sources)
    assert (made.event, made.method, made.other_name) == ("perimeter", "none", "Liberbank")
    assert made.as_entry()["name"] == "Liberbank"
    [event] = basis_events_of(readings_for(store, "lei:X"))
    assert (event["id"], event["first_fiscal_year"], event["cut"], event["every_total"]) == (
        "perimeter", 2021, True, True)


def test_two_changes_of_perimeter_are_both_kept(setting):
    store, sources = setting
    read(store, sources)
    read(store, sources, name="Example Vida", quote=SALE)
    company = with_readings(Company("lei:X", "Ejemplo", detail=BANK), readings_for(store, "lei:X"))
    assert [e["id"] for e in company.detail["basis_events"]] == ["perimeter", "perimeter"]
    with pytest.raises(ReadingError) as caught:
        read(store, sources, name="liberbank")
    assert caught.value.code == "reading_exists"
    assert "'Liberbank' in 2021" in str(caught.value) and "remove 1`" in str(caught.value)


def test_a_merger_the_tags_already_show_does_not_hide_a_reading(setting):
    store, sources = setting
    read(store, sources)
    tagged = {"id": "perimeter", "first_fiscal_year": 2018, "lines": [], "cut": True, "every_total": True}
    held = Company("lei:X", "Ejemplo", detail={**BANK, "basis_events": [tagged]})
    events = with_readings(held, readings_for(store, "lei:X")).detail["basis_events"]
    assert [e["first_fiscal_year"] for e in events] == [2018, 2021]


@pytest.mark.parametrize(("more", "code"), [
    ({"kind": "general"}, "reading_wrong_kind"),
    ({"kind": "property_owner"}, "reading_wrong_kind"),
    ({"name": "Caja Rural"}, "reading_quote_name"),
    ({"name": " "}, "usage"),
    ({"name": None}, "usage"),
    ({"method": "not_material"}, "usage"),
    ({"filed": "2020-02-28"}, "reading_filing_year"),
    ({"event": "ifrs9", "method": "not_material"}, "usage")])  # --name is of a perimeter alone
def test_what_a_reading_of_the_perimeter_refuses(setting, more, code):
    store, sources = setting
    with pytest.raises(ReadingError) as caught:
        read(store, sources, **more)
    assert caught.value.code == code
    assert readings_for(store, "lei:X") == []


def test_a_database_of_before_keeps_its_readings_and_one_per_event(tmp_path, monkeypatch):
    insert = ("INSERT INTO basis_reading (company_id, event, first_fiscal_year, method, document, section, "
              "quote, reason, created_at) "
              "VALUES ('lei:X', 'ifrs9', ?, 'not_material', 'D', 'S', 'q', 'r', 't')")
    monkeypatch.setattr(stored, "MIGRATIONS", stored.MIGRATIONS[:12])
    old = Store(tmp_path / "valor.sqlite")
    old.upsert_company(Company("lei:X", "Ejemplo"))
    with old.transaction() as db:
        db.execute(insert, (2018,))
    old.close()
    monkeypatch.undo()
    new = Store(tmp_path / "valor.sqlite")
    [reading] = readings_for(new, "lei:X")
    assert (reading.event, reading.other_name) == ("ifrs9", None)
    with pytest.raises(sqlite3.IntegrityError), new.transaction() as db:
        db.execute(insert, (2019,))
    new.close()


def test_an_insurer_reads_it_too(setting):
    store, sources = setting
    assert read(store, sources, kind="insurer").event == "perimeter"


def test_the_command_refuses_it_for_a_general_company(world, capsys):  # noqa: F811
    capsys.readouterr()
    assert main(["basis-reading", "AAPL", "perimeter", "--first-year", "2019", "--name", "Other",
                 "--document", ADOPTION, "--section", "Note 1", "--quote", "x", "--reason", "r"],
                env=env(world)) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "reading_wrong_kind"


def test_a_merger_of_years_before_is_read_in_a_later_filing(setting):
    store, sources = setting
    assert read(store, sources, filed="2026-02-27").first_fiscal_year == 2021
    with pytest.raises(ReadingError, match="one filed from June 2021 on") as caught:
        read(store, sources, name="Example Vida", quote=SALE, filed="2021-02-28")
    assert caught.value.code == "reading_filing_year" and "adoption" not in str(caught.value)


def test_the_run_keeps_every_reading_of_the_perimeter_and_one_of_each_other_event():
    entries = [{"event": "perimeter", "id": 1}, {"event": "ifrs9", "id": 2}, {"event": "perimeter", "id": 3}]
    assert by_event(entries) == {"ifrs9": entries[1], "perimeter": [entries[0], entries[2]]}
    assert by_event(entries[1:2]) == {"ifrs9": entries[1]}


@pytest.mark.parametrize(("name", "quote", "found"), [
    ("Ana", "In 2021 the management of the Bank took over the business of a third party", False),
    ("ING", "During the year the merger by absorption with another bank took effect", False),
    ("Liberbank", "In 2021 the Bank completed the purchase of Liberbank's whole business", True),
    ("Duero", "In 2021 the Bank merged with España-Duero, a savings bank of the region", False),
    ("España-Duero", "In 2021 the Bank merged with España-Duero, a savings bank of the region", True),
    ("Prudential", "In 2021 the Bank bought the life business of Prudential&Sons from its owners", False),
    ("M", "In 2021 the Bank bought the life business of M&G in the United Kingdom", False),
    ("M&G", "In 2021 the Bank bought the life business of M&G in the United Kingdom", True),
    ("A", MERGER, False), ("S.A.", MERGER, False), ("the", MERGER, False), ("S. A.", MERGER, False),
    ("Liberbank, S.A.", MERGER, True),
    ("The S.A. de C.V.", "In 2021 the Bank bought the S.A. de C.V. of a third party in Mexico", False),
    ("Société Anonyme", "In 2021 the Bank bought a société anonyme of a third party in France", False),
    ("BP", "In 2021 the Bank bought the pension fund of BP from its trustees", True)])
def test_the_name_is_read_as_whole_words_of_the_quotation(setting, tmp_path, name, quote, found):
    store, _ = setting
    text = tmp_path / "other.txt"
    text.write_text(f"Note 6 - Business combinations\n{quote}.\n", encoding="utf-8")
    sources = {DOC: Source(DOC, "esef_report", str(text), hashlib.sha256(text.read_bytes()).hexdigest())}
    if found:
        assert read(store, sources, name=name, quote=quote).other_name == name
    else:
        with pytest.raises(ReadingError) as caught:
            read(store, sources, name=name, quote=quote)
        assert caught.value.code == "reading_quote_name"


def test_a_reading_of_the_perimeter_cuts_the_totals_of_its_year_and_no_figure_per_share(setting):
    store, sources = setting
    read(store, sources)
    company = with_readings(Company("lei:X", "Ejemplo", detail=BANK), readings_for(store, "lei:X"))
    lines = {line: {2020: 100, 2021: 180, 2022: 190} for line in ("revenue", "total_assets", "eps_diluted")}
    g = Grid(facts_of(lines), company.detail["basis_events"], kind=Kind("bank", None, None, {}, None))
    cut = "accounting_break_perimeter:2021"
    assert [g.crossed(2020, 2021, [line]) for line in lines] == [cut, cut, None]
    assert g.average("a", 2021, lambda y: g.v("total_assets", y), ["total_assets"]).reason == cut


def test_a_merger_in_mid_year_cuts_its_year_from_the_next_too(setting):
    """Liberbank entered on 30 July 2021: 2021 has five months of it and 2022 twelve."""
    store, sources = setting
    read(store, sources)
    company = with_readings(Company("lei:X", "Ejemplo", detail=BANK), readings_for(store, "lei:X"))
    flat = dict.fromkeys(range(2018, 2025), 100)
    lines = {line: flat for line in ("revenue", "total_assets", "eps_diluted")}
    g = Grid(facts_of(lines), company.detail["basis_events"], kind=Kind("bank", None, None, {}, None))
    cut = "accounting_break_perimeter:2021"
    assert g.crossed(2021, 2022, ["revenue"]) == cut and g.crossed(2021, 2022, ["eps_diluted"]) is None
    assert growth.yoy(g, 2022, growth.revenue, "revenue").reason == cut
    assert growth.cagr(g, 2024, 3, growth.revenue, "revenue").reason == cut  # it starts in the year itself
    assert growth.yoy(g, 2023, growth.revenue, "revenue").value == 0
    assert growth.yoy(g, 2020, growth.revenue, "revenue").value == 0
    assert g.crossed(2021, 2021, ["revenue"]) is None
    mean = g.average("a", 2022, lambda y: g.v("total_assets", y), ["total_assets"])
    assert (mean.value, mean.reason) == (None, cut)
    kept = g.average("a", 2022, lambda y: g.v("total_assets", y), ["total_assets"], across_perimeter=True)
    assert kept.value == 100 and Flag.BASIS_BREAK in kept.flags and "basis_break:perimeter@2022" in kept.notes


def test_the_same_name_in_other_letters_is_the_same_reading(setting, tmp_path):
    store, _ = setting
    text = tmp_path / "avila.txt"
    quote = "In 2021 the Bank absorbed Caja de Ávila and all its branches in the province"
    text.write_text(f"Note 6 - Business combinations\n{quote}.\n", encoding="utf-8")
    sources = {DOC: Source(DOC, "esef_report", str(text), hashlib.sha256(text.read_bytes()).hexdigest())}
    read(store, sources, name="Ávila", quote=quote)
    with pytest.raises(ReadingError) as caught:
        read(store, sources, name="ávila", quote=quote)
    assert caught.value.code == "reading_exists" and "'Ávila' in 2021" in str(caught.value)
    assert read(store, sources, name="ávila", quote=quote, first_fiscal_year=2020).id == 2  # another year
    remove_reading(store, 1)
    assert read(store, sources, name="ÁVILA", quote=quote).id == 3


def test_a_second_reading_of_a_standard_names_the_one_there_is(setting, tmp_path):
    store, _ = setting
    text = tmp_path / "ifrs9.txt"
    quote = "The adoption of IFRS 9 did not have a material effect on the accounts of the Bank"
    text.write_text(f"Note 2 - Policies\n{quote}.\n", encoding="utf-8")
    sources = {DOC: Source(DOC, "esef_report", str(text), hashlib.sha256(text.read_bytes()).hexdigest())}
    given = dict(event="ifrs9", name=None, method="not_material", section="Note 2", quote=quote)
    read(store, sources, **given, first_fiscal_year=2018, filed="2019-02-28")
    with pytest.raises(ReadingError, match=r"ifrs9 in 2018.*remove 1`") as caught:
        read(store, sources, **given, first_fiscal_year=2019, filed="2020-02-28")
    assert caught.value.code == "reading_exists"


@pytest.mark.parametrize(("kind", "candidate", "cuts"), [
    ("bank", None, True), ("insurer", None, True), ("general", {"kind": "bank"}, True),
    ("general", None, False), ("property_owner", None, False), ("general", {"kind": "holding"}, False)])
def test_a_reading_cuts_only_while_the_company_is_of_a_kind_that_takes_it(setting, kind, candidate, cuts):
    store, sources = setting
    read(store, sources)
    company = Company("lei:X", "Ejemplo", detail={"kind": asdict(Kind(kind, None, candidate, {}, None))})
    found = readings_for(store, "lei:X")
    assert bool(with_readings(company, found).detail["basis_events"]) is cuts
    assert bool(that_count(company, found)) is cuts


PURCHASE = "completed the purchase of Example Seguros, S.A. at the beginning of its first quarter of 2019"


def candidate(root, kind):
    """Apple of the frozen cache, kept as a candidate of ``kind``, with a filing that tells of a purchase."""
    text = root / "documents" / "policy.txt"
    text.write_text(f"Note 1 - Business combinations\nThe Company {PURCHASE}.\n", encoding="utf-8")
    store = Store(root / "valor.sqlite")
    [document] = [d for d in store.documents(APPLE) if d.accession == ADOPTION]
    store.upsert_document(replace(document, sha256=hashlib.sha256(text.read_bytes()).hexdigest()))
    company = store.company(APPLE)
    store.upsert_company(replace(company, detail={
        **company.detail, "kind": asdict(Kind("general", None, {"kind": kind}, {}, None))}))
    store.close()


@pytest.mark.parametrize("kind", ["bank", "insurer"])
def test_the_command_records_it_for_a_candidate_and_removes_it(world, capsys, kind):  # noqa: F811
    candidate(world, kind)
    capsys.readouterr()
    given = ["--first-year", "2019", "--name", "Example Seguros", "--document", ADOPTION, "--section",
             "Note 1", "--quote", PURCHASE, "--reason", "r"]
    assert main(["basis-reading", "AAPL", "perimeter", *given], env=env(world)) == 0
    out = json.loads(capsys.readouterr().out)
    assert [out[k] for k in ("id", "event", "method", "name")] == [1, "perimeter", "none", "Example Seguros"]
    assert run_cli(world, "gaps", "AAPL")["basis_readings"][0]["name"] == "Example Seguros"
    assert main(["basis-reading", "AAPL", "perimeter", *given[:2], *given[4:]], env=env(world)) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "usage"  # no --name
    assert main(["basis-reading", "remove", "1"], env=env(world)) == 0
    assert json.loads(capsys.readouterr().out)["name"] == "Example Seguros"


def test_what_is_said_of_a_change_of_standard_is_what_was_said_before(world, capsys):  # noqa: F811
    keys = ["id", "company_id", "event", "first_fiscal_year", "method", "document", "section", "quote",
            "reason", "created_at", "removed_at"]
    _, made = record(world, capsys)
    assert list(made) == [*keys, "next"]
    assert [list(r) for r in run_cli(world, "gaps", "AAPL")["basis_readings"]] == [keys]
    capsys.readouterr()
    assert main(["basis-reading", "remove", "1"], env=env(world)) == 0
    assert list(json.loads(capsys.readouterr().out)) == [*keys, "next"]


def test_a_reading_of_a_company_that_is_no_longer_a_bank_changes_no_figure(world, capsys):  # noqa: F811
    before = run_cli(world, "report-tables", "AAPL")
    candidate(world, "bank")
    given = ["--first-year", "2019", "--name", "Example Seguros", "--document", ADOPTION, "--section",
             "Note 1", "--quote", PURCHASE, "--reason", "r"]
    run_cli(world, "basis-reading", "AAPL", "perimeter", *given)
    store = Store(world / "valor.sqlite")
    company = store.company(APPLE)
    store.upsert_company(replace(company, detail={k: v for k, v in company.detail.items() if k != "kind"}))
    store.close()
    path = world / "after.json"
    after = run_cli(world, "report-tables", "AAPL", "--run", str(path))
    assert after["tables"].keys() == before["tables"].keys()
    assert [n for n in before["tables"] if before["tables"][n] != after["tables"][n] and n != "sources"] == []
    assert json.loads(path.read_text(encoding="utf-8"))["judgements"]["basis_readings"] == []
    assert [r["id"] for r in run_cli(world, "gaps", "AAPL")["basis_readings"]] == [1]  # still there to remove


LINE = "Cambio de perímetro en FY{year}: {name} ({document}, {section})"


def test_the_tables_whose_series_cross_a_merger_say_which(world):  # noqa: F811
    entry = {"event": "perimeter", "first_fiscal_year": 2021, "name": "Liberbank", "document": DOC,
             "section": "Note 6"}
    said = LINE.format(year=2021, **entry)
    basis = {"standard": "ifrs-full", "events": [], "readings": {"perimeter": [entry]}}
    assert [said in " ".join(basis_extra(years, {"basis": basis})) for years in (
        [2020, 2021], [2021, 2022], [2018, 2024], [2019, 2020], [2022, 2023], [2021], [])] == [
        True, True, True, False, False, False, False]
    assert said in " ".join(basis_extra([2020, 2021], {"basis": {**basis, "standard": "us-gaap"}}))
    two = {**basis, "readings": {"perimeter": [entry, {**entry, "first_fiscal_year": 2022, "name": "Otra"}]}}
    assert " ".join(basis_extra([2020, 2023], {"basis": two})).count("Cambio de perímetro") == 2
    gap = {"value": None, "reason": "accounting_break_perimeter:2021"}
    assert said in " ".join(basis_extra([], {"basis": basis}, [None, gap]))  # a gap has no year of its own


def test_a_report_says_the_merger_under_each_table_it_cuts(world):  # noqa: F811
    candidate(world, "bank")
    store = Store(world / "valor.sqlite")
    company = store.company(APPLE)
    store.upsert_company(replace(company, detail={**company.detail, **BANK}))
    store.close()
    given = ["--first-year", "2019", "--name", "Example Seguros", "--document", ADOPTION, "--section",
             "Note 1", "--quote", PURCHASE, "--reason", "r"]
    run_cli(world, "basis-reading", "AAPL", "perimeter", *given)
    tables = run_cli(world, "report-tables", "AAPL")["tables"]
    said = LINE.format(year=2019, name="Example Seguros", document=ADOPTION, section="Note 1")
    # a long table comes in parts; the market table of a bank has ratios of one year, which cross nothing, and
    # its table of stability has no row left: the growth of sales is not one of a bank
    assert {re.sub(r"_\d+$", "", n) for n, t in tables.items() if said in t} == {
        "accounts_is", "accounts_bs", "accounts_cf", "metrics_bank", "metrics_returns", "metrics_cash",
        "metrics_solidity", "metrics_growth"}


def test_the_tables_of_a_bank_use_its_names_and_take_no_cash_from_an_enterprise_value(world):  # noqa: F811
    candidate(world, "bank")
    store = Store(world / "valor.sqlite")
    company = store.company(APPLE)
    store.upsert_company(replace(company, detail={**company.detail, **BANK}))
    store.close()
    tables = run_cli(world, "report-tables", "AAPL")["tables"]
    income = "\n".join(t for n, t in tables.items() if n.startswith("accounts_is"))
    assert "Margen de intereses" in income
    assert "Beneficio bruto" not in income and "deuda financiera" not in income
    assert "Restado del VE como caja" not in tables["identity"]
