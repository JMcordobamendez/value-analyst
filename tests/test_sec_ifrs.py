"""A SEC registrant that reports under IFRS (a 20-F) is fetched with the IFRS mapping (Plan 5): its
figures are ifrs-full ones, its standard is said, its data are read against the IFRS table, and the
adoption of IFRS 16 that its 20-Fs show is an event of the basis register."""

import json

from valor.chart import load_ifrs
from valor.cli import main

from factories import ACME_CIK, facts_payload, seed_sec, seed_tickers

M = 1_000_000


def rows_for(year, *, rou=None):
    accn, filed = f"0000999999-{year - 1999:02d}-000009", f"{year + 1}-03-01"
    flow = dict(taxonomy="ifrs-full", unit="EUR", start=f"{year}-01-01", end=f"{year}-12-31",
                accn=accn, fy=year, form="20-F", filed=filed)
    inst = {k: v for k, v in flow.items() if k != "start"}
    out = [dict(flow, concept="Revenue", val=100 * M * (year - 2015)),
           dict(flow, concept="ProfitLoss", val=10 * M),
           dict(inst, concept="Assets", val=500 * M), dict(inst, concept="EquityAndLiabilities", val=500 * M)]
    if rou is not None:
        out.append(dict(inst, concept="RightofuseAssets", val=rou * M))
    return out


def seed(tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "FORE", "Foreign Plc")])
    rows = [*rows_for(2017), *rows_for(2018), *rows_for(2019, rou=40), *rows_for(2020, rou=45)]
    seed_sec(cache, cik=ACME_CIK, name="Foreign Plc", ticker="FORE", sic="2080",
             facts=facts_payload(ACME_CIK, "Foreign Plc", rows), filings=[])
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def test_an_ifrs_registrant_is_fetched_with_the_ifrs_mapping(capsys, tmp_path):
    env = seed(tmp_path)
    code, report = run(capsys, env, "fetch", "FORE", "--years", "4")
    assert code == 0 and report["fiscal_years"] == [2017, 2018, 2019, 2020] and report["currency"] == "EUR"
    code, accounts = run(capsys, env, "accounts", "FORE", "--years", "4")
    assert code == 0  # read against the IFRS table it was stored with: not stale
    revenue = next(line for line in accounts["lines"] if line["line_item"] == "revenue")["values"]
    assert (revenue["2020"]["value"], revenue["2020"]["concept"]) == (str(500 * M), "ifrs-full:Revenue")


def test_the_standard_and_the_ifrs_16_event_of_a_20_f_filer_are_stored(capsys, tmp_path):
    from valor.store import Store
    env = seed(tmp_path)
    assert run(capsys, env, "fetch", "FORE")[0] == 0
    store = Store(tmp_path / "data" / "valor.sqlite")
    company = store.company("FORE")
    store.close()
    assert company.accounting_standard == "ifrs-full"
    assert company.detail["mapping_version"] == load_ifrs()[1].version
    assert [(e["id"], e["first_fiscal_year"]) for e in company.detail["basis_events"]] == [("ifrs16", 2019)]
    assert company.detail["basis_coverage"]["checked"] == ["ifrs16"]


def test_an_override_of_an_ifrs_filer_takes_the_sign_of_the_ifrs_line(capsys, tmp_path):
    """Other investing flows are a net figure in IFRS (sign 1), a payment in the US GAAP table (-1)."""
    env = seed(tmp_path)
    run(capsys, env, "fetch", "FORE")
    code, created = run(capsys, env, "override", "FORE", "fore:OtherInvesting", "other_investing", "--from",
                        "2017-12-31", "--to", "2020-12-31", "--reason", "the filer's own name for the line")
    assert code == 0 and created["sign"] == 1
