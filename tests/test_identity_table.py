"""The Ficha's engine table (Plan 5; decision 0008 left ISIN and LEI to it): the standard, the
identifiers, the primary source and the cross-check, and the source of every year shown; and the
words of «Lo que no sé» and of the sources for what is new in Plan 5."""

import json

import pytest
from esef_support import ISIN, LEI, SEC_CIK, sec_20f_rows, seed_esef_world, seed_gleif

from valor.cli import main
from valor.report import (
    ALSO_ITEMS,
    GAP_TEXT,
    RUN_ORDER,
    SOURCE_KIND,
    YEARS_PER_ROW,
    identity_tables,
    label_es,
)

from factories import facts_payload, seed_acme, seed_sec, seed_tickers

US = {"standard": "us-gaap", "lei": None, "isin": None, "cik": "0000320193", "source": "sec_xbrl",
      "cross_check": None, "years": {"sec_xbrl": [2019, 2020, 2021]}}


def test_a_us_filer_shows_its_cik_and_one_source():
    text = identity_tables(US)["identity"]
    assert text.startswith("<!-- valor-table:identity -->\n**Identificación y fuentes de las cifras**")
    assert "| Norma contable | US GAAP |" in text and "| CIK | 0000320193 |" in text
    assert "| LEI | — |" in text and "| Fuente de contraste | — |" in text
    assert "| Años por fuente | SEC (XBRL de los informes anuales): 2019-2021 |" in text


def test_an_esef_filer_with_a_20f_shows_both_sources_and_their_comparison():
    identity = {"standard": "ifrs-full", "lei": LEI, "isin": ISIN, "cik": None, "source": "esef_xbrl",
                "cross_check": {"source": "sec_xbrl", "company_id": "sec:0000888888",
                                "summary": {"compared_years": [2022, 2023], "agreed": 9,
                                            "conflicts": [{"line_item": "revenue"}]}},
                "years": {"esef_xbrl": [2022, 2023, 2024, 2025], "sec_xbrl": [2020, 2021]}}
    text = identity_tables(identity)["identity"]
    assert f"| LEI | {LEI} |" in text and f"| ISIN | {ISIN} |" in text
    assert "| Norma contable | NIIF (IFRS) |" in text
    assert "| Fuente de contraste | SEC (XBRL de los informes anuales), sec:0000888888 |" in text
    assert "| Contraste | 2 años comparados, 9 cifras iguales, 1 en conflicto |" in text
    assert ("| Años por fuente | ESEF/UKSEF (filings.xbrl.org): 2022-2025; SEC (XBRL de los informes "
            "anuales): 2020-2021 |") in text


def test_the_table_comes_right_after_the_summary_and_the_new_reasons_have_their_words():
    assert RUN_ORDER[:3] == ("summary_figures", "overrides", "identity")
    texts = dict(GAP_TEXT)
    assert {"note_only", "other_currency:", "conflict:sources", "conflict:twins"} <= set(texts)
    assert SOURCE_KIND["esef_report"] == "informe ESEF"


@pytest.fixture
def env(tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_esef_world(cache)
    seed_gleif(cache)
    seed_tickers(cache, [(SEC_CIK, "EJM", "Ejemplo Industrial SA")])
    seed_sec(cache, cik=SEC_CIK, name="Ejemplo Industrial SA", ticker="EJM", sic="2300",
             facts=facts_payload(SEC_CIK, "Ejemplo Industrial SA", sec_20f_rows()), filings=[])
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def test_the_run_of_an_esef_company_carries_its_identity_and_its_reports_as_sources(capsys, env, tmp_path):
    assert run(capsys, env, "fetch", ISIN, "--sec", "EJM")[0] == 0
    path = tmp_path / "run.json"
    code, out = run(capsys, env, "report-tables", LEI, "--run", str(path))
    assert code == 0 and out["order"][:2] == ["summary_figures", "identity"]
    identity = out["tables"]["identity"]
    assert f"| LEI | {LEI} |" in identity and f"| ISIN | {ISIN} |" in identity
    assert "SEC (XBRL de los informes anuales): 2020-2022" in identity
    assert "informe ESEF" in out["tables"]["sources"]  # its stored reports are citable sources
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert "identity" in saved["tables"] and saved["company_id"] == f"lei:{LEI}"


# ---- the engine's own reading of the run: who is primary, which years, which standard ---------------

@pytest.fixture
def env_conflict(tmp_path):
    """The same pair, with the 20-F disagreeing on the revenue of 2025."""
    cache = tmp_path / "data" / "cache"
    seed_esef_world(cache)
    seed_gleif(cache)
    seed_tickers(cache, [(SEC_CIK, "EJM", "Ejemplo Industrial SA")])
    seed_sec(cache, cik=SEC_CIK, name="Ejemplo Industrial SA", ticker="EJM", sic="2300",
             facts=facts_payload(SEC_CIK, "Ejemplo Industrial SA", sec_20f_rows(revenue_2025=900)),
             filings=[])
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def identity_of(capsys, env, *fetch, report=()):
    assert run(capsys, env, "fetch", *fetch)[0] == 0
    code, out = run(capsys, env, "report-tables", *report)
    assert code == 0
    return out["tables"]["identity"]


def test_the_sec_as_primary_is_the_source_and_the_esef_report_is_the_contrast(capsys, env_conflict):
    text = identity_of(capsys, env_conflict, ISIN, "--sec", "EJM", "--primary", "sec", report=(LEI,))
    assert "| Fuente principal | SEC (XBRL de los informes anuales) |" in text
    assert f"| Fuente de contraste | ESEF/UKSEF (filings.xbrl.org), lei:{LEI} |" in text
    assert "| Contraste | 4 años comparados, 11 cifras iguales, 1 en conflicto |" in text
    assert "| Años por fuente | SEC (XBRL de los informes anuales): 2020-2025 |" in text
    assert "| Norma contable | NIIF (IFRS) |" in text


def test_the_esef_as_primary_has_the_same_comparison_seen_from_the_other_side(capsys, env_conflict):
    text = identity_of(capsys, env_conflict, ISIN, "--sec", "EJM", report=(LEI,))
    assert "| Fuente principal | ESEF/UKSEF (filings.xbrl.org) |" in text
    assert "| Fuente de contraste | SEC (XBRL de los informes anuales), sec:0000888888 |" in text
    assert "| Contraste | 4 años comparados, 11 cifras iguales, 1 en conflicto |" in text


def test_in_a_linked_pair_the_cik_is_the_one_of_the_20f_not_a_false_gap(capsys, env):
    text = identity_of(capsys, env, ISIN, "--sec", "EJM", report=(LEI,))
    assert f"| LEI | {LEI} |" in text and "| CIK | 0000888888 |" in text
    text = identity_of(capsys, env, ISIN, "--sec", "EJM", "--primary", "sec", report=(LEI,))
    assert f"| LEI | {LEI} |" in text and f"| ISIN | {ISIN} |" in text and "| CIK | 0000888888 |" in text


def test_only_the_years_of_the_table_are_credited_to_their_source(capsys, env):
    text = identity_of(capsys, env, ISIN, "--sec", "EJM", report=(LEI, "--years", "2"))
    assert "| Años por fuente | ESEF/UKSEF (filings.xbrl.org): 2024-2025 |" in text


def test_a_sec_only_ifrs_company_is_ifrs_with_one_source_and_no_lei(capsys, env):
    text = identity_of(capsys, env, "EJM", "--years", "10", report=("EJM",))
    assert "| Norma contable | NIIF (IFRS) |" in text and "| CIK | 0000888888 |" in text
    assert "| LEI | — |" in text and "| Fuente de contraste | — |" in text
    assert "| Fuente principal | SEC (XBRL de los informes anuales) |" in text
    assert "| Años por fuente | SEC (XBRL de los informes anuales): 2020-2025 |" in text


def test_a_us_company_shows_us_gaap_its_cik_and_its_one_source(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", interim=True)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    text = identity_of(capsys, env, "ACME", "--years", "10", report=("ACME", "--years", "10"))
    assert "| Norma contable | US GAAP |" in text and "| CIK | 0000999999 |" in text
    assert "| Fuente principal | SEC (XBRL de los informes anuales) |" in text
    assert "| Años por fuente | SEC (XBRL de los informes anuales): 2019-2021 |" in text


def test_each_new_reason_says_what_it_is_in_the_words_of_the_note():
    texts = dict(GAP_TEXT)
    assert texts["note_only"] == "solo en las notas del informe ESEF: texto sin cifra etiquetada"
    assert texts["other_currency:"] == "el informe la presenta en otra moneda: no se convierte"
    assert texts["conflict:sources"] == "el informe ESEF y el 20-F de la SEC dan valores distintos"
    assert texts["conflict:twins"] == "dos versiones del mismo informe ESEF dan valores distintos"


def test_a_padded_year_without_a_report_is_credited_to_no_source(monkeypatch):
    """A fact standing for «no report that year» is no figure of its source (``NO_FILING_FOR_YEAR``)."""
    from decimal import Decimal

    import valor.cli as cli
    from valor.model import NO_FILING_FOR_YEAR, Fact, Source, Status
    from valor.store import Company

    def one(reason, year, source, line="revenue"):  # the facts of a Grid: one per line and year
        if reason is None:
            return Fact("c", line, year, f"{year}-12-31", source, Status.OFFICIAL, value=Decimal(1))
        return Fact("c", line, year, f"{year}-12-31", source, Status.MISSING, reason=reason)

    facts = [one(None, 2021, Source.SEC_XBRL), one(NO_FILING_FOR_YEAR, 2020, Source.SEC_XBRL),
             one(NO_FILING_FOR_YEAR, 2021, Source.ESEF_XBRL, "ebit"),
             Fact("c", "cash", 2021, "2021-12-31", Source.ESEF_XBRL, Status.MISSING, reason="gap")]
    monkeypatch.setattr(cli, "_facts", lambda ctx, company: facts)
    identity = cli._identity(None, Company(company_id="sec:1", name="X"), [2020, 2021])
    # the gap of a figure the report holds is credited (it has no value); the padded years are not
    assert identity["years"] == {"sec_xbrl": [2021], "esef_xbrl": [2021]}


def test_the_discontinued_years_are_those_of_the_ficha_only(monkeypatch):
    from decimal import Decimal

    import valor.cli as cli
    from valor.model import Fact, Source, Status
    from valor.store import Company

    def one(year, value):
        return Fact("c", "discontinued_ops", year, f"{year}-12-31", Source.SEC_XBRL,
                    Status.OFFICIAL, value=Decimal(value))

    monkeypatch.setattr(cli, "_facts", lambda ctx, company: [one(2019, "5"), one(2020, "-6")])
    identity = cli._identity(None, Company(company_id="sec:1", name="X", currency="USD"), [2020, 2021])
    assert identity["discontinued"] == {2020: Decimal("-6")} and identity["currency"] == "USD"


def _fact(line, year, concept, value="1"):
    from decimal import Decimal

    from valor.model import Fact, Source, Status
    if value is None:
        return Fact("c", line, year, f"{year}-12-31", Source.ESEF_XBRL, Status.MISSING, reason="gap",
                    concept=concept)
    return Fact("c", line, year, f"{year}-12-31", Source.ESEF_XBRL, Status.OFFICIAL,
                value=Decimal(value), concept=concept)


def test_a_line_whose_concept_changes_between_years_is_recorded_in_the_ficha(monkeypatch):
    import valor.cli as cli
    from valor.store import Company

    facts = [_fact("dps", 2024, "ifrs-full:Proposed"), _fact("dps", 2025, "ifrs-full:Recognised"),
             _fact("dps", 2026, "ifrs-full:Recognised"),
             _fact("revenue", 2024, "ifrs-full:Revenue"), _fact("revenue", 2025, "ifrs-full:Revenue"),
             _fact("net_income", 2024, "ifrs-full:A"), _fact("net_income", 2025, "ifrs-full:B", None),
             _fact("ebit", 2025, None)]
    monkeypatch.setattr(cli, "_facts", lambda ctx, company: facts)
    identity = cli._identity(None, Company(company_id="esef:1", name="X"), [2024, 2025, 2026])
    assert identity["concept_changes"] == {
        "dps": {2024: "ifrs-full:Proposed", 2025: "ifrs-full:Recognised", 2026: "ifrs-full:Recognised"}}
    text = identity_tables(identity)["identity"]
    assert ("| Concepto por año: dividendo por acción | 2024: ifrs-full:Proposed; "
            "2025-2026: ifrs-full:Recognised |") in text
    assert "Concepto por año: ingresos" not in text and "net_income" not in text
    assert "Concepto por año" not in identity_tables(US)["identity"]


def test_the_ficha_shows_the_sector_code_and_the_fetch_date_and_a_dash_when_the_engine_has_none():
    text = identity_tables({**US, "sector_code": "3571", "fetched_on": "2026-11-21"})["identity"]
    assert "| Código de sector | 3571 |" in text and "| Datos descargados | 2026-11-21 |" in text
    bare = identity_tables(US)["identity"]
    assert "| Código de sector | — |" in bare and "| Datos descargados | — |" in bare


def test_the_identity_carries_the_sector_code_and_the_fetch_date_of_the_company(monkeypatch):
    import valor.cli as cli
    from valor.store import Company

    monkeypatch.setattr(cli, "_facts", lambda ctx, company: [])
    identity = cli._identity(None, Company(company_id="sec:1", name="X", sector_code="3571",
                                           fetched_on="2026-11-21"), [2020])
    assert identity["sector_code"] == "3571" and identity["fetched_on"] == "2026-11-21"


def test_a_year_without_a_concept_or_outside_the_ficha_is_no_concept_change(monkeypatch):
    import valor.cli as cli
    from valor.store import Company

    facts = [_fact("revenue", 2023, None), _fact("revenue", 2024, "ifrs-full:Revenue"),  # PDF year, ESEF year
             _fact("ebit", 2022, "ifrs-full:Old"), _fact("ebit", 2023, "ifrs-full:New"),  # 2022 is not shown
             _fact("ebit", 2024, "ifrs-full:New")]
    monkeypatch.setattr(cli, "_facts", lambda ctx, company: facts)
    identity = cli._identity(None, Company(company_id="esef:1", name="X"), [2023, 2024])
    assert "concept_changes" not in identity


def test_the_ficha_shows_five_concept_changes_and_names_the_rest():
    lines = ["revenue", "ebit", "net_income", "dps", "eps_basic", "total_assets", "cash"]
    changes = {line: {2024: "ifrs-full:A", 2025: "ifrs-full:B"} for line in lines}
    text = identity_tables({**US, "concept_changes": changes})["identity"]
    assert text.count("| Concepto por año: ") == 5
    assert "| Concepto por año | … y 2 métricas más con cambio de concepto: " in text
    for line in lines[5:]:
        assert label_es(line, line).lower() in text.split("… y 2 métricas")[1].split("\n")[0]
    few = identity_tables({**US, "concept_changes": dict(list(changes.items())[:5])})["identity"]
    assert "métricas más" not in few


def test_exactly_one_change_over_the_cap_is_shown_whole_not_folded_into_one_more():
    lines = ["revenue", "ebit", "net_income", "dps", "eps_basic", "total_assets"]
    changes = {line: {2024: "ifrs-full:A", 2025: "ifrs-full:B"} for line in lines}
    text = identity_tables({**US, "concept_changes": changes})["identity"]
    assert text.count("| Concepto por año: ") == 6
    assert "métricas más" not in text and "métrica más" not in text


# ---- a measure the filing also reports and the engine does not use is listed, never dropped ---------


def _shadowing(line, year, concept, value, others):
    from decimal import Decimal

    from valor.model import Fact, Source, Status
    return Fact("c", line, year, f"{year}-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(value),
                concept=concept, detail={"shadowed": [
                    {"concept": c, "value": v, "document": "d", "why": why} for c, v, why in others]})


def _also(monkeypatch, facts, years=(2023, 2024)):
    import valor.cli as cli
    from valor.store import Company

    monkeypatch.setattr(cli, "_facts", lambda ctx, company: facts)
    return cli._identity(None, Company(company_id="esef:1", name="X"), list(years))


def test_the_identity_lists_the_other_measure_a_filing_reports_beside_the_figure_used(monkeypatch):
    facts = [_shadowing("revenue", 2023, "ifrs-full:Revenue", "1000000000",
                        [("ifrs-full:RevenueFromContracts", "953000000", "lower_rank")]),
             _shadowing("revenue", 2024, "ifrs-full:Revenue", "1100000000",
                        [("ifrs-full:RevenueFromContracts", "1055000000", "lower_rank")]),
             _shadowing("dps", 2024, "ifrs-full:Dps", "0.5",
                        [("ifrs-full:DpsDeclared", "0.65", "lower_rank")])]
    identity = _also(monkeypatch, facts)
    assert set(identity["also_reported"]) == {"revenue", "dps"}
    text = identity_tables(identity)["identity"]
    assert ("| Otra medida etiquetada, no usada: ingresos | 2023: ifrs-full:RevenueFromContracts 953,0 M; "
            "2024: ifrs-full:RevenueFromContracts 1.055,0 M |") in text
    assert ("| Otra medida etiquetada, no usada: dividendo por acción | "
            "2024: ifrs-full:DpsDeclared 0,65 |") in text


def test_only_a_lower_ranked_measure_of_a_year_shown_is_listed(monkeypatch):
    facts = [_shadowing("revenue", 2023, "ifrs-full:Revenue", "1000000000",
                        [("ifrs-full:Old", "900000000", "older_filing"),
                         ("ifrs-full:Over", "800000000", "overridden")]),
             _shadowing("ebit", 2020, "ifrs-full:Ebit", "5", [("ifrs-full:Other", "6", "lower_rank")])]
    identity = _also(monkeypatch, facts)
    assert "also_reported" not in identity
    assert "Otra medida" not in identity_tables(identity)["identity"]


def test_the_ficha_shows_three_other_measures_and_names_the_rest():
    items = [{"year": 2024, "concept": "ifrs-full:B", "value": "5000000"}]
    lines = ["revenue", "ebit", "net_income", "dps", "eps_basic", "total_assets"]
    also = {line: {"unit": "currency", "items": items} for line in lines}
    text = identity_tables({**US, "also_reported": also})["identity"]
    assert text.count("| Otra medida etiquetada, no usada: ") == 3
    assert "| Otra medida etiquetada, no usada | … y 3 líneas más con otra medida etiquetada: " in text
    tail = text.split("… y 3 líneas más")[1].split("\n")[0]
    for line in lines[3:]:
        assert label_es(line, line).lower() in tail
    four = identity_tables({**US, "also_reported": dict(list(also.items())[:4])})["identity"]
    assert four.count("| Otra medida etiquetada, no usada: ") == 4 and "líneas más" not in four


def _items(*years, concept="ifrs-full:B", value="5000000"):
    return [{"year": y, "concept": concept, "value": value} for y in years]


def test_an_other_measure_carries_the_unit_of_its_line_like_the_discontinued_operations_row():
    also = {"revenue": {"unit": "currency", "items": _items(2024)},
            "shares_diluted": {"unit": "shares", "items": _items(2024, value="7000000")},
            "dps": {"unit": "per_share", "items": _items(2024, value="0.65")}}
    text = identity_tables({**US, "currency": "EUR", "also_reported": also})["identity"]
    assert "| Otra medida etiquetada, no usada: ingresos | 2024: ifrs-full:B 5,0 M EUR |" in text
    assert "2024: ifrs-full:B 7,0 M |" in text and "7,0 M EUR" not in text
    assert "2024: ifrs-full:B 0,65 |" in text and "0,65 M" not in text


def test_an_other_measure_with_no_known_basis_shows_its_concept_and_no_value():
    also = {"dps": {"unit": "per_share", "items": [{"year": 2024, "concept": "ifrs-full:B", "value": None}]}}
    text = identity_tables({**US, "also_reported": also})["identity"]
    assert "| Otra medida etiquetada, no usada: dividendo por acción | 2024: ifrs-full:B |" in text


def test_a_row_of_other_measures_shows_the_latest_entries_and_counts_the_older_ones():
    also = {"revenue": {"unit": "currency", "items": _items(*range(2017, 2025))}}
    text = identity_tables({**US, "also_reported": also})["identity"]
    row = next(r for r in text.splitlines() if r.startswith("| Otra medida etiquetada, no usada: ingresos"))
    assert row.startswith("| Otra medida etiquetada, no usada: ingresos | 2024: ") and "2023: " not in row
    assert row.endswith("; … y 7 cifras más |")


def test_five_rivals_in_one_year_are_entries_of_their_own_and_the_row_keeps_the_latest():
    items = [{"year": 2024, "concept": f"ifrs-full:R{k}", "value": "5000000"} for k in range(5)]
    also = {"revenue": {"unit": "currency", "items": items}}
    text = identity_tables({**US, "also_reported": also})["identity"]
    row = next(r for r in text.splitlines() if r.startswith("| Otra medida etiquetada, no usada: ingresos"))
    assert "ifrs-full:R4" in row and "ifrs-full:R0" not in row and row.endswith("; … y 4 cifras más |")


def test_a_concept_change_row_shows_the_latest_years_and_counts_the_older_ones():
    changes = {"dps": {y: ("ifrs-full:A" if y % 2 else "ifrs-full:B") for y in range(2017, 2025)}}
    text = identity_tables({**US, "concept_changes": changes})["identity"]
    row = next(r for r in text.splitlines() if r.startswith("| Concepto por año: dividendo"))
    assert row.endswith("; … y 6 años más |") and "2023" in row and "2022" not in row


def test_the_identity_reads_the_basis_of_a_split_per_share_value_and_a_missing_one_has_no_value(monkeypatch):
    facts = [_shadowing("dps", 2024, "ifrs-full:Dps", "0.67",
                        [("ifrs-full:DpsDeclared", "2.00", "lower_rank")]),
             _shadowing("dps", 2023, "ifrs-full:Dps", "0.60",
                        [("ifrs-full:DpsDeclared", "1.90", "lower_rank")])]
    facts[0].detail["shadowed"][0]["on_basis"] = "0.667"
    facts[1].detail["shadowed"][0]["on_basis"] = None
    items = _also(monkeypatch, facts)["also_reported"]["dps"]["items"]
    assert [(i["year"], i["value"]) for i in items] == [(2023, None), (2024, "0.667")]


def test_the_worst_case_ficha_still_fits_one_page_in_the_pdf():
    from test_pdfcheck import verdict
    from test_pdfreport import note

    concepts = {line: {y: f"ifrs-full:VeryLongConceptNameNumber{y % 2}ForThisLine" for y in range(2015, 2025)}
                for line in ["revenue", "ebit", "net_income", "dps", "eps_basic", "total_assets"]}
    also = {line: {"unit": "currency", "items": [
        {"year": y, "concept": f"ifrs-full:AnotherVeryLongConceptName{k}ForThisLine", "value": "123456789"}
        for y in range(2015, 2025) for k in range(2)]}
        for line in ["revenue", "ebit", "net_income", "dps", "eps_basic", "total_assets"]}
    identity = {**US, "currency": "EUR", "concept_changes": concepts, "also_reported": also,
                "discontinued": {2023: 5_000_000}, "esef_carve_out": [2022],
                "client_funds": {"year": 2024, "lines": [["restricted_cash", 1_500_000],
                                                         ["client_funds_assets", 12_300_000],
                                                         ["client_funds_obligations", 11_000_000]]},
                "ev_cash": {"year": 2024, "lines": [["cash", 5_000_000, None],
                                                    ["liquid_investments", None, "assumed_zero"],
                                                    ["marketable_current", None, "conflict:sources"]]}}
    codes, result = verdict(note(identity_tables(identity)["identity"]))
    assert codes == [], result


def test_an_entry_with_no_basis_of_a_split_figure_shows_no_value_but_a_plain_one_keeps_it(monkeypatch):
    """A store fetched before ``on_basis`` existed: its shadowed entries are as printed, and the figure
    beside them is on the basis of a split."""
    split = _shadowing("dps", 2024, "ifrs-full:Dps", "0.67",
                       [("ifrs-full:DpsDeclared", "2.00", "lower_rank")])
    split.detail["split_adjustment"] = {"factor": "0.3333", "from_value": "2.00", "latest_filing": "A"}
    plain = _shadowing("dps", 2023, "ifrs-full:Dps", "0.60",
                       [("ifrs-full:DpsDeclared", "1.90", "lower_rank")])
    money = _shadowing("revenue", 2024, "ifrs-full:Revenue", "1000",
                       [("ifrs-full:Other", "900", "lower_rank")])
    money.detail["split_adjustment"] = {"factor": "0.3333", "from_value": "1", "latest_filing": "A"}
    found = _also(monkeypatch, [split, plain, money])["also_reported"]
    assert [(i["year"], i["value"]) for i in found["dps"]["items"]] == [(2023, "1.90"), (2024, None)]
    assert [i["value"] for i in found["revenue"]["items"]] == ["900"]  # an amount is not on a share basis


def _name(tag, k):
    # a 126-character concept name with no digit, like the longest of the taxonomy (a digit stops the
    # renderer breaking the word)
    return f"ifrs-full:{tag}{chr(65 + k)}".ljust(126, "X")


# the tallest row that is not folded, and one that is
@pytest.mark.parametrize("entries", [ALSO_ITEMS + 1, 50])
def test_the_largest_ficha_the_caps_allow_fits_one_page_in_the_pdf(entries):
    """Every cap at its maximum: the also-reported lines (the cap and the fold row), the concept lines (the
    cap and the fold row), five rivals a year, 126-character names with no digit (like the longest of the
    taxonomy: a digit stops the renderer breaking the word)."""
    from test_pdfcheck import verdict
    from test_pdfreport import note

    lines = ["revenue", "ebit", "net_income", "dps", "eps_basic", "total_assets", "cash"]
    concepts = {line: {y: _name("Change", y - 2015) for y in range(2015, 2025)} for line in lines}
    also = {line: {"unit": "currency", "items": [
        {"year": 2024 - i // 5, "concept": _name("Rival", i % 5), "value": "123456789"}
        for i in range(entries)]} for line in lines}
    identity = {**US, "currency": "EUR", "concept_changes": concepts, "also_reported": also,
                "discontinued": {2023: 5_000_000}, "esef_carve_out": [2022]}
    codes, result = verdict(note(identity_tables(identity)["identity"]))
    assert codes == [], result


def test_a_fold_always_hides_two_or_more_items_never_one():
    one_more = {"revenue": {"unit": "currency", "items": _items(*range(2017, 2017 + ALSO_ITEMS + 1))}}
    text = identity_tables({**US, "also_reported": one_more})["identity"]
    assert "más" not in text.split("ingresos")[1].split("\n")[0]  # the one item left is shown whole
    two_more = {"revenue": {"unit": "currency", "items": _items(*range(2017, 2017 + ALSO_ITEMS + 2))}}
    row = identity_tables({**US, "also_reported": two_more})["identity"].split("ingresos")[1].split("\n")[0]
    assert row.endswith("; … y 2 cifras más |")
    one_year_more = {"dps": {y: f"ifrs-full:{y}" for y in range(2023, 2023 + YEARS_PER_ROW + 1)}}
    assert "años más" not in identity_tables({**US, "concept_changes": one_year_more})["identity"]


# ---- the Ficha shows the client funds and the lines the headline EV subtracts as cash (spec l. 420, 446) ---


def _grid_facts(**amounts):
    """One balance sheet of 2025: ``line=value`` (a ``None`` value is an untagged line, so no fact)."""
    return [_fact(line, 2025, "x:c", value) for line, value in amounts.items() if value is not None]


def _ficha(monkeypatch, facts, years=(2024, 2025), currency="EUR"):
    import valor.cli as cli
    from valor.store import Company

    monkeypatch.setattr(cli, "_facts", lambda ctx, company: facts)
    identity = cli._identity(None, Company(company_id="esef:1", name="X", currency=currency), list(years))
    return identity, identity_tables(identity)["identity"]


def test_a_company_without_client_funds_shows_no_client_funds_row(monkeypatch):
    identity, text = _ficha(monkeypatch, _grid_facts(cash="5000000"))
    assert "client_funds" not in identity
    assert "Fondos de clientes" not in text and "clientes" not in text


def test_the_ficha_shows_the_three_client_funds_lines_of_the_latest_year(monkeypatch):
    _, text = _ficha(monkeypatch, _grid_facts(
        cash="5000000", restricted_cash="1500000", client_funds_assets="12300000",
        client_funds_obligations="11000000"))
    assert ("| Fondos de clientes y efectivo restringido, 2025 | "
            "Efectivo restringido (no es caja): 1,5 M EUR; "
            "Efectivo e inversiones de clientes (no es caja): 12,3 M EUR; "
            "Obligaciones con clientes, vales y tarjetas en circulación (no es deuda financiera): "
            "11,0 M EUR |") in text


def test_the_client_funds_lines_are_the_ones_the_chart_flags_never_a_typed_list():
    from valor.chart import load_chart
    from valor.metrics.blocks import client_funds_lines

    assert client_funds_lines() == tuple(line.id for line in load_chart().lines if line.client_funds)
    assert set(client_funds_lines()) == {"restricted_cash", "client_funds_assets",
                                         "client_funds_obligations"}


def test_restricted_cash_and_obligations_without_a_client_funds_asset_still_show_the_row(monkeypatch):
    _, text = _ficha(monkeypatch, _grid_facts(restricted_cash="500", client_funds_obligations="300"))
    row = next(r for r in text.splitlines() if r.startswith("| Fondos de clientes y efectivo restr"))
    assert "Efectivo restringido (no es caja): <0,1 M EUR;" in row
    assert "Efectivo e inversiones de clientes (no es caja): —;" in row and row.endswith("<0,1 M EUR |")


def test_restricted_cash_alone_shows_the_row_with_dashes_for_the_rest(monkeypatch):
    _, text = _ficha(monkeypatch, _grid_facts(restricted_cash="2500000"))
    row = next(r for r in text.splitlines() if r.startswith("| Fondos de clientes y efectivo restr"))
    assert "Efectivo restringido (no es caja): 2,5 M EUR;" in row
    assert "(no es caja): —;" in row and row.endswith(": — |")


def test_the_ficha_lists_the_lines_the_ev_subtracts_as_cash_from_the_ev_code(monkeypatch):
    from valor.metrics.blocks import ev_cash_lines

    lines = ev_cash_lines()
    assert lines[0] == "cash" and "liquid_investments" in lines and "marketable_current" in lines
    assert "client_funds_assets" not in lines and "restricted_cash" not in lines
    identity, text = _ficha(monkeypatch, _grid_facts(cash="5000000", liquid_investments="1000000",
                                                     marketable_current="2500000"))
    assert [line for line, *_ in identity["ev_cash"]["lines"]] == list(lines)
    assert ("| Restado del VE como caja, 2025 | Efectivo y equivalentes: 5,0 M EUR; "
            "Depósitos, letras y fondos monetarios: 1,0 M EUR; Valores negociables, corrientes: 2,5 M EUR |"
            ) in text


def test_an_untagged_liquid_line_says_the_ev_counts_it_as_zero(monkeypatch):
    _, text = _ficha(monkeypatch, _grid_facts(cash="5000000", marketable_current="2500000"))
    row = next(r for r in text.splitlines() if r.startswith("| Restado del VE como caja"))
    assert "Depósitos, letras y fondos monetarios: sin cifra, cuenta 0;" in row
    assert "0,0" not in row and "el VE no se calcula" not in row


def _gap(line, reason, status="missing"):
    from valor.model import Fact, Source, Status
    return Fact("c", line, 2025, "2025-12-31", Source.ESEF_XBRL, Status(status), reason=reason)


def test_a_conflicting_or_unread_line_says_the_ev_is_not_calculated_with_its_reason(monkeypatch):
    for reason, status in (("conflict:sources", "conflict"), ("not_read_in_pdf", "missing")):
        facts = [*_grid_facts(cash="5000000"), _gap("marketable_current", reason, status)]
        identity, text = _ficha(monkeypatch, facts)
        row = next(r for r in text.splitlines() if r.startswith("| Restado del VE como caja"))
        assert "Valores negociables, corrientes: — (el VE no se calcula)" in row, row
        entry = next(e for e in identity["ev_cash"]["lines"] if e[0] == "marketable_current")
        assert entry[1] is None and entry[2] == reason


def test_an_untagged_cash_is_a_gap_the_ev_does_not_calculate(monkeypatch):
    identity, text = _ficha(monkeypatch, _grid_facts(marketable_current="2500000"))
    row = next(r for r in text.splitlines() if r.startswith("| Restado del VE como caja"))
    assert "Efectivo y equivalentes: — (el VE no se calcula);" in row
    assert identity["ev_cash"]["lines"][0][2] == "not_tagged"


def test_the_ficha_says_restricted_client_funds_are_not_subtracted_only_when_the_company_has_them(
        monkeypatch):
    _, with_funds = _ficha(monkeypatch, _grid_facts(cash="5000000", client_funds_assets="1000000"))
    row = next(r for r in with_funds.splitlines() if r.startswith("| Restado del VE como caja"))
    assert row.endswith(". Los fondos de clientes restringidos no se restan; la caja ligada al float "
                        "sin restricción no se separa, así que la caja restada puede incluirla |")
    _, without = _ficha(monkeypatch, _grid_facts(cash="5000000"))
    assert "no se restan" not in without


def test_a_tagged_zero_shows_zero_not_a_dash_in_both_rows(monkeypatch):
    _, text = _ficha(monkeypatch, _grid_facts(cash="0", marketable_current="0", restricted_cash="0"))
    cash = next(r for r in text.splitlines() if r.startswith("| Restado del VE como caja"))
    assert "Efectivo y equivalentes: 0,0 M EUR;" in cash
    assert "Valores negociables, corrientes: 0,0 M EUR" in cash
    funds = next(r for r in text.splitlines() if r.startswith("| Fondos de clientes y efectivo"))
    assert "Efectivo restringido (no es caja): 0,0 M EUR;" in funds


def test_a_client_funds_line_tagged_zero_still_shows_the_row(monkeypatch):
    identity, text = _ficha(monkeypatch, _grid_facts(client_funds_obligations="0"))
    assert "client_funds" in identity and "| Fondos de clientes y efectivo restringido, 2025 |" in text
