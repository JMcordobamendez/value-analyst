import hashlib
from types import SimpleNamespace

from test_identity_table import _grid_facts
from test_keyfigures import analysis as key_analysis
from test_keyfigures import cell as key_cell
from test_references import cell as ref_cell
from test_references import stubs as ref_stubs
from test_report import (
    analysis_stub,
    cell,
    compare_stub,
    latest_stub,
    market_world,
    metrics_stub,
    summary_stub,
)
from test_report_rows import simple_world

from valor import keyfigures as kf
from valor.keyfigures import OWN_CASH_ONLY, WHOLE_CASH, key_rows
from valor.references import CURRENT, build_references
from valor.report import (
    CLIENT_FUNDS_NOTE,
    METRIC_GROUPS,
    OWN_CASH_HINT,
    client_funds_notes,
    compare_tables,
    identity_tables,
    latest_market_tables,
    market_table,
    metrics_tables,
    summary_figures,
    unknowns_tables,
    with_basis,
)

FUNDS = {"2023": cell(-5)}
ENTRY = {"id": 3, "amount": "678000000", "printed": "678", "scale": "millions",
         "pdf_sha256": "ab" * 32, "pdf_page": 87, "exceeds_liquid": False}
SOURCE_LINE = ("Caja propia: 678,0 M USD, cifra del ejercicio 2023 del informe anual (PDF, p. 87; "
               "registro 3 de `valor own-cash`, juicio J)")


def labels(text: str) -> list[str]:
    """The first column of a table, without its header."""
    rows = [line[2:].split(" | ")[0] for line in text.splitlines()
            if line.startswith("| ") and not line.startswith("| ---")]
    return rows[1:]


def with_funds(analysis):
    analysis["series"].setdefault("solidity", {})["client_float"] = FUNDS
    return analysis


def own_block(*, exceeds=False, engine=True):
    def at(value, years=None):
        out = cell(value, "P½J")
        out["notes"] = ["own_cash"]
        out["detail"] = {"balance_sheet_date": "2025-12-31", "lag_months": "9.7"}
        if years is not None:
            out["detail"]["years_used"] = years
        return out

    gap = cell(None, reason="insufficient_history:eps_cagr10")
    return {"fiscal_year": 2023, "entry": {**ENTRY, "exceeds_liquid": exceeds}, "cash": at(678_000_000),
            "ev": {"adjusted": at(900_000_000), "conservative": at(910_000_000)},
            "ratios": {"ev_ebit": at("8.5")},
            "yields": {
                "fcf_yield_adjusted_own_cash_last5": at("0.09", [2021, 2022, 2023]) if engine else gap,
                "fcf_yield_conservative_own_cash_last5": at("0.08", [2021, 2022, 2023]) if engine else gap,
                "fcf_simple_yield_adjusted_own_cash_last5": at("0.097", [2022, 2023]),
                "fcf_simple_yield_conservative_own_cash_last5": at("0.082", [2022, 2023])}}


# sha256 of the tables of a company without client funds, as printed before own cash led (the two summaries
# written again when their marks moved from the cells to the closing line)
NO_FUNDS_SHA256 = {
    "summary": "db6a41992bb428a3c963768a4980a36426dd392d8f78cce8363427af85ebc161",
    "summary_market": "63c12981f3f6b9bf1a80256832bbb21d8858d3e727871e4f8e28eb4dcdf1b293",
    "market": "302174a0079621f5d7bde41b1ceeed463c4638b862d634e492556365b403f6c2",
    "solidity": "2c7c3303152db7a5e126bdc5f42c5187fbf4ed2922d892aef57ba888ea913182"}


def test_a_company_without_client_funds_prints_the_same_bytes_as_before():
    tables = {"summary": summary_figures(analysis_stub()), "summary_market": summary_figures(market_world()),
              "market": market_table(simple_world(adjusted=True, conservative=True)),
              "solidity": metrics_tables(metrics_stub())["metrics_solidity"]}
    assert {name: hashlib.sha256(text.encode()).hexdigest()
            for name, text in tables.items()} == NO_FUNDS_SHA256


def test_a_company_without_client_funds_keeps_every_label_of_today():
    assert all(WHOLE_CASH not in label and OWN_CASH_ONLY not in label
               for label in labels(market_table(market_world())))
    today = [label for _, label, _ in METRIC_GROUPS["metrics_solidity"][2]]
    assert labels(metrics_tables(metrics_stub())["metrics_solidity"]) == today
    assert WHOLE_CASH not in summary_figures(analysis_stub())
    tables = latest_market_tables(latest_stub(), market_world())
    assert all(WHOLE_CASH not in text for text in tables.values())


def test_with_client_funds_every_ev_row_and_every_multiple_or_yield_over_it_says_the_whole_cash():
    for label in labels(market_table(with_funds(market_world()))):
        over_an_ev = "VE" in label or label.startswith("Rentabilidad")
        assert label.endswith(WHOLE_CASH) == over_an_ev, label


def test_the_own_cash_rows_sit_right_above_their_twins_and_the_source_line_names_the_record():
    analysis = with_funds(market_world())
    analysis["market"]["own_cash"] = own_block()
    text = market_table(analysis)
    rows = labels(text)
    for twin, own in (("VE ajustado (M)", "VE ajustado (M)"), ("VE conservador (M)", "VE conservador (M)"),
                      ("VE / EBIT (2023)", "VE / EBIT (2023)"),
                      ("Rentabilidad FCF de caja sobre VE ajustado (4 años)",
                       "Rentabilidad FCF de caja sobre VE ajustado (3 años)"),
                      ("Rentabilidad FCF de caja sobre VE conservador (1 año)",
                       "Rentabilidad FCF de caja sobre VE conservador (3 años)")):
        assert own + OWN_CASH_ONLY in rows and twin + WHOLE_CASH in rows, own
        assert rows.index(own + OWN_CASH_ONLY) + 1 == rows.index(twin + WHOLE_CASH), own
    assert f"\n- {SOURCE_LINE}\n" in text
    assert "supera la caja" not in text and OWN_CASH_HINT not in text


def test_a_figure_above_the_balance_cash_says_so_in_the_source_line():
    analysis = with_funds(market_world())
    analysis["market"]["own_cash"] = own_block(exceeds=True)
    assert (SOURCE_LINE + "; la cifra supera la caja que muestra el balance y se aceptó con la cita "
            "del informe") in market_table(analysis)


def test_a_company_with_client_funds_and_no_own_cash_keeps_today_s_note_and_adds_the_hint():
    text = market_table(with_funds(market_world()))
    assert "\n- Deuda neta y VE: los fondos de clientes restringidos quedan fuera de la caja" in text
    assert f"\n- {OWN_CASH_HINT}" in text
    assert OWN_CASH_HINT == ("Si el informe anual de la empresa separa su caja propia de la de sus clientes, "
                             "la orden `valor own-cash` la registra: con la del último ejercicio, la primera "
                             "página usa solo la caja propia, y las tablas enseñan las dos bases («toda la "
                             "caja» y «solo caja propia»)")
    assert OWN_CASH_HINT not in market_table(market_world())  # no client funds: nothing to add


def test_a_simple_own_yield_shows_only_when_the_own_yield_of_the_engine_has_no_value():
    full = with_funds(market_world())
    full["market"]["own_cash"] = own_block()
    assert not [label for label in labels(market_table(full)) if "FCF simple" in label]
    short = with_funds(market_world())
    short["market"]["own_cash"] = own_block(engine=False)
    text = market_table(short)
    assert "Rentabilidad FCF de caja sobre VE ajustado (5 años) (solo caja propia)" in labels(text)  # a dash
    assert "Rentabilidad FCF simple sobre VE ajustado (2 años) (solo caja propia)" in labels(text)
    assert "Rentabilidad FCF simple sobre VE conservador (2 años) (solo caja propia)" in labels(text)
    assert kf.CFO_CLIENT_FUNDS_NOTE in text and kf.SIMPLE_FCF_NOTE.split("{why}")[0] in text


def test_the_own_cash_twins_of_the_solidity_rows_need_the_series_of_the_analysis():
    analysis = {"series": {"solidity": {"client_float": FUNDS}}}
    rows = METRIC_GROUPS["metrics_solidity"][2]
    assert not [key for key, _, _ in with_basis(analysis, "solidity", rows) if key.endswith("own_cash")]
    analysis["series"]["solidity"]["net_debt_own_cash"] = {}
    twins = [key for key, _, _ in with_basis(analysis, "solidity", rows) if key.endswith("own_cash")]
    assert twins == ["net_debt_own_cash"]  # the other twin has no series: no row


def says_its_basis(label):
    over_the_cash = "VE" in label or label.startswith(("Rentabilidad", "Rango"))
    return not over_the_cash or label.endswith((WHOLE_CASH, OWN_CASH_ONLY))


def test_with_an_own_cash_the_whole_cash_is_named_even_if_no_client_funds_line_is_read():
    analysis = market_world()  # the funds sit on restricted cash: there is no float series
    analysis["market"]["own_cash"] = own_block()
    assert kf.has_client_funds(analysis)  # the own cash says so
    names = labels(market_table(analysis))
    assert [name for name in names if not says_its_basis(name)] == []
    assert "VE ajustado (M)" + WHOLE_CASH in names and "VE / EBIT (2023)" + WHOLE_CASH in names
    unknown = cell(None, reason="insufficient_history:eps_cagr10")
    analysis["market"]["ev"]["adjusted"] = unknown
    assert "VE ajustado (toda la caja)" in all_unknowns(analysis)  # the list reads the row under its label
    summary = summary_world()
    del summary["series"]["solidity"]["client_float"]
    assert key_rows(summary)[1].label == "ROIC medio (5 años) (toda la caja)"


def test_the_solidity_rows_say_the_whole_cash_when_there_is_an_own_cash_series_of_any_year():
    rows = METRIC_GROUPS["metrics_solidity"][2]
    earlier = {"series": {"solidity": {"net_debt_own_cash": {"2021": cell(-1, "P½J"), "2023": cell(None)}}}}
    names = [label for _, label, _ in with_basis(earlier, "solidity", rows)]
    for label in ("Liquidez", "Deuda financiera neta", "Deuda neta / EBIT"):
        assert label + WHOLE_CASH in names and label not in names, label
    assert not [label for _, label, _ in with_basis({"series": {}}, "solidity", rows)
                if label.endswith(WHOLE_CASH)]


def test_an_own_cash_has_its_source_in_the_tables_even_if_no_client_funds_line_is_read():
    analysis = market_world()
    analysis["market"]["own_cash"] = own_block()
    assert kf.has_client_funds(analysis)  # the own cash says so
    text = market_table(analysis)
    assert "\n- Deuda neta y VE: los fondos de clientes" in text and f"\n- {SOURCE_LINE}" in text
    assert OWN_CASH_HINT not in text
    earlier = {"series": {"solidity": {"net_debt_own_cash": {"2021": cell(-1, "P½J")}}}}
    assert client_funds_notes(earlier) == [CLIENT_FUNDS_NOTE]  # the caveat explains the two bases
    assert client_funds_notes({"series": {}}) == []


def solidity_stub(*, own):
    stub = metrics_stub()
    stub["series"]["solidity"]["client_float"] = FUNDS
    if own:
        stub["series"]["solidity"]["net_debt_own_cash"] = {"2023": cell(-678_000_000, "P½J")}
        stub["series"]["solidity"]["net_debt_own_cash_ebit"] = {"2023": cell("-2.3", "P½J")}
    return stub


def test_the_solidity_table_says_the_basis_and_adds_the_own_cash_twins_only_when_they_exist():
    rows = labels(metrics_tables(solidity_stub(own=True))["metrics_solidity"])
    assert rows == [
        "Deuda financiera", "Liquidez (toda la caja)", "Deuda financiera neta (solo caja propia)",
        "Deuda financiera neta (toda la caja)", "Arrendamientos", "Deuda neta / EBIT (solo caja propia)",
        "Deuda neta / EBIT (toda la caja)", "(Deuda neta + arrendamientos) / EBIT (toda la caja)",
        "Cobertura de intereses", "Ratio corriente", "Fondo de comercio / patrimonio",
        "Fondo de comercio / activos", "Float neto (fondos de clientes − obligaciones)"]
    without = labels(metrics_tables(solidity_stub(own=False))["metrics_solidity"])
    assert not [label for label in without if OWN_CASH_ONLY in label]
    assert "Deuda neta / EBIT (toda la caja)" in without


def summary_world():
    stub = summary_stub()
    stub["series"]["solidity"]["client_float"] = FUNDS
    stub["series"]["solidity"]["net_debt_own_cash_ebit"] = {"2023": cell("-2.3", "P½J")}
    gap = cell(None, reason="insufficient_history:eps_cagr10")
    stub["market"]["own_cash"] = {"fiscal_year": 2023, "entry": dict(ENTRY), "yields": {
        "fcf_normalised_yield_adjusted_own_cash": cell("0.09", "P½J") | {
            "detail": {"fiscal_year": 2023, "years_used": [2023]}},
        "fcf_normalised_yield_conservative_own_cash": gap}}
    return stub


def test_the_summary_with_an_own_cash_keeps_eight_rows_on_that_basis():
    text = summary_figures(summary_world())
    assert labels(text) == [
        "ROCE medio (5 años)", "ROIC medio (5 años) (toda la caja)",
        "Rentabilidad FCF normalizado sobre VE ajustado (2023) (solo caja propia)",
        "Rentabilidad FCF normalizado sobre VE conservador (2023) (solo caja propia)",
        "Deuda financiera neta / EBIT (solo caja propia)",
        "Cobertura de intereses", "Ventas, CAGR 10 años", "BPA diluido, CAGR 10 años"]
    assert f"\n- {kf.OWN_CASH_HEADLINE_NOTE}\n- {SOURCE_LINE}\n" in text
    assert "\n- Deuda neta y VE:" not in text and OWN_CASH_HINT not in text
    assert kf.OWN_CASH_HEADLINE_NOTE == (
        "Las rentabilidades sobre el VE y la deuda neta usan solo la caja propia; con toda la caja, que "
        "incluye dinero ligado a los vales o fondos de clientes, están en la sección 4")
    plain = summary_world()
    del plain["market"]["own_cash"]
    assert len(labels(summary_figures(plain))) == 8
    assert kf.OWN_CASH_HEADLINE_NOTE not in summary_figures(plain)
    assert "\n- Deuda neta y VE:" in summary_figures(plain)


def test_an_own_cash_row_without_a_figure_is_a_dash_and_not_the_whole_cash_one():
    analysis = summary_world()
    analysis["market"]["own_cash"]["yields"] = {}
    del analysis["series"]["solidity"]["net_debt_own_cash_ebit"]
    rows = key_rows(analysis)
    assert [row.label.endswith(OWN_CASH_ONLY) for row in rows[2:5]] == [True, True, True]
    assert all(row.cell is None and row.footnotes for row in rows[2:5])
    assert len(rows) == 8


def test_an_own_yield_falls_through_to_the_simple_one_of_the_year_with_the_cash_flow_note():
    analysis = key_analysis()
    analysis["series"]["solidity"]["client_float"] = {"2023": key_cell("-5")}
    analysis["series"]["solidity"]["net_debt_own_cash_ebit"] = {"2023": key_cell("-2.3", "P½J")}
    gap = key_cell(None, reason="insufficient_history:eps_cagr10")
    analysis["market"]["own_cash"] = {"fiscal_year": 2023, "entry": dict(ENTRY), "yields": {
        "fcf_normalised_yield_adjusted_own_cash": gap,
        "fcf_normalised_total_capex_yield_adjusted_own_cash": gap,
        "fcf_simple_yield_adjusted_own_cash_year": key_cell("0.097", "P½J") | {
            "detail": {"fiscal_year": 2023, "years_used": [2023]}},
        "fcf_normalised_yield_conservative_own_cash": key_cell("0.08", "P½J")}}
    rows = key_rows(analysis)
    assert len(rows) == 8
    own = rows[2]
    assert own.label == "Rentabilidad FCF simple sobre VE ajustado (2023) (solo caja propia)"
    assert kf.CFO_CLIENT_FUNDS_NOTE in [text for text, _ in own.footnotes]
    assert [r.label for r in key_rows(key_analysis())] == [
        "ROCE medio (5 años)", "ROIC medio (5 años)", "Rentabilidad FCF normalizado sobre VE ajustado (2023)",
        "Rentabilidad FCF normalizado sobre VE conservador (2023)", "Deuda financiera neta / EBIT",
        "Cobertura de intereses", "Ventas, CAGR 10 años", "BPA diluido, CAGR 10 años"]


def test_the_latest_tables_carry_the_whole_cash_label_only_with_client_funds():
    tables = latest_market_tables(latest_stub(), with_funds(market_world()))
    assert labels(tables["latest_balance"]) == [
        "Deuda financiera", "Liquidez (toda la caja)", "Deuda financiera neta (toda la caja)",
        "Ratio corriente", "Activo total"]
    market = labels(tables["latest_market"])
    assert [label for label in market if label.endswith(WHOLE_CASH)] == [
        "VE ajustado, balance intermedio (M) (toda la caja)", "VE / EBIT (últimos doce meses) (toda la caja)",
        "VE con arrendamientos, balance intermedio (M) (toda la caja)",
        "Rentabilidad FCF antes de la separación sobre VE con arrendamientos (últimos doce meses) "
        "(toda la caja)"]
    assert "PER (últimos doce meses)" in market and "Capitalización (M)" in market


def ficha(monkeypatch, own, **lines):
    import valor.cli as cli
    from valor.store import Company

    facts = _grid_facts(**(lines or {"cash": "5000000", "client_funds_assets": "1000000"}))
    monkeypatch.setattr(cli, "_facts", lambda ctx, company: facts)
    company = Company(company_id="esef:1", name="X", currency="EUR",
                      detail={"own_cash": own} if own else None)
    identity = cli._identity(None, company, [2024, 2025])
    return identity, identity_tables(identity)["identity"]


def test_the_ficha_ignores_an_own_cash_record_of_a_company_without_client_funds(monkeypatch):
    identity, text = ficha(monkeypatch, {"2025": {**ENTRY, "amount": "500000"}}, cash="5000000")
    assert "own_cash" not in identity and "client_funds" not in identity
    assert "Caja propia registrada" not in text


def test_the_ficha_adds_the_own_cash_and_its_source_to_the_row_of_the_cash_the_ev_subtracts(monkeypatch):
    identity, text = ficha(monkeypatch, {"2025": {**ENTRY, "amount": "500000"}})
    assert identity["own_cash"] == {"year": 2025, "id": 3, "amount": "500000", "pdf_page": 87}
    row = next(r for r in text.splitlines() if r.startswith("| Restado del VE como caja"))
    assert row.endswith(". Caja propia registrada: 0,5 M EUR (informe anual, PDF p. 87; registro 3 de "
                        "`valor own-cash`, juicio J) |")
    _, without = ficha(monkeypatch, None)
    assert "Caja propia registrada" not in without
    other_year = ficha(monkeypatch, {"2024": {**ENTRY, "amount": "500000"}})[1]
    assert "Caja propia registrada" not in other_year  # the Ficha is of the latest year


def test_the_comparison_names_the_companies_with_client_funds_and_keeps_its_labels():
    stub = compare_stub()
    stub["companies"][0]["client_funds"] = True
    stub["companies"][1]["client_funds"] = False
    text = compare_tables(stub)["compare"]
    assert ("\n- Con fondos de clientes: AAA; su caja incluye dinero de clientes, y la deuda neta, el VE "
            "y el ROIC de esta tabla se calculan con toda ella (el ROIC de un solo año da saltos con ese "
            "dinero)\n") in text
    assert WHOLE_CASH not in text and OWN_CASH_ONLY not in text
    assert "Con fondos de clientes" not in compare_tables(compare_stub())["compare"]


def test_the_header_of_the_comparison_says_whether_the_company_has_client_funds():
    from valor.compare import header
    from valor.store import Company

    entry = SimpleNamespace(company=Company("esef:1", "X", currency="EUR"), quote=None, facts=[])
    analysis = {"latest_balance": {"fiscal_year": 2023, "period_end": "2023-12-31"},
                "history": {"first_year": 2020, "years_with_data": 4},
                "series": {"solidity": {"client_float": {"2023": cell(-5)}}}}
    assert header(entry, analysis)["client_funds"] is True
    analysis["series"]["solidity"]["client_float"] = {
        "2023": cell(None, reason="missing_input:client_funds_assets@2023")}
    assert header(entry, analysis)["client_funds"] is False


def test_the_second_basis_is_quotable_by_its_own_ids():
    analysis, accounts, graham, latest = ref_stubs()
    analysis["series"]["solidity"]["client_float"] = {"2022": ref_cell("-5"), "2023": ref_cell("-5")}
    analysis["series"]["solidity"]["net_debt_own_cash"] = {
        "2022": ref_cell(None, reason="own_cash_not_recorded"), "2023": ref_cell("-678000000", "P½J")}
    analysis["market"]["own_cash"] = {
        "fiscal_year": 2023, "entry": dict(ENTRY), "cash": ref_cell("678000000", "P½J"),
        "ev": {"adjusted": ref_cell("900000000", "P½J"), "conservative": ref_cell("910000000", "P½J")},
        "ratios": {"ev_ebit": ref_cell("8.5", "P½J")},
        "yields": {"fcf_yield_adjusted_own_cash_last5": ref_cell("0.09", "P½J")}}
    refs = build_references(analysis, accounts, graham, latest)
    assert refs["metric.net_debt"]["label"] == "Deuda financiera neta (toda la caja)"
    assert refs["metric.net_debt_own_cash"]["label"] == "Deuda financiera neta (solo caja propia)"
    assert {"market.own_cash", "market.ev_adjusted_own_cash", "market.ev_conservative_own_cash",
            "market.ev_ebit_own_cash", "market.fcf_yield_adjusted_own_cash_last5"} <= set(refs)
    assert refs["market.own_cash"]["values"][CURRENT]["text"] == "678,0 M USD P½J"
    plain, accounts, graham, latest = ref_stubs()
    assert not [i for i in build_references(plain, accounts, graham, latest) if "own_cash" in i]


def test_the_unknowns_table_lists_the_own_cash_judgement_under_the_label_of_its_row():
    analysis = with_funds(market_world())
    analysis["market"]["own_cash"] = own_block()
    text = unknowns_tables(analysis, {"lines": []})["unknowns"]
    assert "VE ajustado (solo caja propia)" in text
    assert "caja propia leída de la página citada del informe y registrada a mano" in text


def test_the_unknowns_table_reads_the_simple_own_cash_yields_under_the_label_of_their_row():
    analysis = with_funds(market_world())
    analysis["market"]["own_cash"] = own_block(engine=False)  # the engine yields are gaps: simple ones show
    text = unknowns_tables(analysis, {"lines": []})["unknowns"]  # _yield_label knows the own-cash keys
    assert "Rentabilidad FCF simple sobre VE ajustado (2 años) (solo caja propia)" in text
    assert "Rentabilidad FCF simple sobre VE conservador (2 años) (solo caja propia)" in text
    full = with_funds(market_world())
    full["market"]["own_cash"] = own_block()  # the engine yields have a value: no simple one is read
    assert "FCF simple" not in unknowns_tables(full, {"lines": []})["unknowns"]


def test_the_unknowns_table_leaves_out_a_year_with_no_own_cash_recorded():
    analysis = with_funds(market_world())
    recorded = cell(-678_000_000, "P½J")
    recorded["notes"] = ["own_cash"]
    analysis["series"]["solidity"]["net_debt_own_cash"] = {
        "2022": cell(None, reason="own_cash_not_recorded"), "2023": recorded}
    text = unknowns_tables(analysis, {"lines": []}).get("unknowns", "")
    assert "own_cash_not_recorded" not in text and "no se ha registrado la caja propia" not in text
    # the twin row IS read: the year with a record shows its judgement under the label of its row
    assert "Deuda financiera neta (solo caja propia)" in text
    assert "caja propia leída de la página citada del informe y registrada a mano" in text


def all_unknowns(analysis, latest=None):
    return "\n".join(unknowns_tables(analysis, {"lines": []}, None, latest).values())


def test_the_unknowns_table_says_the_basis_in_the_labels_of_the_market_and_solidity_rows():
    gap = cell(None, reason="insufficient_history:eps_cagr10")
    analysis = with_funds(market_world())
    analysis["market"]["ev"]["adjusted"] = gap
    analysis["market"]["ratios"]["ev_ebit"] = gap
    analysis["market"]["yields"]["fcf_yield_adjusted_last5"] = gap
    analysis["series"]["solidity"]["liquid"] = {"2023": gap}
    analysis["series"]["solidity"]["net_debt_own_cash"] = {"2023": gap}
    analysis["market"]["own_cash"] = own_block()
    analysis["market"]["own_cash"]["ratios"]["ev_ebit"] = gap
    text = all_unknowns(analysis)
    for label in ("VE ajustado (toda la caja)", "VE / EBIT (toda la caja)", "Liquidez (toda la caja)",
                  "Rentabilidad FCF de caja sobre VE ajustado (5 años) (toda la caja)",
                  "Deuda financiera neta (solo caja propia)", "VE / EBIT (solo caja propia)"):
        assert label in text, label


def test_the_unknowns_table_says_the_basis_in_the_labels_of_the_latest_rows():
    gap = cell(None, reason="insufficient_history:eps_cagr10")
    latest = latest_stub()
    latest["balance_sheet"]["liquid"] = gap
    latest["market"]["adjusted_ev"] = gap
    text = all_unknowns(with_funds(market_world()), latest)
    assert "Balance intermedio: Liquidez (toda la caja)" in text
    assert "Últimos doce meses: VE ajustado, balance intermedio (M) (toda la caja)" in text
    plain = all_unknowns(market_world(), latest)
    assert "Balance intermedio: Liquidez" in plain and "toda la caja" not in plain


def test_a_record_for_another_year_than_the_latest_gives_neither_the_hint_nor_the_source_line():
    analysis = with_funds(market_world())
    analysis["series"]["solidity"]["net_debt_own_cash"] = {"2022": cell(-678_000_000, "P½J")}
    text = market_table(analysis)
    assert "\n- Deuda neta y VE:" in text
    assert OWN_CASH_HINT not in text and "Caja propia:" not in text


def test_the_solidity_table_carries_the_source_line_or_the_hint_in_its_notes():
    with_record = solidity_stub(own=True)
    with_record["market"] = {"own_cash": own_block()}
    assert f"\n- {SOURCE_LINE}\n" in metrics_tables(with_record)["metrics_solidity"]
    assert f"\n- {OWN_CASH_HINT}" in metrics_tables(solidity_stub(own=False))["metrics_solidity"]


def test_the_comparison_names_every_company_with_client_funds_separated_by_commas():
    stub = compare_stub()
    stub["companies"][0]["client_funds"] = stub["companies"][1]["client_funds"] = True
    assert ("\n- Con fondos de clientes: AAA, BBB; su caja incluye dinero de clientes, y la deuda neta, "
            "el VE y el ROIC de esta tabla se calculan con toda ella (el ROIC de un solo año da saltos "
            "con ese dinero)\n") in compare_tables(stub)["compare"]


def test_the_funds_line_has_no_doubled_stop_when_a_name_ends_with_one():
    stub = compare_stub()
    stub["companies"][0]["name"] = "PLUXEE N.V."
    stub["companies"][0]["client_funds"] = True
    text = compare_tables(stub)["compare"]
    assert ("\n- Con fondos de clientes: PLUXEE N.V.; su caja incluye dinero de clientes, y la deuda neta, "
            "el VE y el ROIC de esta tabla se calculan con toda ella (el ROIC de un solo año da saltos "
            "con ese dinero)\n") in text
    assert ".." not in text.split("Con fondos de clientes")[1].split("\n")[0]


def test_a_company_without_client_funds_keeps_the_footnote_numbers_and_rows_of_the_market_table():
    # the simple yields take their footnotes first, and their rows come last: what the table printed before
    # the basis was said in the labels (pinned from the code of that commit, not worked out by hand)
    text = market_table(simple_world(adjusted=True, conservative=True))
    lines = text.splitlines()
    assert "| Rentabilidad FCF de caja sobre VE ajustado (5 años) | — [3] |" in lines
    assert "| Rentabilidad FCF de caja sobre VE conservador (5 años) | — [3] |" in lines
    assert "| Rentabilidad FCF simple sobre VE ajustado (2 años) | 5,0 % QJ [1] |" in lines
    assert "| Rentabilidad FCF simple sobre VE conservador (1 año) | 4,0 % Q [2] |" in lines
    assert [line[:5] for line in lines if line.startswith("- [")] == ["- [1]", "- [2]", "- [3]", "- [4]"]
    assert "[1] FCF simple = caja" in text and "[2] FCF simple antes de arrendamientos" in text
    assert [line for line in lines if line.startswith("| Rentabilidad")][-2:] == [
        "| Rentabilidad FCF simple sobre VE ajustado (2 años) | 5,0 % QJ [1] |",
        "| Rentabilidad FCF simple sobre VE conservador (1 año) | 4,0 % Q [2] |"]
