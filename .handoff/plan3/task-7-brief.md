### Task 7: El balance intermedio y los ratios LTM en el informe (`latest_balance`, `latest_market`)

Carry-over 6 (m5 y m7 de la revisión final). Hoy `valor latest` calcula el balance intermedio (deuda, liquidez, deuda neta, ratio corriente, activo total) y los ratios sobre los últimos doce meses (`per_cap_ltm`, `adjusted_ev`, `ev_ebit_ltm`, `ev_with_leases`, `fcf_yield_ltm`), pero `report-tables` solo pinta trimestre, acumulado y LTM de flujos: los ratios LTM y la rentabilidad FCF sobre el LTM, que la spec pide (líneas 555-556), no llegan a ninguna tabla y por tanto no pueden entrar en una nota. La **cobertura de intereses** ya se pinta (en `metrics_solidity` y en `summary_figures`); el motor no calcula una cobertura LTM, y la spec tampoco la pide. Lo que falta es fijarla con una prueba, para que nadie la quite sin que salte algo.

Decisiones fuera de la spec:

1. **Dos tablas nuevas, `latest_balance` y `latest_market`,** a continuación de `latest_ltm` en `TABLE_ORDER`. Aparecen solo cuando hay informe intermedio (como las otras `latest_*`). `latest_market` es la variante LTM de `market`: lleva el precio y la fecha de la cotización (la misma cotización, tomada de `analysis["market"]`), el desfase del balance y el aviso de datos pendientes.
2. **Si el balance intermedio no existe** (`balance_sheet` trae solo `{date, reason}`), la tabla sale con todas las filas en `—` y una sola nota con el motivo, en lugar de desaparecer: un hueco se dice, no se esconde.
3. **El aviso de `per_share_guard` no se repite** en `latest_market`: lo que rechaza es el PER de los informes, y el PER LTM se construye sobre la capitalización.
4. **No se añade a esta tarea la explicación de las notas de juicio** (`floor_binds`, `left_out:YYYY`, `basis_break:...`...) bajo un ✓J: cambiaría los bytes de todas las tablas ya fijadas y el criterio de qué se explica pertenece a «Lo que no sé» (Plan 4). Queda en «Lo que este plan deja fuera».
5. **Las dos filas de VE de `latest_market` dicen de qué balance son.** Se llaman «VE ajustado, balance intermedio (M)» y «VE con arrendamientos, balance intermedio (M)»: `market` imprime filas con los nombres «VE ajustado (M)» y «VE con arrendamientos (M)» y cifras distintas (la de `market` usa el último balance anual; la de `latest_market`, el intermedio), y la spec pide las dos variantes «both labelled». Que se llamen distinto evita que una cifra de una tabla se tome por la de la otra.

**Files:**
- Modify: `src/valor/report.py`, `tests/test_report.py`, `tests/test_report_golden.py`, `tests/test_golden_peers.py`, `tests/test_golden_latest.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `latest()["balance_sheet"]` (`{date, financial_debt, liquid, net_debt, current_ratio, total_assets}` o `{date, reason}`), `latest()["market"]` (`shares`, `market_cap`, `per_cap_ltm`, `adjusted_ev`, `ev_ebit_ltm`, `ev_with_leases`, `fcf_yield_ltm`), `_price_line`, `_balance_lines`, `table`, `figure`.
- Produces: `report.latest_balance_table(latest) -> str`, `report.latest_market_table(latest, analysis) -> str`, `report.latest_market_tables(latest, analysis) -> dict[str, str]` (vacío sin informe intermedio), `BALANCE_ROWS`, `LATEST_MARKET_ROWS`, y los nombres `latest_balance` y `latest_market` en `TABLE_ORDER` y en `report_tables`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_report.py`, sustituye:

```python
    graham_table,
    latest_tables,
```

por:

```python
    graham_table,
    latest_market_tables,
    latest_tables,
```

En `tests/test_report.py`, sustituye:

```python
def latest_stub(ytd=True):
```

por:

```python
def interim_cell(value, mark="QJ"):
    out = cell(value, mark)
    out["detail"] = {"balance_sheet_date": "2026-06-27", "lag_months": "3.8"}
    return out


def latest_stub(ytd=True):
```

En `tests/test_report.py`, sustituye:

```python
    return {"available": True, "currency": "USD",
            "report": {"form": "10-Q", "filing_fp": "Q3", "filed": "2022-08-01"},
            "quarter": block, "year_to_date": block if ytd else None,
            "ltm": {"period": {"start": "2021-10-01", "end": "2022-09-30"},
                    "lines": {k: cell(440_000_000) for k in keys}}}
```

por:

```python
    return {"available": True, "currency": "USD", "xbrl_lag": None,
            "report": {"form": "10-Q", "filing_fp": "Q3", "filed": "2022-08-01"},
            "quarter": block, "year_to_date": block if ytd else None,
            "ltm": {"period": {"start": "2021-10-01", "end": "2022-09-30"},
                    "lines": {k: cell(440_000_000) for k in keys}},
            "balance_sheet": {"date": "2026-06-27", "financial_debt": cell(80_000_000),
                              "liquid": cell(50_000_000), "net_debt": cell(30_000_000),
                              "current_ratio": cell("1.4"), "total_assets": cell(900_000_000)},
            "market": {"per_share_guard": None, "shares": cell(100_000_000, "✓"),
                       "market_cap": cell(1_000_000_000, "Q"), "per_cap_ltm": cell("12.5", "Q"),
                       "adjusted_ev": interim_cell(1_030_000_000),
                       "ev_ebit_ltm": interim_cell("9.5"),
                       "ev_with_leases": interim_cell(1_060_000_000),
                       "fcf_yield_ltm": interim_cell("0.05")}}
```

En `tests/test_report.py`, añade al final:

```python
BALANCE_PIN = "\n".join([
    "<!-- valor-table:latest_balance -->",
    "**Balance intermedio del 2026-06-27 (millones de USD; cifras intermedias no auditadas)**",
    "",
    "| Línea | Valor |",
    "|---|---:|",
    "| Deuda financiera | 80,0 ✓ |",
    "| Liquidez | 50,0 ✓ |",
    "| Deuda financiera neta | 30,0 ✓ |",
    "| Ratio corriente | 1,4x ✓ |",
    "| Activo total | 900,0 ✓ |",
    "<!-- /valor-table:latest_balance -->"])
LTM_MARKET_PIN = "\n".join([
    "<!-- valor-table:latest_market -->",
    "**Ratios a precio de hoy sobre los últimos doce meses (USD)**",
    "",
    "| Ratio | Valor |",
    "|---|---:|",
    "| Acciones (M) | 100,0 ✓ |",
    "| Capitalización (M) | 1.000,0 Q |",
    "| PER (últimos doce meses) | 12,5x Q |",
    "| VE ajustado, balance intermedio (M) | 1.030,0 QJ |",
    "| VE / EBIT (últimos doce meses) | 9,5x QJ |",
    "| VE con arrendamientos, balance intermedio (M) | 1.060,0 QJ |",
    "| Rentabilidad FCF sobre VE con arrendamientos (últimos doce meses) | 5,0 % QJ |",
    "",
    "- Precio: cotización del 2026-10-20; precio dado a mano; sin contrastar con otra fuente "
    "(price_given_by_hand, price_not_checked)",
    "- Balance del 2026-06-27 (desfase de 3,8 meses respecto al precio): "
    "VE ajustado, balance intermedio (M); "
    "VE / EBIT (últimos doce meses); VE con arrendamientos, balance intermedio (M); "
    "Rentabilidad FCF sobre VE con arrendamientos (últimos doce meses)",
    "<!-- /valor-table:latest_market -->"])


def test_the_interim_balance_and_the_ltm_ratios_are_two_tables_after_the_ltm_flows():
    tables = latest_market_tables(latest_stub(), market_world())
    assert list(tables) == ["latest_balance", "latest_market"]
    assert tables["latest_balance"] == BALANCE_PIN
    assert tables["latest_market"] == LTM_MARKET_PIN
    order = list(TABLE_ORDER)
    assert order[order.index("latest_ltm") + 1:order.index("latest_ltm") + 3] == [
        "latest_balance", "latest_market"]
    assert latest_market_tables({"available": False, "note": "no interim"}, market_world()) == {}


def test_a_negative_interim_net_debt_is_net_cash():
    latest = latest_stub()
    latest["balance_sheet"]["net_debt"] = cell(-10_000_000)
    assert "| Deuda financiera neta | Caja neta 10,0 ✓ |" in latest_market_tables(
        latest, market_world())["latest_balance"]


def test_without_an_interim_balance_sheet_every_row_is_a_gap_with_the_one_reason():
    latest = latest_stub()
    latest["balance_sheet"] = {"date": "2026-06-27", "reason": "no_interim_balance_sheet"}
    text = latest_market_tables(latest, market_world())["latest_balance"]
    rows = [x for x in text.splitlines() if x.startswith("| ") and "Línea" not in x]
    assert len(rows) == 5 and all(x.endswith("| — [1] |") for x in rows)
    assert text.count("- [1] no_interim_balance_sheet") == 1 and "[2]" not in text


def test_an_ev_that_is_a_gap_makes_its_ratios_gaps_and_leaves_no_balance_line():
    latest = latest_stub()
    gap = cell(None, reason="missing_input:marketable_current@interim")
    latest["market"].update(adjusted_ev=gap, ev_ebit_ltm=gap, ev_with_leases=gap, fcf_yield_ltm=gap)
    text = latest_market_tables(latest, market_world())["latest_market"]
    for label in ("VE ajustado, balance intermedio (M)", "VE / EBIT (últimos doce meses)",
                  "VE con arrendamientos, balance intermedio (M)",
                  "Rentabilidad FCF sobre VE con arrendamientos (últimos doce meses)"):
        assert f"| {label} | — [1] |" in text
    assert "- [1] missing_input:marketable_current@interim" in text
    assert "| Capitalización (M) | 1.000,0 Q |" in text and "Balance del" not in text


def test_the_ltm_ratios_say_when_the_latest_filing_is_not_in_the_data_yet():
    latest = latest_stub()
    latest["xbrl_lag"] = {"form": "10-Q", "filed": "2026-08-01"}
    assert "- Datos pendientes: el 10-Q presentado el 2026-08-01 aún no está en los datos XBRL" in (
        latest_market_tables(latest, market_world())["latest_market"])

```

En `tests/test_report_golden.py`, sustituye:

```python
import pytest
from golden_support import golden_cache
from test_compare_golden import APPLE, COCA_COLA, ECB, PRICE_DATE, average, run_cli
```

por:

```python
import pytest
from golden_support import M, golden_cache
from golden_tables import APPLE_FY2025, KO_FY2025
from test_compare_golden import APPLE, COCA_COLA, ECB, PRICE_DATE, average, run_cli
```

En `tests/test_report_golden.py`, sustituye:

```python
    assert answer["order"][-5:] == ["latest_quarter", "latest_ytd", "latest_ltm", "graham", "compare"]
```

por:

```python
    assert answer["order"][-7:] == ["latest_quarter", "latest_ytd", "latest_ltm", "latest_balance",
                                    "latest_market", "graham", "compare"]
```

En `tests/test_report_golden.py`, añade al final:

```python
def number(text):
    """A figure printed in Spanish format, read back."""
    return D(text.replace(".", "").replace(",", "."))


def test_apple_ltm_ratios_are_the_hand_calculation_on_the_interim_balance_sheet(report):
    tables = report[0]["AAPL"]["tables"]
    market, balance = tables["latest_market"], tables["latest_balance"]
    cap = D(250) * D(14_594_180_000)  # the price against the share count of the 10-Q cover
    assert f"| Capitalización (M) | {spanish(cap / M, 1)} Q |" in market
    # profit of the last twelve months: FY2025 + nine months - the same nine months a year ago
    profit = (D(APPLE_FY2025["net_profit_attrib"][2025]) + 101_464 - 84_544) * M
    assert f"| PER (últimos doce meses) | {spanish(cap / profit, 1)}x Q |" in market
    # the yield is the free cash flow of the last twelve months (136.683 M) over the EV that counts
    # the leases, which the same table prints
    leases_ev = re.search(r"\| VE con arrendamientos, balance intermedio \(M\) \| ([\d.,]+) QJ", market)
    ev = number(leases_ev[1]) * M
    assert ev > cap
    assert (f"| Rentabilidad FCF sobre VE con arrendamientos (últimos doce meses) | "
            f"{spanish(D(136_683) * M / ev * 100, 1)} % QJ") in market
    assert "- Balance del 2026-06-27 (desfase de" in market
    assert balance.splitlines()[1] == (
        "**Balance intermedio del 2026-06-27 (millones de USD; cifras intermedias no auditadas)**")
    assert "| Activo total | 383.266,0 ✓ |" in balance  # printed in the 10-Q


def test_coca_cola_ltm_ratios_are_gaps_that_name_the_interim_concept_and_the_balance_too(report):
    tables = report[0]["KO"]["tables"]
    market, balance = tables["latest_market"], tables["latest_balance"]
    cap = D(70) * D(4_302_482_418)
    assert f"| Capitalización (M) | {spanish(cap / M, 1)} Q |" in market
    profit = (D(KO_FY2025["net_profit_attrib"][2025]) + 3_924 - 3_330) * M
    assert f"| PER (últimos doce meses) | {spanish(cap / profit, 1)}x Q |" in market
    reason = "missing_input:marketable_current@interim(ambiguous_concept:us-gaap:MarketableSecurities)"
    for label in ("VE ajustado, balance intermedio (M)", "VE / EBIT (últimos doce meses)",
                  "VE con arrendamientos, balance intermedio (M)",
                  "Rentabilidad FCF sobre VE con arrendamientos (últimos doce meses)"):
        assert f"| {label} | — [1] |" in market
    assert f"- [1] {reason}" in market and "Balance del" not in market
    assert "| Activo total | 104.217,0 ✓ |" in balance
    assert "| Liquidez | — [2] |" in balance and "| Deuda financiera neta | — [2] |" in balance
    assert f"- [2] {reason}" in balance


def test_the_interest_cover_of_every_year_is_in_the_solidity_table_and_the_last_in_the_summary(report):
    tables, metrics = report[0]["AAPL"]["tables"], report[3]
    series = metrics["series"]["solidity"]["interest_cover"]
    row = next(x for x in tables["metrics_solidity"].splitlines()
               if x.startswith("| Cobertura de intereses |"))
    cells = [c.strip() for c in row.strip("|").split("|")[1:]]
    assert len(cells) == len(metrics["fiscal_years"])
    for text, year in zip(cells, metrics["fiscal_years"], strict=True):
        cover = series[str(year)]
        if cover["value"] is None:
            assert text.startswith("— ["), year
        else:
            assert text == f"{spanish(D(cover['value']), 1)}x {cover['mark']}", year
    for name in ("AAPL", "KO"):  # the summary shows the last year's, the same as the table
        shown = report[0][name]["tables"]
        last = next(x for x in shown["metrics_solidity"].splitlines()
                    if x.startswith("| Cobertura de intereses |")).strip("|").split("|")[-1].strip()
        assert f"| Cobertura de intereses | {last.split(' [')[0]}" in shown["summary_figures"]  # [n]: own
```

En `tests/test_golden_peers.py`, sustituye:

```python
               "latest_ltm", "graham", "compare"]
```

por:

```python
               "latest_ltm", "latest_balance", "latest_market", "graham", "compare"]
```

En `tests/test_golden_peers.py`, sustituye:

```python
def test_the_report_tables_are_seventeen_anchored_blocks_and_the_same_every_time(built):
```

por:

```python
def test_the_report_tables_are_nineteen_anchored_blocks_and_the_same_every_time(built):
```

En `tests/test_golden_peers.py`, sustituye:

```python
    assert got["order"] == TABLE_NAMES  # the sixteen of every report plus `restatements`
```

por:

```python
    assert got["order"] == TABLE_NAMES  # the eighteen of every report plus `restatements`
```

En `tests/test_golden_latest.py`, sustituye:

```python
from golden_support import M, golden_cache, run_offline
from golden_tables import APPLE_FY2025, INTERIM, KO_FY2025, WALMART_FY2026
```

por:

```python
import pytest
from golden_support import M, golden_cache, run_offline
from golden_tables import APPLE_FY2025, INTERIM, KO_FY2025, WALMART_FY2026

from valor.report import BALANCE_ROWS, LATEST_MARKET_ROWS
```

En `tests/test_golden_latest.py`, añade al final:

```python
@pytest.mark.parametrize("ticker", ["AAPL", "KO", "WMT"])
def test_the_report_has_a_row_for_every_figure_of_the_interim_balance_and_the_ltm_ratios(
        capsys, tmp_path, ticker):
    out = latest_of(capsys, tmp_path, ticker)
    assert {k for k in out["balance_sheet"] if k != "date"} == {k for k, _, _ in BALANCE_ROWS}
    assert {k for k in out["market"] if k != "per_share_guard"} == {
        k for k, _, _ in LATEST_MARKET_ROWS}
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_report.py tests/test_report_golden.py tests/test_golden_latest.py tests/test_golden_peers.py 2>&1 | tail -8
```

Esperado: `2 errors` de recogida: `ImportError: cannot import name 'latest_market_tables' from 'valor.report'` en `test_report.py` e `ImportError ... 'BALANCE_ROWS'` en `test_golden_latest.py`.

- [ ] **Step 3: Implementar**

En `src/valor/report.py`, sustituye:

```python
    "metrics_stability", "market", "latest_quarter", "latest_ytd", "latest_ltm", "graham",
    "compare")
```

por:

```python
    "metrics_stability", "market", "latest_quarter", "latest_ytd", "latest_ltm", "latest_balance",
    "latest_market", "graham", "compare")
```

En `src/valor/report.py`, sustituye:

```python
# ---- Graham and the competition --------------------------------------------------------------
```

por:

```python
BALANCE_ROWS = (
    ("financial_debt", "Deuda financiera", "millions"), ("liquid", "Liquidez", "millions"),
    ("net_debt", "Deuda financiera neta", "net_millions"), ("current_ratio", "Ratio corriente", "times"),
    ("total_assets", "Activo total", "millions"))
LATEST_MARKET_ROWS = (
    ("shares", "Acciones (M)", "millions"), ("market_cap", "Capitalización (M)", "millions"),
    ("per_cap_ltm", "PER (últimos doce meses)", "times"),
    ("adjusted_ev", "VE ajustado, balance intermedio (M)", "millions"),
    ("ev_ebit_ltm", "VE / EBIT (últimos doce meses)", "times"),
    ("ev_with_leases", "VE con arrendamientos, balance intermedio (M)", "millions"),
    ("fcf_yield_ltm", "Rentabilidad FCF sobre VE con arrendamientos (últimos doce meses)", "pct"))
EV_BASED_LATEST = ("adjusted_ev", "ev_ebit_ltm", "ev_with_leases", "fcf_yield_ltm")


def _gap(reason: str) -> dict[str, Any]:
    return {"value": None, "reason": reason}


def latest_balance_table(latest: dict[str, Any]) -> str:
    """The interim balance sheet: debt, liquidity and assets at the date of the report. When the
    record has no balance sheet of that date, every row is a gap with the one reason."""
    balance, notes = latest["balance_sheet"], Notes()
    rows = [[label, figure(balance.get(key) or _gap(balance.get("reason", "not_computed")), kind,
                           notes)] for key, label, kind in BALANCE_ROWS]
    return table("latest_balance",
                 f"Balance intermedio del {clean(balance['date'])} (millones de {latest['currency']}; "
                 "cifras intermedias no auditadas)", ["Línea", "Valor"], rows, notes)


def latest_market_table(latest: dict[str, Any], analysis: dict[str, Any]) -> str:
    """The current-price ratios on the last twelve months, the variant of the ``market`` table
    (which is on the last fiscal year); the price is the one of ``analysis``, the same quote. The
    per-share guard is not repeated: it refuses the PER of the reports, and this one is built over
    the market capitalization."""
    market, notes = latest["market"], Notes()
    rows = [[label, figure(market[key], kind, notes)] for key, label, kind in LATEST_MARKET_ROWS]
    ev_based = [(label, market[key]) for key, label, _ in LATEST_MARKET_ROWS if key in EV_BASED_LATEST]
    extra = [*_price_line({"market": analysis["market"], "xbrl_lag": latest.get("xbrl_lag")},
                          [cell for _, cell in ev_based]),
             *_balance_lines(ev_based)]
    return table("latest_market", f"Ratios a precio de hoy sobre los últimos doce meses "
                                  f"({latest['currency']})", ["Ratio", "Valor"], rows, notes, extra)


def latest_market_tables(latest: dict[str, Any], analysis: dict[str, Any]) -> dict[str, str]:
    """The interim balance sheet and the LTM ratios; none when there is no interim report."""
    if not latest.get("available"):
        return {}
    return {"latest_balance": latest_balance_table(latest),
            "latest_market": latest_market_table(latest, analysis)}


# ---- Graham and the competition --------------------------------------------------------------
```

En `src/valor/report.py`, sustituye:

```python
                             "market": market_table(analysis), **latest_tables(latest),
                             "graham": graham_table(graham)}
```

por:

```python
                             "market": market_table(analysis), **latest_tables(latest),
                             **latest_market_tables(latest, analysis),
                             "graham": graham_table(graham)}
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_report.py tests/test_report_cli.py tests/test_report_golden.py tests/test_golden_latest.py tests/test_golden_peers.py tests/test_golden_tables.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "    (\"ev_with_leases\", \"VE con arrendamientos, balance intermedio (M)\", \"millions\"),\n    (\"fcf_yield_ltm\", \"Rentabilidad FCF sobre VE con arrendamientos (últimos doce meses)\", \"pct\"))\n"
new = "    (\"ev_with_leases\", \"VE con arrendamientos, balance intermedio (M)\", \"millions\"),\n)\n"
tests = ["tests/test_report.py", "tests/test_golden_latest.py"]
note = "the free cash flow yield of the last twelve months is not rendered"

[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "(\"net_debt\", \"Deuda financiera neta\", \"net_millions\"), (\"current_ratio\""
new = "(\"net_debt\", \"Deuda financiera neta\", \"millions\"), (\"current_ratio\""
tests = ["tests/test_report.py"]
note = "a negative interim net debt is shown as a negative figure, not as net cash"

[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "balance.get(key) or _gap(balance.get(\"reason\", \"not_computed\"))"
new = "balance.get(key)"
tests = ["tests/test_report.py"]
note = "a missing interim balance sheet loses its reason"

[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "             *_balance_lines(ev_based)]\n    return table(\"latest_market\""
new = "             ]\n    return table(\"latest_market\""
tests = ["tests/test_report.py", "tests/test_report_golden.py"]
note = "the balance sheet date and its lag behind the quote are not said under the LTM ratios"

[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "\"xbrl_lag\": latest.get(\"xbrl_lag\")}"
new = "\"xbrl_lag\": None}"
tests = ["tests/test_report.py"]
note = "the pending-filing warning is lost under the LTM ratios"

[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "\"latest_ltm\", \"latest_balance\",\n    \"latest_market\", \"graham\", \"compare\")"
new = "\"latest_ltm\", \"latest_market\",\n    \"latest_balance\", \"graham\", \"compare\")"
tests = ["tests/test_golden_peers.py", "tests/test_report.py"]
note = "the LTM ratios come before the interim balance sheet they rest on"

[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "        (\"Cobertura de intereses\", \"times\", series[\"solidity\"][\"interest_cover\"][last]),\n"
new = ""
tests = ["tests/test_report_golden.py"]
note = "the summary drops the interest cover of the last year"

[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "        (\"interest_cover\", \"Cobertura de intereses\", \"times\"),\n"
new = ""
tests = ["tests/test_report_golden.py"]
note = "the solidity table drops the interest cover of every year"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-7
```

Esperado: ocho líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. Una sale `KILLED (error: StopIteration)`: la de la tabla de solidez que pierde la cobertura de intereses de cada año; la prueba busca esa fila con `next(...)` y, al faltar, lo que ve es la excepción, no una aserción.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/report.py tests/test_report.py tests/test_report_golden.py tests/test_golden_peers.py tests/test_golden_latest.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): interim balance sheet and LTM ratios as tables"
```

Esperado: ningún `failed` y `ruff` sin salida.

