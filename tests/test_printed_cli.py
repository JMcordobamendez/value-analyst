import io
import json
from contextlib import redirect_stdout
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from pdf_support import make_pdf
from test_printed import CALENDAR, DEFINITION, LEI, PAGES, TOTAL, facts, page

from valor.chart import load_ifrs, load_us_gaap
from valor.cli import READ_ONLY_COMMANDS, _analysable, build_context, main
from valor.config import load_config
from valor.model import Fact, Source, Status
from valor.report import printed_tables, typed_signs_es
from valor.store import Company, Store


@pytest.fixture
def world(tmp_path):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    chart = load_us_gaap()[0]  # versions of the mapping that reads an ESEF company
    s.upsert_company(Company(company_id=LEI, name="Merlin", ticker="MRL", currency="EUR",
                             accounting_standard="ifrs-full",
                             detail={"source": Source.ESEF_XBRL.value, "chart_version": chart.version,
                                     "mapping_version": load_ifrs(chart)[1].version, "insurance_tags": {}}))
    s.replace_facts(LEI, Source.ESEF_XBRL, facts())
    s.close()
    return {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}, make_pdf(tmp_path / "annual.pdf", PAGES)


def run(env, *argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(list(argv), env=env)
    return code, json.loads(out.getvalue())


def total(pdf, *extra):
    return ["printed-measure", "MRL", "--measure", "total_debt", "--fiscal-year", "2025", "--value",
            "4967543", "--scale", "thousands", "--pdf", str(pdf), "--page", "1", "--quote", TOTAL,
            "--reason", "the financial debt, not the total debt", *extra]


def test_a_figure_typed_with_thousands_separators_is_recorded_and_printed_in_its_table(world):
    env, pdf = world
    argv = total(pdf)
    argv[argv.index("4967543")] = "4,967,543"
    code, out = run(env, *argv)
    assert code == 0, out
    cell = {"entry": out, "value": out["value"], "mark": "P", "reason": None, "checks": []}
    recorded = {"total_debt": {"2025": cell}}
    analysis = {"real_estate": {"mixed": False}, "currency": "EUR", "recorded": recorded}
    assert "4.967.543" in printed_tables(analysis)["printed_measures"]


def test_a_sign_typed_beside_a_figure_with_thousands_separators_is_said():
    entry = {"printed": [{"typed_sign": "-", "figure": "130,000,000", "scale": None}]}
    assert typed_signs_es(entry) == "signo puesto a mano al registrar: −130.000.000"


def test_a_measure_is_recorded_listed_and_removed(world):
    env, pdf = world
    assert "printed_measures" not in run(env, "gaps", "MRL")[1]  # nothing recorded, nothing listed
    code, out = run(env, *total(pdf))
    assert code == 0, out
    assert out["value"] == "4967543000" and out["measure"] == "total_debt"
    assert f"valor printed-measure MRL remove {out['id']}" in out["next"]
    listed = run(env, "gaps", "MRL")[1]["printed_measures"]
    assert [(e["id"], e["removed_at"]) for e in listed] == [(out["id"], None)]
    code, gone = run(env, "printed-measure", "MRL", "remove", str(out["id"]))
    assert code == 0 and gone["removed_at"] and "no longer uses it" in gone["next"]
    assert run(env, "printed-measure", "MRL", "remove", str(out["id"]))[1]["error"] == (
        "printed_measure_not_found")
    assert run(env, *total(pdf))[0] == 0


def test_every_option_reaches_the_engine(world):
    env, pdf = world
    argv = ["printed-measure", "MRL", "--measure", "debt_due_3y", "--fiscal-year", "2025", "--scale",
            "thousands", "--pdf", str(pdf), "--reason", "the calendar", "--currency", "EUR",
            "--later", "28310@3", "--later-quote", "On 4 February the bond was extended to December 2030",
            "--later-page", "5", "--later-until", "2030", "--url", "https://example.com/r.pdf",
            "--published", "2026-02-28"]
    for part in ("94172@3", "16958@3", "11947@3"):
        argv += ["--part", part]
    for quote in [*CALENDAR, "Bond extended after the close 28,310"]:
        argv += ["--quote", quote]
    code, out = run(env, *argv)
    assert code == 0, out
    assert out["value"] == "123077000" and out["later"]["until"] == 2030 and out["document"] == "stored"
    ctx = build_context(load_config(env))
    try:
        assert ctx.store.conn.execute("SELECT filed FROM document").fetchone()[0] == "2026-02-28"
    finally:
        ctx.store.close()
    argv = ["printed-measure", "MRL", "--measure", "nav", "--fiscal-year", "2025", "--value", "8660",
            "--scale", "millions", "--pdf", str(pdf), "--page", "4", "--quote",
            "Net tangible assets of the shareholders 8,660", "--reason", "nta", "--definition", DEFINITION,
            "--definition-page", "5", "--basis", "nta", "--appraiser", "CBRE", "--holders", "parent"]
    code, out = run(env, *argv)
    assert code == 0, out
    assert (out["basis"], out["appraiser"], out["holders"], out["definition_page"]) == (
        "nta", "CBRE", "parent", 5)
    code, out = run(env, "printed-measure", "MRL", "--measure", "jv_result_in_operating_result",
                    "--fiscal-year", "2025", "--effect", "absent", "--pdf", str(pdf), "--page", "5",
                    "--quote", "Joint ventures are shown below the operating result", "--reason", "below")
    assert code == 0 and out["effect"] == "absent" and out["value"] is None


def test_the_company_the_metrics_read_carries_the_entries(world):
    env, pdf = world
    run(env, *total(pdf))
    ctx = build_context(load_config(env))
    try:
        company = _analysable(ctx, "MRL")
    finally:
        ctx.store.close()
    entries = (company.detail or {}).get("printed_measures", {}).get("2025", {})
    assert entries.get("total_debt", {}).get("value") == "4967543000"


@pytest.mark.parametrize("argv", [
    ["printed-measure", "MRL"],
    ["printed-measure", "MRL", "remove", "x"],
    ["printed-measure", "MRL", "remove", "1", "--reason", "r"],
    ["printed-measure", "MRL", "--measure", "total_debt", "--fiscal-year", "2025", "--reason", "r"]])
def test_an_incomplete_command_prints_the_form(world, argv):
    env, _ = world
    code, out = run(env, *argv)
    assert code == 1 and out["error"] == "usage" and "valor printed-measure <company>" in out["message"]


def test_the_errors_are_the_codes_of_the_module(world):
    env, pdf = world
    argv = total(pdf)
    argv[argv.index("--value") + 1] = "967543"
    assert run(env, *argv)[1]["error"] == "printed_measure_figure_not_quoted"
    assert run(env, *total(pdf, "--published", "2026-01-01"))[1]["error"] == "usage"
    assert "printed_measures" not in run(env, "gaps", "MRL")[1]


def test_it_is_not_a_read_command():
    assert "printed-measure" not in READ_ONLY_COMMANDS


def test_a_loss_is_recorded_with_the_flag(world):
    env, pdf = world
    argv = ["printed-measure", "MRL", "--measure", "epra_earnings", "--fiscal-year", "2025", "--value", "406",
            "--scale", "thousands", "--pdf", str(pdf), "--page", "4", "--quote",
            "Change in value of the properties (406)", "--reason", "a loss"]
    assert run(env, *argv)[1]["error"] == "printed_measure_negative"
    code, out = run(env, *argv, "--negative")
    assert code == 0 and out["value"] == "-406000", out
    assert run(env, "printed-measure", "MRL", "remove", str(out["id"]), "--negative")[1]["error"] == "usage"


def test_a_currency_that_is_not_the_reporting_one_reaches_the_engine(world):
    env, pdf = world
    assert run(env, *total(pdf, "--currency", "GBP"))[1].get("error") == "printed_measure_currency"


def test_a_company_in_two_sources_reports_in_the_currency_of_the_primary(world):
    env, pdf = world
    ctx = build_context(load_config(env))
    try:
        company = ctx.store.company(LEI)
        link = {"primary": Source.SEC_XBRL.value, "cross_check": {"company_id": "sec:1"}}
        ctx.store.upsert_company(replace(company, currency="GBP",
                                         detail={**company.detail, "sources": link}))
        ctx.store.upsert_company(Company("sec:1", "Merlin ADR", cik="1", currency="EUR",
                                         detail=company.detail | {"source": Source.SEC_XBRL.value}))
        ctx.store.replace_facts("sec:1", Source.SEC_XBRL, [
            replace(f, company_id="sec:1", source=Source.SEC_XBRL) for f in facts()])
    finally:
        ctx.store.close()
    code, out = run(env, *total(pdf))
    assert code == 0 and out["currency"] == "EUR", out


def test_the_answer_says_which_cross_check_fires(world):
    env, pdf = world
    out = run(env, *total(pdf))[1]
    assert "checks" not in out
    assert run(env, "printed-measure", "MRL", "remove", str(out["id"]))[0] == 0
    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    debt = Fact(LEI, "lt_debt", 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL,
                value=Decimal(6_000_000_000))
    store.replace_facts(LEI, Source.ESEF_XBRL, [*facts(), debt])
    store.close()
    code, out = run(env, *total(pdf))
    assert code == 0, out
    assert out["checks"] == ["total_debt_below_tags"]


def test_the_answer_reads_the_raw_tags_of_the_company(world):
    env, pdf = world
    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    company = store.company(LEI)
    tag = "ifrs-full:GainsLossesOnFairValueAdjustmentInvestmentProperty"
    store.upsert_company(replace(company, detail={**company.detail,
                                                  "real_estate": {"2025": {tag: "-493846000"}}}))
    store.close()
    code, out = run(env, "printed-measure", "MRL", "--measure", "fair_value_change", "--fiscal-year", "2025",
                    "--value", "493846", "--effect", "raises", "--scale", "thousands", "--pdf", str(pdf),
                    "--page", "4", "--quote", "Revaluation of the investment property -493,846",
                    "--reason", "a gain")
    assert code == 0, out
    assert out.get("checks") == ["tag_sign_differs"]


REVALUED = "Revaluation of the investment property -493,846"


def term(pdf, measure, value="493846", effect="raises", quote=REVALUED):
    return ["printed-measure", "MRL", "--measure", measure, "--fiscal-year", "2025", "--value", value,
            "--effect", effect, "--scale", "thousands", "--pdf", str(pdf), "--page", "4", "--quote", quote,
            "--reason", "a term of the FFO"]


def test_one_line_of_the_report_under_two_terms_of_the_ffo_is_warned_and_recorded(world):
    env, pdf = world
    assert "warnings" not in run(env, *term(pdf, "fair_value_change"))[1]
    other = run(env, *term(pdf, "impairments", "406", "lowers", "Change in value of the properties (406)"))[1]
    assert "warnings" not in other, other  # another amount of the same page
    code, out = run(env, *term(pdf, "jv_adjustments"))
    assert code == 0, out
    said, = out["warnings"]
    assert "`fair_value_change`" in said and "page 4" in said and "counts once" in said
    assert "if it is the same line, remove the one that is over" in said


def test_a_part_of_minorities_the_accounts_do_not_show_is_warned_and_recorded(world):
    env, pdf = world
    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    balance = [Fact(LEI, line, 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(8_000))
               for line in ("total_equity", "equity_attrib")]
    store.replace_facts(LEI, Source.ESEF_XBRL, [*facts(), *balance])
    store.close()
    code, out = run(env, *term(pdf, "minority_adjustments"))
    assert code == 0, out
    said, = out["warnings"]
    assert "no minorities in 2025" in said and "--effect absent" in said
    assert run(env, "printed-measure", "MRL", "remove", str(out["id"]))[0] == 0
    nothing = ["printed-measure", "MRL", "--measure", "minority_adjustments", "--fiscal-year", "2025",
               "--effect", "absent", "--pdf", str(pdf), "--page", "4", "--quote",
               "Change in value of the properties (406)", "--reason", "none"]
    code, out = run(env, *nothing)
    assert code == 0 and "warnings" not in out, out


def test_no_advice_of_absent_where_the_profit_shows_minorities_the_close_does_not(world):
    env, pdf = world
    balance = [Fact(LEI, line, 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(value))
               for line, value in (("total_equity", 8_000), ("equity_attrib", 8_000), ("net_profit", 900_000),
                                   ("net_profit_attrib", 800_000))]
    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    store.replace_facts(LEI, Source.ESEF_XBRL, [*facts(), *balance])
    store.close()
    code, out = run(env, *term(pdf, "minority_adjustments"))
    assert code == 0 and "warnings" not in out, out


def test_the_same_amount_on_two_pages_is_two_lines_and_not_warned(world, tmp_path):
    env, _ = world
    again = page("Alternative measures", ("Impairment of the holdings of the year", "-493,846"))
    pdf = make_pdf(tmp_path / "twice.pdf", [*PAGES, again])
    assert run(env, *term(pdf, "fair_value_change"))[0] == 0
    elsewhere = term(pdf, "impairments", effect="lowers",
                     quote="Impairment of the holdings of the year -493,846")
    elsewhere[elsewhere.index("--page") + 1] = str(len(PAGES) + 1)
    code, out = run(env, *elsewhere)
    assert code == 0 and "warnings" not in out, out
