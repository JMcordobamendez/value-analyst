### Task 3: La cifra derivada lleva su nota también en las métricas anuales

Carry-over 1 (m3 de la segunda revisión final). En lo intermedio, `latest._piece` añade una nota `derived:identity` a las cifras que el motor calculó (el beneficio bruto de Walmart) y la tabla la imprime como `calculada por identidad contable`. En lo anual, `Grid.v` no pasa esa información: el margen bruto de Walmart (`Margen bruto | 24,2 % ✓`) y la deuda financiera de Coca-Cola o Apple (suma de filas del balance) se calculan sobre cifras que el motor ha hecho, y la tabla las presenta como si estuvieran impresas. Ningún número cambia; cambia lo que la tabla dice de ellos.

Decisiones fuera de la spec:

1. **La nota nace en `from_fact`, no en `Grid.v` ni en `latest._piece`.** Es el único punto por el que pasan las cifras almacenadas de lo anual y de lo intermedio, y `calc` ya une las notas de las entradas, así que la nota llega sola a toda métrica que dependa de una cifra derivada. `latest._piece` deja de añadirla (se duplicaría).
2. **Dos notas, no una:** `derived:identity` (identidad contable: pasivo total, beneficio bruto, beneficio neto) y `derived:sum` (suma de filas del balance: deuda a corto). Hasta ahora lo intermedio llamaba «identidad» también a la suma de deuda, que no lo es. La tabla las llama `calculada por identidad contable` y `calculada como suma de filas del balance`, que son los textos que ya tenían las tablas de cuentas.
3. **`blocks._judged` ya no confunde «tiene una nota» con «se tomó como 0».** Era `if part.notes`: con la nota nueva, la deuda a corto de Coca-Cola y Apple (derivada) pasaba a ✓J. Solo una nota `assumed_zero:` es un juicio. Lo detectó la suite al probar el cambio (`test_golden_peers`: `✓JN` en lugar de `✓N`), y se fija con una prueba propia.
4. **`ASSUMED_ZERO` pasa de `report.py` a `calc.py`**, junto a las otras dos constantes de notas, para que quien produce la nota y quien la lee compartan el nombre.

**Files:**
- Modify: `src/valor/calc.py`, `src/valor/metrics/blocks.py`, `src/valor/latest.py`, `src/valor/report.py`, `tests/metric_support.py`, `tests/test_calc.py`, `tests/test_blocks.py`, `tests/test_report.py`, `tests/test_report_golden.py`, `tests/test_golden_peers.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Fact.detail["derived"]` (lo escribe `derive._build`; empieza por `accounting identity` o es `sum of the reported short-term debt rows…`).
- Produces: `valor.calc.ASSUMED_ZERO`, `DERIVED_IDENTITY = "derived:identity"`, `DERIVED_SUM = "derived:sum"`; `from_fact` añade una de las dos notas a toda cifra con valor cuyo hecho trae `detail.derived`; `report.figure` imprime `calculada por identidad contable` o `calculada como suma de filas del balance`. `latest.DERIVED_NOTE` desaparece. Las tareas 4 y 7 leen estas notas.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/metric_support.py`, sustituye:

```python
    return Fact("t", line, year, end, Source.SEC_XBRL, c.status, value=Decimal(str(c.value)),
                unit="USD", currency="USD", document="DOC", concept=c.concept or f"us-gaap:{line}",
                flags=c.flags)
```

por:

```python
    return Fact("t", line, year, end, Source.SEC_XBRL, c.status, value=Decimal(str(c.value)),
                unit="USD", currency="USD", document="DOC", concept=c.concept or f"us-gaap:{line}",
                flags=c.flags, detail=c.detail)
```

En `tests/test_calc.py`, sustituye:

```python
from valor.calc import (
    LABEL_COLLISION,
    MARKET,
```

por:

```python
from valor.calc import (
    DERIVED_IDENTITY,
    DERIVED_SUM,
    LABEL_COLLISION,
    MARKET,
```

En `tests/test_calc.py`, añade al final:

```python
IDENTITY = "accounting identity: gross profit = revenue - cost of sales"
SUM = "sum of the reported short-term debt rows of the balance sheet"


def test_a_figure_the_engine_derived_carries_its_kind_as_a_note_that_calc_passes_on():
    [by_identity] = facts_of({"gross_profit": {2023: C(60, detail={"derived": IDENTITY})}})
    [by_sum] = facts_of({"st_debt": {2023: C(5, detail={"derived": SUM})}})
    [filed] = facts_of({"revenue": {2023: C(100)}})
    assert from_fact(by_identity).notes == (DERIVED_IDENTITY,)
    assert from_fact(by_sum).notes == (DERIVED_SUM,)
    assert from_fact(filed).notes == ()
    margin = calc("margin", lambda a, b: a / b, from_fact(by_identity), from_fact(filed))
    assert margin.notes == (DERIVED_IDENTITY,)  # a metric built on it says so
    both = calc("both", lambda a, b: a + b, from_fact(by_identity), from_fact(by_sum))
    assert both.notes == (DERIVED_IDENTITY, DERIVED_SUM)


def test_a_derived_figure_the_engine_refused_has_no_value_and_so_no_derived_note():
    [refused] = facts_of({"st_debt": {2023: C(None, Status.MISSING, reason="component_unusable:x",
                                              detail={"derived": SUM})}})
    assert from_fact(refused).notes == () and from_fact(refused).value is None


def test_every_derivation_the_engine_has_is_classified_and_an_unknown_one_is_an_error():
    from valor import derive

    hows = [getattr(derive, name) for name in dir(derive) if name.endswith("_HOW")]
    assert len(hows) == 4
    for how in hows:
        [fact] = facts_of({"st_debt": {2023: C(5, detail={"derived": how})}})
        assert from_fact(fact).notes in ((DERIVED_IDENTITY,), (DERIVED_SUM,))
    [odd] = facts_of({"st_debt": {2023: C(5, detail={"derived": "difference of two rows"})}})
    with pytest.raises(ValueError, match="unknown derivation"):
        from_fact(odd)  # a new derivation must say what it is, not be printed as a sum


def test_a_derived_note_is_not_an_assumed_zero():
    assert assumed_zero("x", "line@2023").notes == ("assumed_zero:line@2023",)
    assert not any(note.startswith("assumed_zero:") for note in (DERIVED_IDENTITY, DERIVED_SUM))
```

En `tests/test_blocks.py`, añade al final:

```python
def test_a_derived_debt_component_is_not_a_judgement_but_an_assumed_zero_still_is():
    sum_of_rows = "sum of the reported short-term debt rows of the balance sheet"
    g = grid({"st_debt": {2023: C(20, detail={"derived": sum_of_rows})}, "lt_debt": {2023: C(80)}},
             years=[2023])
    debt = financial_debt(g, 2023)
    assert debt.value == 100 and Flag.JUDGEMENT not in debt.flags
    assert debt.notes == ("derived:sum",)  # said, but it is no guess
    zero = grid({"st_debt": {2023: C(None)}, "lt_debt": {2023: C(80)}}, years=[2023])
    assert Flag.JUDGEMENT in financial_debt(zero, 2023).flags
```

En `tests/test_report.py`, sustituye:

```python
    by_identity = cell(9_000_000) | {"notes": ["derived:identity"]}  # a quarter of a derived total
    assert figure(by_identity, "millions", notes) == "9,0 ✓ [1]"
    assert notes.items == ["calculada por identidad contable",
                           "calculada como suma de filas del balance", "calculada: 9M − 6M",
                           "calculada: 6M − 3M"]
```

por:

```python
    by_identity = cell(9_000_000) | {"notes": ["derived:identity"]}  # a quarter of a derived total
    assert figure(by_identity, "millions", notes) == "9,0 ✓ [1]"
    by_sum = cell(4_000_000) | {"notes": ["derived:sum"]}  # a metric built on a sum of rows
    assert figure(by_sum, "millions", notes) == "4,0 ✓ [2]"
    assert notes.items == ["calculada por identidad contable",
                           "calculada como suma de filas del balance", "calculada: 9M − 6M",
                           "calculada: 6M − 3M"]
    mixed = cell(2_000_000) | {"notes": ["derived:identity", "derived:sum"]}
    assert figure(mixed, "millions", Notes()) == "2,0 ✓ [1]"  # one footnote that says both
```

En `tests/test_report_golden.py`, añade al final:

```python
@pytest.mark.parametrize("name", ["AAPL", "KO"])
def test_the_financial_debt_metric_says_it_is_a_sum_of_rows_in_every_year(report, name):
    solidity = report[0][name]["tables"]["metrics_solidity"]
    debt = footnotes(solidity, "| Deuda financiera |")
    assert len(debt) == 9 and set(debt) == {"calculada como suma de filas del balance"}
```

En `tests/test_golden_peers.py`, sustituye:

```python
        assert cell(compare, "Margen bruto", HEADERS[ticker]) == (
            f"{es(GROSS[ticker] / REVENUE[ticker] * 100)} % ✓"), ticker
```

por:

```python
        margin = f"{es(GROSS[ticker] / REVENUE[ticker] * 100)} % ✓"
        shown = cell(compare, "Margen bruto", HEADERS[ticker])
        if ticker == "WMT":  # Walmart prints no gross profit: the engine computed it
            assert shown.startswith(margin + " ["), ticker
            assert note_text(compare, "Margen bruto", HEADERS[ticker]) == (
                "calculada por identidad contable")
        else:
            assert shown == margin, ticker
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_calc.py tests/test_blocks.py tests/test_report.py tests/test_report_golden.py tests/test_golden_peers.py -k "derived or sum_of_rows or euro_figures"
```

Esperado: `1 error` de recogida: `ImportError: cannot import name 'DERIVED_IDENTITY' from 'valor.calc'` en `test_calc.py`. `pytest` se detiene ahí y no corre ninguna prueba.

- [ ] **Step 3: Implementar**

En `src/valor/calc.py`, sustituye:

```python
__all__ = ["LABEL_COLLISION", "MARKET", "Grid", "NotMeaningful", "Val", "assumed_zero", "calc",
           "div", "from_fact", "missing", "weakest"]
```

por:

```python
__all__ = ["ASSUMED_ZERO", "DERIVED_IDENTITY", "DERIVED_SUM", "LABEL_COLLISION", "MARKET", "Grid",
           "NotMeaningful", "Val", "assumed_zero", "calc", "div", "from_fact", "missing", "weakest"]

# The note of a line the filer does not tag, taken as 0 (``Grid.opt``).
ASSUMED_ZERO = "assumed_zero:"
# The notes of a figure the engine computed from the filer's other lines (``detail.derived`` of the
# stored fact): by an accounting identity (total liabilities, gross profit, net profit) or as a sum
# of balance-sheet rows (short-term debt). Every figure built from one inherits the note.
DERIVED_IDENTITY = "derived:identity"
DERIVED_SUM = "derived:sum"
```

En `src/valor/calc.py`, sustituye:

```python
    return Val(name, fact.value, fact.status, fact.reason, caveats(fact),
               inputs=(f"{fact.line_item}@{fact.fiscal_year}",) if fact.value is not None else ())
```

por:

```python
    how = (fact.detail or {}).get("derived")
    derived = (_derived_note(str(how)),) if how and fact.value is not None else ()
    return Val(name, fact.value, fact.status, fact.reason, caveats(fact), notes=derived,
               inputs=(f"{fact.line_item}@{fact.fiscal_year}",) if fact.value is not None else ())
```

En `src/valor/calc.py`, sustituye:

```python
    return Val(name, Decimal(0), Status.OFFICIAL, notes=(f"assumed_zero:{what}",))
```

por:

```python
    return Val(name, Decimal(0), Status.OFFICIAL, notes=(f"{ASSUMED_ZERO}{what}",))


def _derived_note(how: str) -> str:
    """The note of a derived figure, from how the engine derived it. A derivation this does not know is
    an error, not a guess: it would be printed as something it is not."""
    if how.startswith("accounting identity"):
        return DERIVED_IDENTITY
    if how.startswith("sum of "):
        return DERIVED_SUM
    raise ValueError(f"unknown derivation: {how!r}")
```

En `src/valor/metrics/blocks.py`, sustituye:

```python
from valor.calc import Grid, Val, calc, missing
```

por:

```python
from valor.calc import ASSUMED_ZERO, Grid, Val, calc, missing
```

En `src/valor/metrics/blocks.py`, sustituye:

```python
    return replace(part, flags=part.flags | {Flag.JUDGEMENT}) if part.notes else part
```

por:

```python
    # only an assumed zero is a judgement; a note that the figure was derived is not
    zero = any(note.startswith(ASSUMED_ZERO) for note in part.notes)
    return replace(part, flags=part.flags | {Flag.JUDGEMENT}) if zero else part
```

En `src/valor/latest.py`, sustituye:

```python
# A figure the engine computed from an accounting identity (Walmart's gross profit) is not one the
# report prints: it must not look filed.
DERIVED_NOTE = "derived:identity"
DEBT_LINES
```

por:

```python
DEBT_LINES
```

En `src/valor/latest.py`, sustituye:

```python
    notes = (*val.notes, DERIVED_NOTE) if "derived" in fact.detail else val.notes
    return replace(val, inputs=(f"{fact.line_item}@{role}{fact.fiscal_year}",), notes=notes,
                   detail={"sources": [_source(fact)]})
```

por:

```python
    return replace(val, inputs=(f"{fact.line_item}@{role}{fact.fiscal_year}",),
                   detail={"sources": [_source(fact)]})
```

En `src/valor/report.py`, sustituye:

```python
from valor.marks import BASIS_UNKNOWN, mark_of
```

por:

```python
from valor.calc import ASSUMED_ZERO, DERIVED_IDENTITY, DERIVED_SUM
from valor.marks import BASIS_UNKNOWN, mark_of
```

En `src/valor/report.py`, sustituye:

```python
ASSUMED_ZERO = "assumed_zero:"
DERIVED = "derived:"  # the note of an interim figure the engine computed (``latest``)
DIFFERENCE
```

por:

```python
DIFFERENCE
```

En `src/valor/report.py`, sustituye:

```python
        elif note.startswith(DERIVED):
            texts.append(BY_IDENTITY)
```

por:

```python
        elif note == DERIVED_IDENTITY:
            texts.append(BY_IDENTITY)
        elif note == DERIVED_SUM:
            texts.append(BY_SUM)
```


- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_calc.py tests/test_blocks.py tests/test_report.py tests/test_latest.py tests/test_report_golden.py tests/test_golden_peers.py tests/test_golden_latest.py tests/test_latest_golden.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan y `ruff` sin salida. Si `test_golden_peers.py` muestra `✓JN` donde esperaba `✓N`, `blocks._judged` sigue mirando `part.notes` a secas.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-3"
file = "src/valor/metrics/blocks.py"
old = "    zero = any(note.startswith(ASSUMED_ZERO) for note in part.notes)"
new = "    zero = bool(part.notes)"
tests = ["tests/test_blocks.py"]
note = "any note, a derived one included, is read as an assumed zero"

[[mutation]]
task = "p3-3"
file = "src/valor/report.py"
old = "        elif note == DERIVED_SUM:\n            texts.append(BY_SUM)"
new = "        elif note == DERIVED_SUM:\n            texts.append(BY_IDENTITY)"
tests = ["tests/test_report.py"]
note = "a sum of rows is footnoted as an identity"

[[mutation]]
task = "p3-3"
file = "src/valor/report.py"
old = "        elif note == DERIVED_IDENTITY:\n            texts.append(BY_IDENTITY)\n"
new = ""
tests = ["tests/test_report.py"]
note = "the identity note of a quarter of a derived total is no longer footnoted"

[[mutation]]
task = "p3-3"
file = "src/valor/latest.py"
old = "    return replace(val, inputs=(f\"{fact.line_item}@{role}{fact.fiscal_year}\",),\n"
new = "    return replace(val, inputs=(f\"{fact.line_item}@{role}{fact.fiscal_year}\",), notes=(*val.notes, \"derived:identity\"),\n"
tests = ["tests/test_latest.py", "tests/test_golden_latest.py"]
note = "latest adds the derived note a second time, and to every figure"

[[mutation]]
task = "p3-3"
file = "src/valor/calc.py"
old = "    if how.startswith(\"accounting identity\"):\n        return DERIVED_IDENTITY\n    if how.startswith(\"sum of \"):\n        return DERIVED_SUM\n"
new = "    if how.startswith(\"accounting identity\"):\n        return DERIVED_SUM\n    if how.startswith(\"sum of \"):\n        return DERIVED_IDENTITY\n"
tests = ["tests/test_calc.py"]
note = "an identity is called a sum and a sum an identity"

[[mutation]]
task = "p3-3"
file = "src/valor/calc.py"
old = "    derived = (_derived_note(str(how)),) if how and fact.value is not None else ()"
new = "    derived = (_derived_note(str(how)),) if how else ()"
tests = ["tests/test_calc.py"]
note = "a derived figure the engine refused (no value) carries the note"

[[mutation]]
task = "p3-3"
file = "src/valor/calc.py"
old = "    raise ValueError(f\"unknown derivation: {how!r}\")"
new = "    return DERIVED_SUM"
tests = ["tests/test_calc.py"]
note = "a derivation the engine does not know is printed as a sum of rows"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-3
```

Esperado: siete líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, todas por aserción.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/calc.py src/valor/metrics/blocks.py src/valor/latest.py src/valor/report.py tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(calc): annual metrics built on a derived figure carry its derived note"
```

Esperado: ningún `failed` y `ruff` sin salida.

