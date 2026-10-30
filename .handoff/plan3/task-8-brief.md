### Task 8: Tablas que caben en una página: el motor las parte

La spec (líneas 839-846) dice que ninguna tabla se parte entre páginas y que, si una no cabe ni apaisada, **la parte el motor, no la paginación**, en límites contables fijos (el balance en activo / resto, el flujo de caja en explotación / inversión / financiación), y cada parte es una tabla completa con su pie, cabecera, unidades y marcas. El spike 0004 (línea «The renderer cuts any table longer than a page into sections») lo ponía en el renderizador: **manda la spec**, porque `check-note` compara las tablas de la nota byte a byte con `report-tables` y un corte hecho después del motor no estaría en la nota. Hoy el motor entrega la tabla entera: en los datos congelados, las reexpresiones de Coca-Cola son 55 filas y su balance (29 filas y notas largas) no cabe en una página apaisada.

Decisiones fuera de la spec:

1. **Qué es «no cabe»: un presupuesto de líneas del bloque ya renderizado** (`BLOCK_BUDGET = 40`, `block_lines`): el pie, la cabecera, una línea por fila y cada nota o línea extra por su longitud (110 caracteres por línea impresa). Se midió contra WeasyPrint en una página A4 apaisada con la hoja de estilos de T14 (tablas anchas a 7 pt, DejaVu Sans): caben 43 líneas de tabla, es decir 37 filas con 3 notas; 40 deja tres líneas de margen para una nota que se parte. **Las constantes de esa hoja de estilos son las de la medida**: T14 la fija con una prueba (`test_the_page_holds_the_forty_three_lines_the_budget_was_measured_with`) y T16 comprueba el presupuesto con el PDF real de cuatro empresas (subir `BLOCK_BUDGET` a 60 hace fallar `check-pdf` en Coca-Cola).
2. **Cortes en límites contables cuando se puede:** `SECTION_ENDS` (balance tras `total_assets`; flujo de caja tras `sbc`, `cfi` y `cff`; resultados tras `ebit` y `net_profit_attrib`). Si una sección sola no cabe, se corta por filas; las reexpresiones se cortan entre líneas (los años de una misma línea no se separan).
3. **Nombres `<tabla>_<n>`** solo cuando hay más de una parte; una tabla que cabe conserva su nombre y sus bytes (los informes que ya cabían no cambian). El orden del informe se mantiene por el nombre base (`table_base`). Cada parte numera sus notas desde 1 y el pie de la última lleva las líneas de cierre (`Sin dato en ningún año`, ASC 606...), que se cuentan en el peso de todas las partes (lado seguro).
4. **Solo se parten** `accounts_*`, `metrics_*` y `restatements`, que son los que crecen con los datos. `summary_figures`, `market`, `graham`, `latest_*`, `compare` y `metrics_stability` tienen un tamaño acotado por el motor; si alguna llegase a no caber, `check-pdf` (T15) la rechaza y se parte entonces.
5. **`restatements_table` pasa a `restatements_tables`** (devuelve un diccionario, vacío si no hay reexpresiones). Los tests que usaban el nombre viejo pasan por un ayudante `restated_one`.

**Files:**
- Create: `tests/test_report_paging.py`
- Modify: `src/valor/report.py`, `tests/test_report.py`, `tests/test_report_golden.py`, `tests/test_chart_closure.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `report.Notes`, `report.table`, `report.figure`.
- Produces: `report.paged(name, caption, header, rows, extra=(), ends=(), text_columns=()) -> dict[str, str]`, `report.block_lines(block: str) -> int`, `report.table_base(name: str) -> str`, `report.restatements_tables(accounts) -> dict[str, str]`, `BLOCK_BUDGET`, `SECTION_ENDS`, y `Row = Callable[[Notes], list[str]]`. `report_tables` devuelve las partes en el orden de su tabla base. T9 (run.json) y T14 (PDF) tratan todos los nombres de tabla como cadenas `[a-z0-9_]+` sin suponer cuáles existen.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Primero se cambia el nombre de la función en las pruebas existentes (el ayudante `restated_one` se define más abajo):

```bash
sed -i 's/\brestatements_table(/restated_one(/g' tests/test_report.py
```

Fichero `tests/test_report_paging.py`:

```python
"""Tables that do not fit one page are cut by the engine into parts, each a complete table."""

import re

from test_report import cell, full_analysis, graham_stub, latest_stub

from valor.report import (
    BLOCK_BUDGET,
    TABLE_ORDER,
    accounts_tables,
    block_lines,
    paged,
    report_tables,
    restatements_tables,
    table_base,
)

HEADER = ["Línea", "2023"]


def plain(label, note=None):
    """A row that points to a footnote of its own when it has a note."""
    def build(notes):
        return [label, "1,0 ✓" + (f" [{notes.ref(note)}]" if note else "")]
    return build


def labels(block):
    return [x.split("|")[1].strip() for x in block.splitlines() if x.startswith("| ")][1:]


def test_a_table_that_fits_is_one_table_with_its_own_name():
    out = paged("t", "Cuenta (M)", HEADER, [plain(f"r{i}") for i in range(10)], ["Nota final"])
    assert list(out) == ["t"]
    assert out["t"].startswith("<!-- valor-table:t -->\n**Cuenta (M)**\n")
    assert out["t"].endswith("- Nota final\n<!-- /valor-table:t -->")


def test_a_table_with_no_rows_is_still_one_table():
    assert list(paged("t", "Cuenta (M)", HEADER, [])) == ["t"]


def test_a_long_table_is_cut_into_complete_parts_that_keep_the_rows_in_order():
    rows = [plain(f"r{i}") for i in range(90)]
    out = paged("t", "Cuenta (M)", HEADER, rows)
    assert list(out) == ["t_1", "t_2", "t_3"]
    assert [labels(b) for b in out.values()] == [
        [f"r{i}" for i in range(0, 37)], [f"r{i}" for i in range(37, 74)], [f"r{i}" for i in range(74, 90)]]
    assert all(block_lines(b) <= BLOCK_BUDGET for b in out.values())
    assert [b.splitlines()[1] for b in out.values()] == [
        "**Cuenta (M) — parte 1 de 3**", "**Cuenta (M) — parte 2 de 3**", "**Cuenta (M) — parte 3 de 3**"]
    assert all("| Línea | 2023 |" in b for b in out.values())  # every part has its header


def test_the_parts_are_cut_at_the_boundary_when_the_sections_fit():
    rows = [plain(f"r{i}") for i in range(45)]
    out = paged("t", "Cuenta (M)", HEADER, rows, ends=(20,))
    assert [len(labels(b)) for b in out.values()] == [20, 25]


def test_a_section_too_long_on_its_own_is_cut_by_rows():
    out = paged("t", "Cuenta (M)", HEADER, [plain(f"r{i}") for i in range(45)], ends=(44,))
    assert [len(labels(b)) for b in out.values()] == [37, 8]


def test_the_notes_weigh_and_each_part_numbers_its_own():
    rows = [plain(f"r{i}", note=f"reason {i}") for i in range(30)]
    out = paged("t", "Cuenta (M)", HEADER, rows)
    assert len(out) > 1 and all(block_lines(b) <= BLOCK_BUDGET for b in out.values())
    second = out["t_2"].splitlines()
    first_row = next(x for x in second if x.startswith("| r"))
    assert first_row.endswith("| 1,0 ✓ [1] |") and any(
        x.startswith("- [1] reason ") for x in second)  # numbered again from one
    kept = [x for b in out.values() for x in re.findall(r"^- \[\d+\] (reason \d+)$", b, re.M)]
    assert kept == [f"reason {i}" for i in range(30)]  # every note in exactly one part


def test_a_long_note_weighs_by_its_length():
    block = "| a |\n|---|\n| b |\n- [1] " + "x" * 300
    assert block_lines(block) == 2 + 1 + 1 + 3  # caption, header, row, 306 characters in three lines


def test_the_closing_lines_go_in_the_last_part_only():
    out = paged("t", "Cuenta (M)", HEADER, [plain(f"r{i}") for i in range(60)], ["Nota final"])
    assert [b.count("- Nota final") for b in out.values()] == [0, 1]
    assert all(block_lines(b) <= BLOCK_BUDGET for b in out.values())


def test_the_closing_lines_count_toward_the_page_of_the_part_that_carries_them():
    out = paged("t", "Cuenta (M)", HEADER, [plain(f"r{i}") for i in range(37)], ["x" * 300])
    assert len(out) == 2 and all(block_lines(b) <= BLOCK_BUDGET for b in out.values())  # 37 rows fit alone


def test_the_name_of_a_part_has_the_table_it_belongs_to_for_its_base():
    assert [table_base(n) for n in ("accounts_bs", "accounts_bs_2", "restatements_10", "latest_ltm")] == [
        "accounts_bs", "accounts_bs", "restatements", "latest_ltm"]
    assert not any(re.search(r"_\d+$", name) for name in TABLE_ORDER)


def line(item, label, statement, values, flags=(), detail=None):
    return {"line_item": item, "label": label, "statement": statement, "unit": "currency",
            "values": {y: cell(v) | ({"flags": list(flags), "detail": detail or {}} if flags else {})
                       for y, v in values.items()}}


def big_balance(n=45):
    """A balance of ``n`` lines whose total assets is the 20th."""
    lines = [line("total_assets" if i == 19 else f"b{i}", f"Linea {i}", "bs",
                  {"2022": 1_000_000 * (i + 1), "2023": 2_000_000 * (i + 1)}) for i in range(n)]
    return {"company": "Synth", "currency": "USD", "fiscal_years": [2022, 2023], "lines": lines}


def test_a_balance_too_tall_for_a_page_is_cut_after_total_assets():
    tables = accounts_tables(big_balance())
    assert list(tables) == ["accounts_is", "accounts_bs_1", "accounts_bs_2", "accounts_cf"]
    assert labels(tables["accounts_bs_1"])[-1] == "Linea 19" and len(labels(tables["accounts_bs_1"])) == 20
    assert labels(tables["accounts_bs_2"])[0] == "Linea 20"
    assert tables["accounts_bs_2"].splitlines()[1] == (
        "**Balance (millones de USD, salvo por acción) — parte 2 de 2**")


def restated(n):
    detail = {"original_value": "500000", "original_document": "10-K 2021", "restated_in": "10-K 2023"}
    lines = [line(f"r{i}", f"Reexpresada {i}", "is" if i < 30 else "bs", {"2022": 1_000_000 + i},
                  flags=("restated",), detail=detail) for i in range(n)]
    return {"company": "Synth", "currency": "USD", "fiscal_years": [2022], "lines": lines}


def test_a_long_list_of_restatements_is_cut_between_lines_and_none_is_lost():
    assert restatements_tables({"currency": "USD", "fiscal_years": [2022], "lines": []}) == {}
    tables = restatements_tables(restated(60))
    assert list(tables) == ["restatements_1", "restatements_2"]
    assert all(block_lines(b) <= BLOCK_BUDGET for b in tables.values())
    assert [x for b in tables.values() for x in labels(b)] == [f"Reexpresada {i}" for i in range(60)]
    assert list(restatements_tables(restated(5))) == ["restatements"]


def test_the_years_of_one_restated_line_stay_in_one_part():
    detail = {"original_value": "500000", "original_document": "A", "restated_in": "B"}
    years = {str(y): 1_000_000 * (y - 2018) for y in range(2019, 2024)}
    lines = [line(f"r{i}", f"Reexpresada {i}", "is", years, flags=("restated",), detail=detail)
             for i in range(16)]  # 80 rows, 5 per line: a cut at the budget would fall inside a line
    tables = restatements_tables({"currency": "USD", "fiscal_years": list(range(2019, 2024)),
                                  "lines": lines})
    assert len(tables) == 3
    shown = [set(labels(b)) for b in tables.values()]
    assert not (shown[0] & shown[1]) and not (shown[1] & shown[2])
    assert all(len(labels(b)) % 5 == 0 for b in tables.values())


def test_the_parts_come_in_the_order_of_the_table_they_belong_to():
    args = (full_analysis(), {**big_balance(), "lines": big_balance()["lines"] + restated(60)["lines"]},
            graham_stub(), latest_stub(), None)
    order = list(report_tables(*args))
    assert [table_base(n) for n in order] == sorted((table_base(n) for n in order),
                                                    key=TABLE_ORDER.index)
    assert order[order.index("accounts_bs_1") + 1] == "accounts_bs_2"
    assert order.index("restatements_1") == order.index("accounts_cf") + 1
```

En `tests/test_report.py`, sustituye:

```python
            "market": market_table(analysis), "restatements": restated_one(accounts)}
```

por:

```python
            "market": market_table(analysis), **restatements_tables(accounts)}
```

En `tests/test_report.py`, sustituye:

```python
    balance = accounts_tables(accounts)["accounts_bs"]
    assert f"Marketable securities, non-current ({reason})" in balance  # a whole line of gaps is still said
```

por:

```python
    balance = "\n".join(text for name, text in accounts_tables(accounts).items()
                        if table_base(name) == "accounts_bs")  # the balance may come in two parts
    assert f"Marketable securities, non-current ({reason})" in balance  # a whole line of gaps is still said
```

En `tests/test_report.py`, sustituye:

```python
    accounts, _ = real
    text = restated_one(accounts)
    assert re.search(
```

por:

```python
    accounts, _ = real
    text = "\n".join(restatements_tables(accounts).values())  # a long list comes in parts
    assert re.search(
```

En `tests/test_report.py`, sustituye:

```python
    summary_figures,
    window_label,
)
```

por:

```python
    summary_figures,
    table_base,
    window_label,
)
```

En `tests/test_report.py`, sustituye:

```python
    restatements_table,
```

por:

```python
    restatements_tables,
```

En `tests/test_report.py`, sustituye:

```python
def accounts_stub():
```

por:

```python
def restated_one(accounts):
    """The one table of restatements, or None when nothing was restated."""
    tables = restatements_tables(accounts)
    assert list(tables) in ([], ["restatements"])
    return tables.get("restatements")


def accounts_stub():
```

En `tests/test_report_golden.py`, sustituye:

```python
from valor.report import TABLE_ORDER, spanish
```

por:

```python
from valor.report import BLOCK_BUDGET, TABLE_ORDER, block_lines, spanish, table_base
```

En `tests/test_report_golden.py`, sustituye:

```python
        assert [n for n in TABLE_ORDER if n in answer["order"]] == answer["order"]
```

por:

```python
        assert sorted(answer["order"], key=lambda n: TABLE_ORDER.index(table_base(n))) == answer["order"]
```

En `tests/test_report_golden.py`, sustituye:

```python
    balance = report[0]["KO"]["tables"]["accounts_bs"]
```

por:

```python
    tables = report[0]["KO"]["tables"]
    balance = tables["accounts_bs_1"] + tables["accounts_bs_2"]  # too tall for one page: two parts
```

En `tests/test_report_golden.py`, añade al final:

```python
def parts_of(answer, base):
    return [answer["tables"][n] for n in answer["order"] if table_base(n) == base]


def test_no_table_of_a_real_report_is_taller_than_a_page_and_the_long_ones_come_in_parts(report):
    for name in ("AAPL", "KO"):
        answer = report[0][name]
        for base in ("accounts_is", "accounts_bs", "accounts_cf", "restatements", "metrics_returns",
                     "metrics_cash", "metrics_solidity", "metrics_growth", "metrics_per_share"):
            assert all(block_lines(b) <= BLOCK_BUDGET for b in parts_of(answer, base)), (name, base)
    apple, coca = report[0]["AAPL"], report[0]["KO"]
    assert len(parts_of(apple, "accounts_bs")) == 1  # 29 lines and 3 notes: one page
    first, second = parts_of(coca, "accounts_bs")  # 29 lines and notes that wrap: two
    assert first.count("\n| ") and "| Total assets |" in first and "| Total assets |" not in second
    assert "parte 1 de 2" in first.splitlines()[1] and "parte 2 de 2" in second.splitlines()[1]
    restated = parts_of(coca, "restatements")
    assert len(restated) >= 2  # 55 restated figures
    rows = [x for b in restated for x in b.splitlines() if re.match(r"\| .* \| \d{4} \| ", x)]
    assert len(rows) == 55
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_report_paging.py tests/test_report.py tests/test_report_golden.py 2>&1 | tail -8
```

Esperado: `3 errors` de recogida: `ImportError: cannot import name 'restatements_tables' from 'valor.report'` en `test_report.py` y en `test_report_golden.py`, y `... 'BLOCK_BUDGET'` en `test_report_paging.py`.

- [ ] **Step 3: Implementar**

En `src/valor/report.py`, sustituye:

```python
from collections.abc import Collection, Iterable, Sequence
```

por:

```python
from collections.abc import Callable, Collection, Iterable, Sequence
```

En `src/valor/report.py`, sustituye:

```python
def accounts_tables(accounts: dict[str, Any]) -> dict[str, str]:
    years = [str(y) for y in accounts["fiscal_years"]]
    out = {}
    for name, statement, title in STATEMENTS:
        notes, rows, omitted = Notes(), [], []
        shown = [line for line in accounts["lines"] if line["statement"] == statement]
        for line in shown:
            cells = [line["values"].get(y) for y in years]
            if all(c is None or c["value"] is None for c in cells):
                omitted.append(_omitted_name(line["label"], cells))
                continue
            kind = UNIT_KIND[line["unit"]]
            rows.append([line["label"], *(figure(c, kind, notes) for c in cells)])
        extra = [f"Sin dato en ningún año: {'; '.join(omitted)}"] if omitted else []
        if statement == "is":  # the balance and the cash flow do not measure revenue
            check = accounts.get("share_count_check", "ok")
            if check != "ok":  # the ✓ of a per-share line would overstate it
                extra.append(SPLIT_WARNING.format(check=clean(check)))
            extra += asc606_extra(int(y) for y in years)
        out[name] = table(name, f"{title} ({_units(accounts, shown)})", ["Línea", *years], rows,
                          notes, extra)
    return out
```

por:

```python
def _line_row(label: str, cells: Sequence[dict[str, Any] | None], kind: str) -> Row:
    return lambda notes: [label, *(figure(c, kind, notes) for c in cells)]


def accounts_tables(accounts: dict[str, Any]) -> dict[str, str]:
    years = [str(y) for y in accounts["fiscal_years"]]
    out = {}
    for name, statement, title in STATEMENTS:
        rows, ends, omitted = [], [], []
        shown = [line for line in accounts["lines"] if line["statement"] == statement]
        for line in shown:
            cells = [line["values"].get(y) for y in years]
            if all(c is None or c["value"] is None for c in cells):
                omitted.append(_omitted_name(line["label"], cells))
                continue
            rows.append(_line_row(line["label"], cells, UNIT_KIND[line["unit"]]))
            if line.get("line_item") in SECTION_ENDS[name]:
                ends.append(len(rows))
        extra = [f"Sin dato en ningún año: {'; '.join(omitted)}"] if omitted else []
        if statement == "is":  # the balance and the cash flow do not measure revenue
            check = accounts.get("share_count_check", "ok")
            if check != "ok":  # the ✓ of a per-share line would overstate it
                extra.append(SPLIT_WARNING.format(check=clean(check)))
            extra += asc606_extra(int(y) for y in years)
        out |= paged(name, f"{title} ({_units(accounts, shown)})", ["Línea", *years], rows, extra,
                     ends)
    return out
```

En `src/valor/report.py`, sustituye:

```python
def restatements_table(accounts: dict[str, Any]) -> str | None:
    """One row per restated figure, with the original value and the two reports; ``None`` if no
    figure was restated. What the record does not give is ``—`` with a footnote, like anywhere."""
    notes, rows, shown = Notes(), [], []
    for line in accounts["lines"]:
        kind = UNIT_KIND[line["unit"]]
        scale, places, _ = KINDS[kind]
        for year in sorted(line["values"], key=int):
            cell = line["values"][year]
            if "restated" not in (cell.get("flags") or ()) or cell.get("value") is None:
                continue
            shown.append(line)
            detail = cell.get("detail") or {}
            original = detail.get("original_value")
            as_printed = detail.get("original_as_printed")
            if original is None and detail.get("original_basis_unknown") and as_printed is not None:
                # the engine could not tell the per-share basis: the figure as the old report printed it
                value = Decimal(str(as_printed))
                original_text = (f"{spanish(value / scale, places)} "
                                 f"{mark_of(value, Status.OFFICIAL, (BASIS_UNKNOWN,))} "
                                 f"[{notes.ref('original_basis_unknown')}]")
            elif original is None:
                original_text = f"{NO_VALUE} [{notes.ref('original_value_not_recorded')}]"
            else:
                value = Decimal(str(original))
                original_text = f"{spanish(value / scale, places)} {mark_of(value, Status.OFFICIAL, ())}"
            rows.append([
                line["label"], year, original_text, figure(cell, kind, notes),
                clean(detail["original_document"]) if detail.get("original_document")
                else f"{NO_VALUE} [{notes.ref('original_document_not_recorded')}]",
                clean(detail["restated_in"]) if detail.get("restated_in")
                else f"{NO_VALUE} [{notes.ref('restated_in_not_recorded')}]"])
    if not rows:
        return None
    extra = ["Original: el valor del primer informe en que aparece; vigente: el del informe más "
             "reciente, con su marca"]
    return table("restatements",
                 f"Cifras reexpresadas ({_units(accounts, shown)})",
                 ["Línea", "Año", "Original", "Vigente", "Informe original", "Reexpresado en"],
                 rows, notes, extra, text_columns=(4, 5))
```

por:

```python
def _restated_row(line: dict[str, Any], year: str, cell: dict[str, Any]) -> Row:
    def row(notes: Notes) -> list[str]:
        kind = UNIT_KIND[line["unit"]]
        scale, places, _ = KINDS[kind]
        detail = cell.get("detail") or {}
        original = detail.get("original_value")
        as_printed = detail.get("original_as_printed")
        if original is None and detail.get("original_basis_unknown") and as_printed is not None:
            # the engine could not tell the per-share basis: the figure as the old report printed it
            value = Decimal(str(as_printed))
            original_text = (f"{spanish(value / scale, places)} "
                             f"{mark_of(value, Status.OFFICIAL, (BASIS_UNKNOWN,))} "
                             f"[{notes.ref('original_basis_unknown')}]")
        elif original is None:
            original_text = f"{NO_VALUE} [{notes.ref('original_value_not_recorded')}]"
        else:
            value = Decimal(str(original))
            original_text = f"{spanish(value / scale, places)} {mark_of(value, Status.OFFICIAL, ())}"
        return [
            line["label"], year, original_text, figure(cell, kind, notes),
            clean(detail["original_document"]) if detail.get("original_document")
            else f"{NO_VALUE} [{notes.ref('original_document_not_recorded')}]",
            clean(detail["restated_in"]) if detail.get("restated_in")
            else f"{NO_VALUE} [{notes.ref('restated_in_not_recorded')}]"]
    return row


def restatements_tables(accounts: dict[str, Any]) -> dict[str, str]:
    """One row per restated figure, with the original value and the two reports; nothing if no
    figure was restated. What the record does not give is ``—`` with a footnote, like anywhere. A
    long list is cut between lines (never inside the years of one line) into parts that fit a page."""
    rows, ends, shown = [], [], []
    for line in accounts["lines"]:
        before = len(rows)
        for year in sorted(line["values"], key=int):
            cell = line["values"][year]
            if "restated" not in (cell.get("flags") or ()) or cell.get("value") is None:
                continue
            shown.append(line)
            rows.append(_restated_row(line, year, cell))
        if len(rows) > before:
            ends.append(len(rows))
    if not rows:
        return {}
    extra = ["Original: el valor del primer informe en que aparece; vigente: el del informe más "
             "reciente, con su marca"]
    return paged("restatements", f"Cifras reexpresadas ({_units(accounts, shown)})",
                 ["Línea", "Año", "Original", "Vigente", "Informe original", "Reexpresado en"],
                 rows, extra, ends, text_columns=(4, 5))
```

En `src/valor/report.py`, sustituye:

```python
        notes = Notes()
        rows = [[label, *(figure(analysis["series"][group][key].get(y), kind, notes)
                          for y in years)] for key, label, kind in rows_def]
        extra = []
        if name == "metrics_per_share" and guard:
            extra.append(SHARES_WARNING.format(guard=clean(guard)))
        if name in REVENUE_TABLES:
            extra += asc606_extra(int(y) for y in years)
        out[name] = table(name, f"{title} ({unit})", ["Métrica", *years], rows, notes, extra)
    return out
```

por:

```python
        rows = [_line_row(label, [analysis["series"][group][key].get(y) for y in years], kind)
                for key, label, kind in rows_def]
        extra = []
        if name == "metrics_per_share" and guard:
            extra.append(SHARES_WARNING.format(guard=clean(guard)))
        if name in REVENUE_TABLES:
            extra += asc606_extra(int(y) for y in years)
        out |= paged(name, f"{title} ({unit})", ["Métrica", *years], rows, extra)
    return out
```

En `src/valor/report.py`, sustituye:

```python
    restated = restatements_table(accounts)
    if restated is not None:
        built["restatements"] = restated
    if comparison is not None:
        built["compare"] = compare_table(comparison)
    return {name: built[name] for name in TABLE_ORDER if name in built}
```

por:

```python
    built.update(restatements_tables(accounts))
    if comparison is not None:
        built["compare"] = compare_table(comparison)
    rank = {base: i for i, base in enumerate(TABLE_ORDER)}
    return dict(sorted(built.items(), key=lambda item: rank[table_base(item[0])]))
```

En `src/valor/report.py`, sustituye:

```python
# ---- the accounts and the metrics, line by years ---------------------------------------------
```

por:

```python
# ---- tables that fit one page ----------------------------------------------------------------

Row = Callable[[Notes], list[str]]  # a row of a table, given the footnotes of the part it lands in
# A table is cut when its block takes more lines than this. A landscape A4 page holds 43 lines of the
# size the PDF prints tables at (measured: 37 rows with 3 notes, 31 rows with 10), so 40 leaves a
# margin for a note that wraps.
BLOCK_BUDGET = 40
BLOCK_OVERHEAD = 2  # the caption, and the gap before the notes
NOTE_CHARS = 110  # characters of a note per printed line
# The lines after which an accounting statement may be cut: the balance into assets and the rest, the
# cash flow into operating, investing and financing, the income statement at EBIT and at the profit.
SECTION_ENDS: dict[str, tuple[str, ...]] = {
    "accounts_is": ("ebit", "net_profit_attrib"), "accounts_bs": ("total_assets",),
    "accounts_cf": ("sbc", "cfi", "cff")}


def table_base(name: str) -> str:
    """``accounts_bs_2`` is the second part of ``accounts_bs``: the name the order is kept by."""
    return re.sub(r"_\d+$", "", name)


def text_lines(text: str) -> int:
    return max(1, -(-len(text) // NOTE_CHARS))


def block_lines(block: str) -> int:
    """The lines a rendered table takes on a page: the caption, the header, one per row, and each
    note or extra line at the length it is printed at."""
    return BLOCK_OVERHEAD + sum(1 if line.startswith("| ") else text_lines(line) if line.startswith("- ")
                                else 0 for line in block.splitlines())


def paged(name: str, caption: str, header: Sequence[str], rows: Sequence[Row],
          extra: Sequence[str] = (), ends: Collection[int] = (),
          text_columns: Collection[int] = ()) -> dict[str, str]:
    """The table, or its parts when it would not fit one page: each part a complete table with its
    caption (``— parte i de n``), header and its own footnotes, numbered again. ``ends`` are the
    numbers of rows after which a fixed boundary falls: the parts are cut there if they can be, by
    rows if a section alone is too long. ``extra`` closes the last part. Parts are named
    ``<name>_1``, ``<name>_2``..."""

    def render(part: Sequence[Row], label: str, text: str, closing: Sequence[str]) -> str:
        notes = Notes()
        cells = [row(notes) for row in part]
        return table(label, text, header, cells, notes, closing, text_columns)

    def fits(part: Sequence[Row]) -> bool:  # the extra lines counted in every part: on the safe side
        return block_lines(render(part, name, caption, extra)) <= BLOCK_BUDGET

    units, start = [], 0
    for stop in sorted({*ends, len(rows)}):
        if stop > start:
            units.append(rows[start:stop])
            start = stop
    parts: list[list[Row]] = []
    current: list[Row] = []
    for unit in units:
        if fits([*current, *unit]):
            current += unit
            continue
        if current:
            parts.append(current)
            current = []
        if fits(unit):
            current = list(unit)
            continue
        for row in unit:  # a section too long on its own is cut by rows
            if current and not fits([*current, row]):
                parts.append(current)
                current = []
            current.append(row)
    if current:
        parts.append(current)
    if len(parts) <= 1:
        return {name: render(rows, name, caption, extra)}
    return {f"{name}_{i}": render(part, f"{name}_{i}", f"{caption} — parte {i} de {len(parts)}",
                                  extra if i == len(parts) else ())
            for i, part in enumerate(parts, start=1)}


# ---- the accounts and the metrics, line by years ---------------------------------------------
```

El cierre del gráfico de líneas (`tests/test_chart_closure.py`) clasifica cada línea según quién la lee. Ahora el informe nombra `cfi` y `cff` para cortar el flujo de caja, así que dejan de ser «solo soporte».

En `tests/test_chart_closure.py`, sustituye:

```python
    "cfi": ("support", ("cf_net_change",)),
```

por:

```python
    "cfi": ("metric", ("cf_net_change",)),  # the report cuts the cash flow after it
```

En `tests/test_chart_closure.py`, sustituye:

```python
    "cff": ("support", ("cf_net_change",)),
```

por:

```python
    "cff": ("metric", ("cf_net_change",)),  # the report cuts the cash flow after it
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_report_paging.py tests/test_report.py tests/test_report_cli.py tests/test_report_golden.py tests/test_golden_peers.py tests/test_chart_closure.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "BLOCK_BUDGET = 40"
new = "BLOCK_BUDGET = 400"
tests = ["tests/test_report_paging.py"]
note = "no table is ever cut, whatever its height"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "            if line.get(\"line_item\") in SECTION_ENDS[name]:\n                ends.append(len(rows))\n"
new = ""
tests = ["tests/test_report_paging.py"]
note = "a statement is cut by rows, not at its accounting boundary"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "\"accounts_bs\": (\"total_assets\",)"
new = "\"accounts_bs\": (\"total_liabilities\",)"
tests = ["tests/test_report_paging.py"]
note = "the balance is cut after the wrong line"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "extra if i == len(parts) else ()"
new = "extra"
tests = ["tests/test_report_paging.py"]
note = "the closing lines are repeated in every part"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "text_lines(line) if line.startswith(\"- \")"
new = "1 if line.startswith(\"- \")"
tests = ["tests/test_report_paging.py"]
note = "a long note counts as one line"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "NOTE_CHARS = 110"
new = "NOTE_CHARS = 1100"
tests = ["tests/test_report_paging.py"]
note = "a note weighs one line however long it is"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "return block_lines(render(part, name, caption, extra)) <= BLOCK_BUDGET"
new = "return block_lines(render(part, name, caption, ())) <= BLOCK_BUDGET"
tests = ["tests/test_report_paging.py"]
note = "the closing lines do not count toward the page"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "        if len(rows) > before:\n            ends.append(len(rows))\n"
new = ""
tests = ["tests/test_report_paging.py"]
note = "a restated line is cut between its years"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "key=lambda item: rank[table_base(item[0])]"
new = "key=lambda item: rank.get(item[0], 0)"
tests = ["tests/test_report_paging.py"]
note = "the parts of a table jump to the top of the report"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-8
```

Esperado: nueve líneas `KILLED (assertion)`, ninguna `SURVIVED` ni `BROKEN`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/report.py tests/test_report.py tests/test_report_golden.py tests/test_chart_closure.py tests/test_report_paging.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): the engine cuts the tables that would not fit a page"
```

Esperado: ningún `failed` y `ruff` sin salida.

