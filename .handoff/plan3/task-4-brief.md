### Task 4: La base del LTM se comprueba también en las líneas derivadas

Carry-over 2 (m1 de la revisión final). `latest._basis_difference` compara `concept` y `unit`, y un hecho derivado tiene `concept = None`, así que dos derivados siempre "coinciden" aunque se hayan calculado con componentes de conceptos distintos. Escenario medido en la revisión: el revenue del acumulado actual pasa a otro concepto; `revenue[ltm]` queda como hueco (`ltm_basis_differs:concept:...`) pero `gross_profit[ltm]`, derivado de ese mismo revenue, sale 180 ✓. La corrección que pidió la revisión: guardar en `detail` los conceptos de los componentes y compararlos.

Decisiones fuera de la spec:

1. **`derive._build` guarda `detail.component_concepts`**: `{componente: concepto}`. Se compara el diccionario entero; el motivo nombra el primer componente que difiere (`component:revenue:us-gaap:Revenues!=us-gaap:SalesRevenueNet`).
2. **Un derivado antiguo, sin `component_concepts`, frente a uno nuevo, difiere** (`components:not_recorded`): es una base que no se puede comprobar y el motor prefiere el hueco. Dos antiguos entre sí siguen coincidiendo, como hasta ahora (una base de datos sin volver a bajar no se rompe). `valor fetch` los regenera todos a la vez, así que el caso mixto solo ocurre con un almacén a medias. **Un almacén bajado antes de este cambio no ve la base cambiada hasta que se vuelve a bajar:** la guarda `stale_data` compara solo las versiones del plan de cuentas y del mapeo, y subirlas obligaría a regenerar la caché dorada. Por eso el README (Task 16) dice «tras actualizar, `valor fetch` de nuevo».
3. **La comprobación vale para las dos rutas que usan `_basis_difference`**: el LTM y el trimestre derivado como acumulado menos acumulado anterior.

**Files:**
- Modify: `src/valor/derive.py`, `src/valor/latest.py`, `tests/test_derive.py`, `tests/test_latest.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Fact.detail["derived"]`; `T3: calc.DERIVED_IDENTITY` no interviene.
- Produces: `Fact.detail["component_concepts"]: dict[str, str | None]` en todo hecho derivado; `latest._basis_difference(a, b)` devuelve además `component:<línea>:<a>!=<b>` o `components:not_recorded`. Los motivos llegan al informe como `ltm_basis_differs:component:...` y `derived_basis_differs:component:...`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_derive.py`, añade al final:

```python
def test_a_derived_figure_records_the_concept_each_component_was_read_from():
    debt = get(derive(debt_lines(commercial_paper=8_000, lt_debt_current=12_000)), "st_debt")
    assert debt.detail["component_concepts"] == {"commercial_paper": "us-gaap:commercial_paper",
                                                 "lt_debt_current": "us-gaap:lt_debt_current"}
    assert list(debt.detail["component_concepts"]) == list(debt.detail["components"])
```

En `tests/test_latest.py`, añade al final:

```python
# ---- task 4: the basis of a derived line is the basis of its components ------------------------

REVENUE_CONCEPT, COST_CONCEPT = "us-gaap:Revenues", "us-gaap:CostOfRevenue"


def derived_gross(period, value, revenue_concept=REVENUE_CONCEPT, *, record=True):
    """A gross profit the engine computed as revenue less cost of sales (no concept of its own)."""
    detail = {"derived": "accounting identity: gross profit = revenue - cost of sales"}
    if record:
        detail["component_concepts"] = {"revenue": revenue_concept, "cost_of_sales": COST_CONCEPT}
    return replace(flow("gross_profit", period, value, **detail), concept=None)


def derived_world(revenue_now=REVENUE_CONCEPT, *, record=True):
    rows = [f for f in interim() if f.line_item != "gross_profit"]
    rows += [derived_gross("N", 130, revenue_now, record=record), derived_gross("PN", 110, record=record)]
    detail = {"derived": "accounting identity: gross profit = revenue - cost of sales",
              **({"component_concepts": {"revenue": REVENUE_CONCEPT, "cost_of_sales": COST_CONCEPT}}
                 if record else {})}
    yearly = [replace(f, concept=None, detail=detail)
              if (f.line_item, f.fiscal_year) == ("gross_profit", 2021) else f for f in annual()]
    return rows, yearly


def test_a_derived_line_on_one_basis_in_all_three_pieces_has_a_last_twelve_months():
    rows, yearly = derived_world()
    assert run(rows, yearly=yearly)["ltm"]["lines"]["gross_profit"]["value"] == D(180)


def test_a_derived_line_is_refused_when_a_component_changed_concept_in_one_piece():
    rows, yearly = derived_world(revenue_now="us-gaap:SalesRevenueNet")
    got = run(rows, yearly=yearly)["ltm"]["lines"]["gross_profit"]
    assert got["value"] is None
    assert got["reason"] == ("ltm_basis_differs:component:revenue:"
                             "us-gaap:Revenues!=us-gaap:SalesRevenueNet")


def test_a_derived_line_recorded_before_the_components_were_kept_cannot_be_checked_against_a_new_one():
    rows, yearly = derived_world()
    old, _ = derived_world(record=False)
    rows = [f for f in rows if f.line_item != "gross_profit" or f.detail["months"] != 9
            or f.period_start != "2022-01-01"]
    rows += [f for f in old if f.line_item == "gross_profit" and f.period_start == "2022-01-01"
             and f.detail["months"] == 9]
    got = run(rows, yearly=yearly)["ltm"]["lines"]["gross_profit"]
    assert got["value"] is None and got["reason"].startswith("ltm_basis_differs:components:not_recorded")


def test_two_derived_lines_recorded_before_the_components_were_kept_still_agree():
    rows, yearly = derived_world(record=False)
    assert run(rows, yearly=yearly)["ltm"]["lines"]["gross_profit"]["value"] == D(180)


def test_a_derived_quarter_is_refused_when_its_two_year_to_date_figures_differ_in_a_component():
    rows = [f for f in interim() if f.line_item != "gross_profit"]
    rows += [derived_gross("N", 130, "us-gaap:SalesRevenueNet"), derived_gross("H", 82)]
    got = line(run(rows), "quarter", "gross_profit")
    assert got["value"] is None
    assert got["reason"].startswith("derived_basis_differs:component:revenue:")
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_derive.py tests/test_latest.py -k "records_the_concept or derived_line or two_derived or derived_quarter_is_refused"
```

Esperado: `4 failed, 2 passed`: `KeyError: 'component_concepts'` y tres `AssertionError` con un valor (`Decimal('180')`, `Decimal('48')`) donde se esperaba un hueco.

- [ ] **Step 3: Implementar**

En `src/valor/derive.py`, sustituye:

```python
        "derived": how,
        "components": {name: format(f.value, "f") for name, f in parts},
        "documents": documents,
```

por:

```python
        "derived": how,
        "components": {name: format(f.value, "f") for name, f in parts},
        # the basis of a derived figure is the basis of what it was computed from: ``latest`` compares it
        "component_concepts": {name: f.concept for name, f in parts},
        "documents": documents,
```

En `src/valor/latest.py`, sustituye:

```python
def _basis_difference(a: Fact, b: Fact) -> str | None:
    if a.concept != b.concept:
        return f"concept:{a.concept}!={b.concept}"
    if a.unit != b.unit:
        return f"unit:{a.unit}!={b.unit}"
    return None
```

por:

```python
def _basis_difference(a: Fact, b: Fact) -> str | None:
    if a.concept != b.concept:
        return f"concept:{a.concept}!={b.concept}"
    if a.unit != b.unit:
        return f"unit:{a.unit}!={b.unit}"
    # a derived figure has no concept of its own (both None above): its basis is its components'
    mine = (a.detail or {}).get("component_concepts")  # ``detail`` is None on a hand-built fact
    theirs = (b.detail or {}).get("component_concepts")
    if mine == theirs:
        return None
    if mine is None or theirs is None:  # recorded before the components were kept: cannot be told
        return "components:not_recorded"
    for name in sorted(mine.keys() | theirs.keys()):
        if mine.get(name) != theirs.get(name):
            return f"component:{name}:{mine.get(name)}!={theirs.get(name)}"
    return None
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_derive.py tests/test_latest.py tests/test_golden_latest.py tests/test_latest_golden.py tests/test_report_golden.py tests/test_golden_walmart.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-4"
file = "src/valor/derive.py"
old = "        \"component_concepts\": {name: f.concept for name, f in parts},\n"
new = ""
tests = ["tests/test_derive.py"]
note = "a derived figure forgets the concepts of its components"

[[mutation]]
task = "p3-4"
file = "src/valor/latest.py"
old = "    if mine == theirs:\n        return None\n"
new = "    if mine == theirs or mine is None or theirs is None:\n        return None\n"
tests = ["tests/test_latest.py"]
note = "an unrecorded derived figure is taken to agree with a recorded one"

[[mutation]]
task = "p3-4"
file = "src/valor/latest.py"
old = "    if mine is None or theirs is None:  # recorded before the components were kept: cannot be told\n        return \"components:not_recorded\"\n"
new = ""
tests = ["tests/test_latest.py"]
note = "an unrecorded derived figure and a recorded one fail with an AttributeError instead of a reason"

[[mutation]]
task = "p3-4"
file = "src/valor/latest.py"
old = "        if mine.get(name) != theirs.get(name):\n            return f\"component:{name}:{mine.get(name)}!={theirs.get(name)}\""
new = "        if mine.get(name) != theirs.get(name) and name != \"revenue\":\n            return f\"component:{name}:{mine.get(name)}!={theirs.get(name)}\""
tests = ["tests/test_latest.py"]
note = "a change of the revenue concept inside a derived line is not seen"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-4
```

Esperado: cuatro líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. Dos salen `KILLED (error: …)`: la primera (`KeyError`, el mutante olvida `component_concepts` y la prueba lo pide) y la tercera (`AttributeError`, sin la guarda el código usa como diccionario el `None` de lo que no se guardó). Son legítimas: el mutante rompe el camino que la prueba cubre. El final dice `KILLS by assertion 2, by error 2, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/derive.py src/valor/latest.py tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "fix(latest): the LTM and derived quarters compare the components of a derived line"
```

Esperado: ningún `failed` y `ruff` sin salida.

