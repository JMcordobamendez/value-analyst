### Task 5: Un año sin informe en mitad de la serie tiene su propio motivo

Carry-over 3 (m4 de la revisión final, M8 del Plan 2). Un año al que le falta el informe entre años que sí lo tienen (una serie 2019-2023 sin 2021) deja nulas las cifras que lo leen: el ROIC de 2022 usa el balance de 2021, el FCF de 2022 usa su circulante. Hoy el motivo sale `insufficient_history:ppe_net@2021`, que dice «historia corta» cuando la historia es larga y lo que falta es un informe. El hueco es honesto; el motivo engaña, y es el que acaba en la nota a pie de la tabla.

Decisiones fuera de la spec:

1. **El motivo nace en `Grid.v`, la hoja por la que entra toda cifra almacenada,** no en `windows.py`: la misma confusión afecta a cualquier métrica de un año que lee el anterior (ROIC, variación interanual), y arreglar solo las ventanas dejaría el motivo engañoso en las tablas de métricas anuales. Es el mismo patrón que `label_collision` en el Plan 2.
2. **Nombre `filing_missing`** (hoja) y `filing_missing:<cifra>` cuando se propaga, igual que `label_collision`. «Entre años que sí lo tienen» es: `Grid.years[0] < año < Grid.years[-1]`, con `Grid.years` los años con algún informe. Antes del primero, o después del último, el motivo sigue siendo `no_filing_for_year` (una historia corta de verdad).
3. **`windows.trim_history` no cambia:** solo recorta los años iniciales que son historia corta, y `filing_missing` nunca lo es. Una ventana con un hueco así queda anulada nombrando el motivo propio.

**Files:**
- Modify: `src/valor/model.py`, `src/valor/calc.py`, `tests/test_calc.py`, `tests/test_windows.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Grid.years`, `calc._null_from`.
- Produces: `valor.model.FILING_MISSING = "filing_missing"`; `Grid.v(line, year)` devuelve un `Val` nulo de motivo `filing_missing` para un año sin informe entre dos con informe; toda cifra que lo lee tiene el motivo `filing_missing:<cifra>`; `windows.mean_over` y `mean_meaningful` lo dejan pasar tal cual.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_calc.py`, añade al final:

```python
FILINGS = {"revenue": {2019: 10, 2020: 11, 2021: C(None, reason=NO_FILING_FOR_YEAR), 2022: 13,
                       2023: 14}}


def test_a_year_with_no_filing_between_years_that_have_one_is_a_missing_filing_not_a_short_history():
    g = Grid(facts_of(FILINGS, years=[2019, 2020, 2021, 2022, 2023]))
    assert g.years == [2019, 2020, 2022, 2023]  # 2021 is not a year with a report
    gap = g.v("revenue", 2021)
    assert (gap.value, gap.status, gap.reason) == (None, Status.MISSING, "filing_missing")
    out = calc("growth@2022", lambda before, now: now - before, gap, g.v("revenue", 2022))
    assert out.reason == "filing_missing:revenue@2021"
    assert calc("outer", lambda x: x, out).reason == out.reason  # the root cause travels up


def test_a_year_with_no_filing_before_the_first_or_after_the_last_is_still_a_short_history():
    lines = {"revenue": {2019: C(None, reason=NO_FILING_FOR_YEAR), 2020: 11, 2021: 12,
                         2022: C(None, reason=NO_FILING_FOR_YEAR)}}
    g = Grid(facts_of(lines, years=[2019, 2020, 2021, 2022]))
    assert g.years == [2020, 2021]
    assert g.v("revenue", 2019).reason == NO_FILING_FOR_YEAR
    assert g.v("revenue", 2022).reason == NO_FILING_FOR_YEAR
    assert calc("x", lambda a: a, g.v("revenue", 2019)).reason == "insufficient_history:revenue@2019"
```

En `tests/test_windows.py`, sustituye:

```python
import pytest

from valor.calc import Val, calc, missing
from valor.metrics.windows import WINDOW_MIN, mean_meaningful, mean_over, normalised
from valor.model import Flag, Status
```

por:

```python
import pytest
from metric_support import C, facts_of

from valor.calc import Grid, Val, calc, missing
from valor.metrics import growth
from valor.metrics.windows import WINDOW_MIN, mean_meaningful, mean_over, normalised
from valor.model import NO_FILING_FOR_YEAR, Flag, Status
```

En `tests/test_windows.py`, añade al final:

```python
def growth_pairs():
    """Revenue growth 2019-2023 of a company with no filing for 2021: 2019 has no prior year at
    all (a short history), 2022 would need the filing that is missing."""
    lines = {"revenue": {2018: C(None, reason=NO_FILING_FOR_YEAR), 2019: 10, 2020: 11,
                         2021: C(None, reason=NO_FILING_FOR_YEAR), 2022: 13, 2023: 14}}
    g = Grid(facts_of(lines, years=[2018, 2019, 2020, 2021, 2022, 2023]))
    assert g.years == [2019, 2020, 2022, 2023]
    return [(y, growth.yoy(g, y, growth.revenue, "revenue")) for y in g.years]


def test_a_missing_filing_in_the_middle_of_a_window_is_named_not_called_a_short_history():
    pairs = growth_pairs()
    assert pairs[0][1].reason == "insufficient_history:revenue@2018"  # 2019: truly no history
    out = mean_over("growth_mean", pairs)
    assert out.value is None and out.reason == "filing_missing:revenue@2021"
    assert out.detail == {"years_used": []}


def test_a_missing_filing_voids_an_average_of_a_ratio_too():
    out = mean_meaningful("growth_avg", growth_pairs())
    assert out.value is None and out.reason == "filing_missing:revenue@2021"
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_calc.py tests/test_windows.py -k "no_filing or missing_filing"
```

Esperado: `3 failed, 1 passed`: en dos, `insufficient_history:revenue@2021` donde se esperaba `filing_missing:revenue@2021` (las ventanas); en la otra, `no_filing_for_year` donde se esperaba `filing_missing`.

- [ ] **Step 3: Implementar**

En `src/valor/model.py`, sustituye:

```python
NO_FILING_FOR_YEAR = "no_filing_for_year"  # before the first report we have: a short history
```

por:

```python
NO_FILING_FOR_YEAR = "no_filing_for_year"  # before the first report we have: a short history
# The same absence BETWEEN two years that have a report: not a short history, a report that is
# missing (``Grid.v`` tells them apart).
FILING_MISSING = "filing_missing"
```

En `src/valor/calc.py`, sustituye:

```python
from valor.model import INSUFFICIENT_HISTORY, NO_FILING_FOR_YEAR, NOT_TAGGED, Fact, Flag, Status
```

por:

```python
from valor.model import (
    FILING_MISSING,
    INSUFFICIENT_HISTORY,
    NO_FILING_FOR_YEAR,
    NOT_TAGGED,
    Fact,
    Flag,
    Status,
)
```

En `src/valor/calc.py`, sustituye:

```python
    if reason.startswith((INSUFFICIENT_HISTORY, "missing_input:", f"{LABEL_COLLISION}:")):
        return Val(name, None, Status.MISSING, reason)
    if reason == LABEL_COLLISION:
        return Val(name, None, Status.MISSING, f"{LABEL_COLLISION}:{culprit.name}")
```

por:

```python
    if reason.startswith((INSUFFICIENT_HISTORY, "missing_input:", f"{LABEL_COLLISION}:",
                          f"{FILING_MISSING}:")):
        return Val(name, None, Status.MISSING, reason)
    if reason == LABEL_COLLISION:
        return Val(name, None, Status.MISSING, f"{LABEL_COLLISION}:{culprit.name}")
    if reason == FILING_MISSING:
        return Val(name, None, Status.MISSING, f"{FILING_MISSING}:{culprit.name}")
```

En `src/valor/calc.py`, sustituye:

```python
        fact = self._facts.get((line, year))
        return self._absent(line, year) if fact is None else from_fact(fact)
```

por:

```python
        fact = self._facts.get((line, year))
        if fact is None:
            return self._absent(line, year)
        found = from_fact(fact)
        if found.reason == NO_FILING_FOR_YEAR and self.years and self.years[0] < year < self.years[-1]:
            # no report for a year between two that have one: a report is missing, not a short history
            return Val(found.name, None, found.status, FILING_MISSING)
        return found
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_calc.py tests/test_windows.py tests/test_growth.py tests/test_analysis.py tests/test_graham.py tests/test_golden_real.py tests/test_golden_walmart.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan y `ruff` sin salida. Si alguna prueba antigua esperaba `insufficient_history` para un año intermedio, el motivo correcto es ahora `filing_missing` y se corrige en esa prueba.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-5"
file = "src/valor/calc.py"
old = "self.years and self.years[0] < year < self.years[-1]:"
new = "self.years:"
tests = ["tests/test_calc.py"]
note = "every year without a filing is a missing filing, a real short history too"

[[mutation]]
task = "p3-5"
file = "src/valor/calc.py"
old = "self.years[0] < year < self.years[-1]:"
new = "self.years[0] < year <= self.years[-1] + 1:"
tests = ["tests/test_calc.py"]
note = "the year after the last report is a missing filing"

[[mutation]]
task = "p3-5"
file = "src/valor/calc.py"
old = '                          f"{FILING_MISSING}:")):'
new = "                          )):"
tests = ["tests/test_calc.py", "tests/test_windows.py"]
note = "a missing-filing reason is wrapped again by the next metric"

[[mutation]]
task = "p3-5"
file = "src/valor/calc.py"
old = "    if reason == FILING_MISSING:\n        return Val(name, None, Status.MISSING, f\"{FILING_MISSING}:{culprit.name}\")\n"
new = ""
tests = ["tests/test_calc.py", "tests/test_windows.py"]
note = "the leaf reason is not turned into the named one"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-5
```

Esperado: cuatro líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/model.py src/valor/calc.py tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "fix(calc): a missing filing in the middle of a series has its own reason"
```

Esperado: ningún `failed` y `ruff` sin salida.

