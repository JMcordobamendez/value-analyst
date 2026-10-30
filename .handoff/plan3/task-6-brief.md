### Task 6: Una sola guarda de «deuda sin etiquetar con intereses»

Carry-over 4 (m6 de la revisión final). La pregunta «¿declara el emisor intereses de deuda, o de una forma que no sabemos leer?» está escrita dos veces con el mismo predicado (`blocks.financial_debt` y `graham._long_term_debt`) y una tercera vez es su ENTRADA en lo intermedio (`latest._balance` mete el gasto por intereses en la cuadrícula del balance intermedio para que dispare la guarda de `blocks`). Hoy coinciden; el riesgo es que alguien cambie una y no la otra, y el efecto sería una deuda tomada como 0 ✓J en un sitio y un hueco en otro.

Decisiones fuera de la spec:

1. **Un predicado, `blocks.debt_interest_reported(g, y)`,** que usan los dos. Se queda en `blocks.py` (Graham ya importa `_judged` de ahí). Cada uno conserva su condición de disparo: `financial_debt` solo cuando faltan las dos deudas, Graham con la deuda a largo plazo sola (más conservadora a propósito; el comentario lo dice).
2. **`latest._balance` no se toca,** porque no repite el predicado: aporta el dato. Se fija su coherencia con una prueba que pasa los mismos casos por `latest._balance` + `blocks.financial_debt` y por `graham._long_term_debt`.

**Files:**
- Modify: `src/valor/metrics/blocks.py`, `src/valor/metrics/graham.py`, `tests/test_blocks.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Grid.v("interest_expense_debt", y)`.
- Produces: `valor.metrics.blocks.debt_interest_reported(g: Grid, y: int) -> bool`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_blocks.py`, sustituye:

```python
from metric_support import C, grid

from valor.chart import load_chart
from valor.metrics.blocks import (
    capital_employed,
    financial_debt,
```

por:

```python
from datetime import date
from decimal import Decimal

import pytest
from metric_support import C, grid

from valor.chart import load_chart, load_us_gaap
from valor.latest import SYNTHETIC_YEAR, _balance
from valor.metrics.blocks import (
    capital_employed,
    debt_interest_reported,
    financial_debt,
```

En `tests/test_blocks.py`, sustituye:

```python
from valor.model import Flag, Status
```

por:

```python
from valor.metrics.graham import _long_term_debt
from valor.model import Fact, Flag, Source, Status
```

En `tests/test_blocks.py`, añade al final:

```python
# interest on debt: a positive amount, a zero, not tagged at all, tagged but unusable (a conflict)
INTEREST_CASES = [
    pytest.param(C(7), True, id="interest paid"),
    pytest.param(C(0), False, id="zero interest"),
    pytest.param(C(None), False, id="not tagged"),
    pytest.param(C(None, Status.CONFLICT, reason="conflict:concepts"), True, id="unusable"),
]


@pytest.mark.parametrize("interest, reported", INTEREST_CASES)
def test_the_filer_reports_interest_on_debt_when_it_is_paid_or_cannot_be_read(interest, reported):
    g = grid({"revenue": [1, 1], "interest_expense_debt": [interest, interest]}, years=Y)
    assert debt_interest_reported(g, 2023) is reported


def interim_financial_debt(interest):
    """The debt of an interim balance sheet that tags none, with the last fiscal year's interest."""
    end = date(2022, 9, 30)
    at = [Fact("c", "cash", 2022, end.isoformat(), Source.SEC_XBRL, Status.OFFICIAL,
               value=Decimal(5), unit="USD", currency="USD", concept="us-gaap:Cash",
               flags=(Flag.INTERIM,))]
    last_year = {}
    if interest.value is not None or interest.status != Status.OFFICIAL:
        last_year["interest_expense_debt"] = Fact(
            "c", "interest_expense_debt", 2021, "2021-12-31", Source.SEC_XBRL, interest.status,
            value=None if interest.value is None else Decimal(str(interest.value)),
            reason=interest.reason, unit="USD", currency="USD")
    grid_ = _balance(at, end, load_us_gaap()[0], 9, last_year)
    return financial_debt(grid_, SYNTHETIC_YEAR)


@pytest.mark.parametrize("interest, reported", INTEREST_CASES)
def test_annual_interim_and_graham_debt_agree_on_whether_untagged_debt_is_a_gap(interest, reported):
    annual = grid({"revenue": [1, 1], "interest_expense_debt": [interest, interest]}, years=Y)
    assert (financial_debt(annual, 2023).value is None) is reported
    assert (_long_term_debt(annual, 2023).value is None) is reported
    assert (interim_financial_debt(interest).value is None) is reported


def test_the_financial_debt_guard_only_fires_when_both_debt_lines_are_untagged():
    g = grid({"st_debt": [None, None], "lt_debt": [80, 70], "interest_expense_debt": [5, 5]}, years=Y)
    debt = financial_debt(g, 2023)
    assert debt.value == 70 and Flag.JUDGEMENT in debt.flags  # the missing line is a judged zero
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_blocks.py
```

Esperado: `1 error` de recogida: `ImportError: cannot import name 'debt_interest_reported' from 'valor.metrics.blocks'` (todo el fichero falla en la importación).

- [ ] **Step 3: Implementar**

En `src/valor/metrics/blocks.py`, sustituye:

```python
def financial_debt(g: Grid, y: int) -> Val:
```

por:

```python
def debt_interest_reported(g: Grid, y: int) -> bool:
    """Does the filer report interest on debt, or in a way that cannot be read? Then an untagged
    debt line is a gap ("no lo sé"), never an assumed zero. The one guard ``financial_debt``, the
    Graham liquidity test and the interim balance sheet (``latest._balance`` supplies the interest
    fact, this reads it) all use.

    Interest read from a total of finance costs (a judgement candidate: InterestExpenseNonoperating,
    InterestAndDebtExpense) counts as evidence of debt interest too: a total that may hold debt
    interest cannot rule debt out. The cost: a debt-free filer whose total holds other finance
    costs gets a gap (pinned in tests/test_interest_totals.py). Unusable (a conflict, an unmapped
    concept) is not "no interest" either."""
    interest = g.v("interest_expense_debt", y)
    return (interest.value is not None and interest.value > 0) or (
        interest.value is None and interest.reason != NOT_TAGGED)


def financial_debt(g: Grid, y: int) -> Val:
```

En `src/valor/metrics/blocks.py`, sustituye:

```python
    if short.reason == NOT_TAGGED and long_.reason == NOT_TAGGED:
        interest = g.v("interest_expense_debt", y)
        # Interest read from a total of finance costs (a judgement candidate: InterestExpenseNonoperating,
        # InterestAndDebtExpense) counts as evidence of debt interest too: a total that may hold debt
        # interest cannot rule debt out, and a gap ("no lo sé") beats an assumed-zero debt. The cost: a
        # debt-free filer whose total holds other finance costs gets a gap here (pinned in
        # tests/test_interest_totals.py).
        # reported, or unusable (a conflict, an unmapped concept): either way not "no interest"
        if (interest.value is not None and interest.value > 0) or (
                interest.value is None and interest.reason != NOT_TAGGED):
            return missing(name, f"missing_input:st_debt+lt_debt@{y}"
                                 "(not_tagged_but_interest_expense_reported)")
```

por:

```python
    if short.reason == NOT_TAGGED and long_.reason == NOT_TAGGED and debt_interest_reported(g, y):
        return missing(name, f"missing_input:st_debt+lt_debt@{y}"
                             "(not_tagged_but_interest_expense_reported)")
```

En `src/valor/metrics/graham.py`, sustituye:

```python
from valor.metrics.blocks import _judged
```

por:

```python
from valor.metrics.blocks import _judged, debt_interest_reported
```

En `src/valor/metrics/graham.py`, sustituye:

```python
    if found.reason == NOT_TAGGED:
        interest = g.v("interest_expense_debt", y)
        # Interest read from a total of finance costs (a judgement candidate: InterestExpenseNonoperating,
        # InterestAndDebtExpense) counts as evidence of debt interest too: a total that may hold debt
        # interest cannot rule debt out, and a gap ("no lo sé") beats an assumed-zero debt. The cost: a
        # debt-free filer whose total holds other finance costs gets a gap here (pinned in
        # tests/test_interest_totals.py).
        if (interest.value is not None and interest.value > 0) or (
                interest.value is None and interest.reason != NOT_TAGGED):
            return missing(f"lt_debt@{y}", f"missing_input:lt_debt@{y}"
                                           "(not_tagged_but_interest_expense_reported)")
    return _judged(g.opt("lt_debt", y))
```

por:

```python
    if found.reason == NOT_TAGGED and debt_interest_reported(g, y):
        return missing(f"lt_debt@{y}", f"missing_input:lt_debt@{y}"
                                       "(not_tagged_but_interest_expense_reported)")
    return _judged(g.opt("lt_debt", y))
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_blocks.py tests/test_interest_totals.py tests/test_graham.py tests/test_latest.py tests/test_golden_peers.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan y `ruff` sin salida (si `NOT_TAGGED` queda sin usar en `blocks.py` o `graham.py`, `ruff` lo dirá: `NOT_TAGGED` se sigue usando en ambos).

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-6"
file = "src/valor/metrics/blocks.py"
old = "    return (interest.value is not None and interest.value > 0) or (\n        interest.value is None and interest.reason != NOT_TAGGED)"
new = "    return interest.value is not None and interest.value > 0"
tests = ["tests/test_blocks.py"]
note = "an unusable interest (a conflict) is read as no interest"

[[mutation]]
task = "p3-6"
file = "src/valor/metrics/blocks.py"
old = "    return (interest.value is not None and interest.value > 0) or (\n        interest.value is None and interest.reason != NOT_TAGGED)"
new = "    return (interest.value is not None and interest.value >= 0) or (\n        interest.value is None and interest.reason != NOT_TAGGED)"
tests = ["tests/test_blocks.py"]
note = "a zero interest counts as interest paid"

[[mutation]]
task = "p3-6"
file = "src/valor/metrics/graham.py"
old = "    if found.reason == NOT_TAGGED and debt_interest_reported(g, y):"
new = "    if found.reason == NOT_TAGGED and not debt_interest_reported(g, y):"
tests = ["tests/test_blocks.py"]
note = "Graham's liquidity test reads the guard the wrong way round"

[[mutation]]
task = "p3-6"
file = "src/valor/metrics/blocks.py"
old = "    if short.reason == NOT_TAGGED and long_.reason == NOT_TAGGED and debt_interest_reported(g, y):"
new = "    if short.reason == NOT_TAGGED and debt_interest_reported(g, y):"
tests = ["tests/test_blocks.py", "tests/test_interest_totals.py"]
note = "the financial-debt guard fires on the short-term line alone"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-6
```

Esperado: cuatro líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/metrics/blocks.py src/valor/metrics/graham.py tests/test_blocks.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "refactor(metrics): one guard for untagged debt with interest reported"
```

Esperado: ningún `failed` y `ruff` sin salida.

