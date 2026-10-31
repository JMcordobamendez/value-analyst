"""The Ficha's engine table (Plan 5; decision 0008 left ISIN and LEI to it): the standard, the
identifiers, the primary source and the cross-check, and the source of every year shown; and the
words of «Lo que no sé» and of the sources for what is new in Plan 5."""

import json

import pytest
from esef_support import ISIN, LEI, SEC_CIK, sec_20f_rows, seed_esef_world, seed_gleif

from valor.cli import main
from valor.report import GAP_TEXT, RUN_ORDER, SOURCE_KIND, identity_tables

from factories import facts_payload, seed_sec, seed_tickers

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
    assert "SEC (XBRL de los informes anuales): 2020-2021" in identity
    assert "informe ESEF" in out["tables"]["sources"]  # its stored reports are citable sources
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert "identity" in saved["tables"] and saved["company_id"] == f"lei:{LEI}"
