# Revisión de la Task 7 (plan 3): `latest_balance` y `latest_market`

Rango revisado: `ad1972e..d4cbf7d` (rama `feat/plan3-t7`). Revisor: ciego, solo diff + brief + spec + código de alrededor.

## Veredictos

- **Cumplimiento del brief: CUMPLE.** Las dos tablas, el orden, las cinco decisiones, las interfaces y los seis ficheros son los del brief; el texto de código y de pruebas coincide con el del brief. La única desviación (re-anclar la fila de la tarea 14) está justificada y su intención sigue intacta.
- **Calidad: CHANGES (pequeño).** Ninguna cifra es incorrecta y no hay defecto en el código de producción. Hay un comportamiento especificado y cableado en la tabla nueva que ninguna prueba guarda (mutante superviviente) y varios huecos menores. El arreglo del Important es una prueba y una fila de mutación.

Hallazgos: **0 Critical, 1 Important, 4 Minor.**

## Qué he verificado (y cómo)

- Pruebas dirigidas (`test_report`, `test_report_golden`, `test_golden_latest`, `test_golden_peers`, `test_report_cli`, `test_golden_tables`): 182 pasan.
- Suite completa con `VALOR_REQUIRE_GOLDEN=1`: **2487 passed** (coincide con el informe). `ruff check`: limpio. `git status` del worktree: limpio al terminar. Nota de entorno: `/tmp` (tmpfs de 3,9 G) se llenó por ejecuciones de otras sesiones y rompió mi primer intento; la corrida buena usó `PYTEST_DEBUG_TEMPROOT` bajo `/var/tmp/rev7` (borrado después). Las mutaciones se corrieron en una copia, no en el worktree.
- `tools/mutate.py --task p3-7` (en copia): las 8 filas mueren, 7 por aserción y 1 por `StopIteration` como dice el brief.
- Anclas de `tools/mutations.toml`: 804 filas, cada `old` aparece exactamente una vez (script propio).
- Fila re-anclada de la tarea 14 («the net debt row never shows net cash»): el cambio es solo añadir `, ("leases"` a `old` y a `new`. Apunta a la misma línea (`metrics_solidity`, `report.py:335`) con la misma mutación (`net_millions` -> `millions`). La corrí aparte: **KILLED (assertion)**. Intención intacta. La fila nueva p3-7 usa `("current_ratio"` y es única de `BALANCE_ROWS` (`report.py:530`).
- Commit: identidad noreply y trailers correctos.

## Comprobación a mano contra los hechos congelados (cachés doradas, cotización 2026-10-20)

Precios que puse yo: AAPL 250, KO 70, WMT 100 (MU no tiene informe intermedio). Cifras de los `companyfacts` de la caché, no del motor.

| Empresa | Celda | Mostrada | A mano |
|---|---|---|---|
| AAPL | Capitalización | 3.648.545,0 | 250 x 14.594.180.000 (portada del 10-Q, 2026-07-17) |
| AAPL | Deuda financiera | 84.344,0 | CP 1.997 + deuda corriente 11.007 + no corriente 71.340 |
| AAPL | Liquidez | 62.399,0 | caja 39.544 + valores corrientes 22.855 |
| AAPL | VE ajustado interim | 3.670.490,0 | 3.648.545 + 84.344 - 62.399 |
| AAPL | PER LTM | 28,3x | 3.648.545 / 128.930 (112.010 + 101.464 - 84.544) |
| AAPL | VE/EBIT LTM | 23,7x | 3.670.490 / 154.859 |
| AAPL | Rentab. FCF LTM | 3,7 % | 136.683 / 3.670.490 |
| AAPL | Ratio corriente / Activo total | 1,0x / 383.266,0 | 149.818 / 149.326; 383.266 |
| AAPL | Desfase | 3,8 meses | 115 días / 30,4375 |
| KO | Capitalización | 301.173,8 | 70 x 4.302.482.418 |
| KO | PER LTM | 22,0x | 301.173,8 / 13.701 (13.107 + 3.924 - 3.330) |
| KO | Deuda financiera | 43.808,0 | 250 + 4.493 + 39.065 |
| KO | Ratio corriente / Activo total | 1,4x / 104.217,0 | 30.390 / 22.378; 104.217 |
| KO | Liquidez, VE, VE/EBIT, rentab. | `—` con motivo | `MarketableSecurities` 2.737 es un concepto ambiguo (corriente o no) para el motor: hueco honesto, el mismo motivo que el `market` anual, y la tabla no imprime «Balance del…» |
| WMT | Deuda financiera | 50.411,0 | 10.479 + 3.470 + 36.462 |
| WMT | Liquidez | 11.529,0 | caja 11.529 (sin valores corrientes: nota «tratada como 0») |
| WMT | VE ajustado interim | 838.817,6 | 793.374,6 + 50.411 + minoritarios 6.268 + redimibles 293 - 11.529 |
| WMT | VE con arrendamientos | 845.649,6 | + 880 + 5.952 (arrendamientos financieros) |
| WMT | Rentab. FCF LTM | 1,6 % | 13.509 / 845.649,6 |
| WMT | VE/EBIT, PER | 26,0x / 35,9x | 838.817,6 / 32.280; 793.374,6 / 22.076 |
| WMT | Desfase | 2,7 meses | 81 días / 30,4375 |
| MU | (ninguna) | sin `latest_*`, `latest_note` de una línea | el último informe es un 10-K: correcto |

Más comprobaciones:
- El VE interim usa el balance interim (la línea «Balance del 2026-06-27 (desfase de 3,8 meses respecto al precio)» lo dice) y la fecha de cotización es la misma que la de `market` (mismo `quote` en `cmd_report_tables`).
- Numerador y denominador salen de periodos coherentes: LTM = ejercicio + acumulado - acumulado previo, y el balance es el del cierre del acumulado. PER = capitalización / beneficio LTM (no usa BPA ni la guarda de por acción, y es correcto que no la repita: la capitalización es precio x recuento de portada).
- Ninguna ratio sale de un hueco o de un cero supuesto sin su marca o su motivo: los ceros supuestos llevan nota «tratada como 0: …» (AAPL: minoritarios, arrendamientos; WMT: liquid_investments, marketable_current; `capex_intangibles[ltm]` en el rendimiento). Un EV <= 0 se anota «(EV <= 0)» (la regex reconoce `adjusted_ev` y `ev_with_leases`).
- Arrendamientos y decisión 0005: probé en una copia un interim con `lt_debt` de concepto `LongTermDebtAndCapitalLeaseObligations` y líneas de arrendamiento etiquetadas: `ev_with_leases == adjusted_ev`, marca J y nota `leases_inside_debt`; con arrendamientos fuera de la deuda, `ev_with_leases = adjusted_ev + arrendamientos` (970 -> 990). Coherente. El numerador (CFO - capex, sin principal) es el par consistente de la spec 486-492.
- Etiquetas: «VE ajustado, balance intermedio (M)», «VE con arrendamientos, balance intermedio (M)», «VE / EBIT (últimos doce meses)» no reutilizan ninguna etiqueta anual con otra cifra. «Capitalización (M)» sí se repite, pero con la misma cifra (comprobado en AAPL, KO y WMT).
- Signos y unidades: «Caja neta 10,0» para deuda neta negativa (probado), millones con un decimal, porcentajes con `%`.

## Hallazgos

### Important

**I1. CONFIRMADO. El aviso «el precio es anterior al balance» de `latest_market` no lo guarda ninguna prueba.** `src/valor/report.py:565-566` pasa `[cell for _, cell in ev_based]` a `_price_line` para que detecte la nota `price_before_balance`. Si alguien lo cambia por `[]`, ninguna prueba falla: lo corrí como mutante contra `test_report`, `test_report_golden`, `test_golden_peers` y `test_golden_latest` y **SOBREVIVE**. Escenario real: una cotización guardada de 2026-06-01 con el 10-Q del 2026-06-27; el motor marca `price_before_balance` en el VE interim (lo comprobé con AAPL: sale «Precio: cotización del 2026-06-01; el precio es anterior al balance (price_before_balance)» y «desfase de -0,9 meses»), y un cableado roto lo perdería en silencio. Es justo «el VE interim con la fecha de cotización correcta y diciéndolo»; en el interim es más probable que en el anual porque el balance es reciente.
Arreglo (comprobado en copia: pasa con el código actual y falla con el mutante), en `tests/test_report.py`:

```python
def test_a_price_older_than_the_interim_balance_is_said_under_the_ltm_ratios():
    latest = latest_stub()
    latest["market"]["adjusted_ev"] = interim_cell(1_030_000_000) | {"notes": ["price_before_balance"]}
    text = latest_market_tables(latest, market_world())["latest_market"]
    assert ("- Precio: cotización del 2026-10-20; precio dado a mano; sin contrastar con otra fuente; "
            "el precio es anterior al balance (price_given_by_hand, price_not_checked, "
            "price_before_balance)") in text
```

y una fila `p3-7` en `tools/mutations.toml` con `old = "                          [cell for _, cell in ev_based]),\n             *_balance_lines(ev_based)]"` y `new = "                          []),\n             *_balance_lines(ev_based)]"` (única en el fichero), `tests = ["tests/test_report.py"]`.

### Minor

**M1. Las pruebas doradas no fijan el VE, la deuda ni la liquidez interim de ninguna empresa real, y la de Apple lee el VE de la propia tabla.** `tests/test_report_golden.py:213-222`: `ev = number(leases_ev[1]) * M` y solo se afirma `ev > cap`, contra el principio del docstring de `test_golden_latest.py` («never read from the engine»). `grep` de 84344, 62399, 3670490, 43808, 50411 en `tests/`: cero resultados. Mutante en la copia (`latest.py`, `"adjusted_ev": ev` desplazado +1.000 M): **sobrevive** a los tests dorados y de informe, y **muere** con `tests/test_latest.py` (sintético). O sea, el motor está guardado, pero el informe sobre datos reales no. Además Walmart (la única empresa con arrendamientos reales distintos de cero, minoritarios y capital temporal) no tiene ninguna aserción sobre `latest_market` (en Apple `ev_with_leases == adjusted_ev`, así que no distingue). Propuesta: afirmar con literales de la caché las filas `| Deuda financiera | 84.344,0 ✓ [1] |`, `| Liquidez | 62.399,0 ✓J [2] |` y el VE = `spanish((cap + 84.344 M - 62.399 M) / M, 1)`; y una prueba de WMT con 50.411, 11.529, +6.561 de minoritarios y capital temporal y +6.832 de arrendamientos (880 + 5.952).

**M2. La etiqueta del rendimiento no dice qué FCF es.** `report.py:538` «Rentabilidad FCF sobre VE con arrendamientos (últimos doce meses)» usa `fcf_before_split` (CFO - capex total, sin estimar mantenimiento), mientras que las filas anuales «Rentabilidad FCF sobre VE ajustado con arrendamientos (5 años)» usan el FCF normalizado con capex de mantenimiento estimado (marca E). Un lector puede comparar 2,8 % con 3,7 % como si fueran el mismo flujo. La tabla `latest_ltm` sí lo llama «FCF antes de la separación». Sugerencia: añadir «(FCF antes de la separación)» a la etiqueta o una línea de nota. No cambia ninguna cifra.

**M3. «Acciones (M)» no dice la fecha del recuento.** La spec (441-446) pide imprimir la fecha del recuento junto a la de cotización. `latest["market"]["shares"]["detail"]["as_of"]` existe (AAPL: 2026-07-17, KO: 2026-04-28) y la tabla no lo usa; con el recuento de KO a 175 días de la cotización, sin pasar los 183 de aviso, el lector no lo sabe. La tabla `market` anual tampoco lo imprime, así que es un hueco heredado, pero esta es la primera tabla que imprime el recuento.

**M4. La tabla no imprime el precio ni la ventana del LTM.** El brief dice que `latest_market` «lleva el precio y la fecha de la cotización»; la salida fijada solo trae la línea de procedencia («Precio: cotización del …») sin la cifra, y el título no dice qué doce meses son (están en `latest_ltm`). Con la salida del brief no hay incumplimiento, pero para una tabla «a precio de hoy» conviene la cifra del precio o una referencia a la tabla `market`.

**M5. (Informativo, ya diferido en la decisión 4 del brief.)** Las marcas J siguen sin explicación en estas tablas: KO «Deuda financiera 43.808,0 ✓J» no dice por qué es J, y un interim tipo Micron mostraría «VE con arrendamientos» idéntico a «VE ajustado» con J y sin la nota `leases_inside_debt`. Es el mismo comportamiento que las tablas anuales y lo recoge «Lo que no sé» (Plan 4). Sin acción en esta tarea.

## Pruebas que pasarían sin la función

- `test_the_interest_cover_of_every_year_...` pasa sin la función por diseño (fija lo que ya existe); las dos filas de mutación que añade la matan, comprobado.
- El resto falla sin la función (importan `latest_market_tables`, `BALANCE_ROWS`, `LATEST_MARKET_ROWS` o buscan las claves `latest_balance` y `latest_market`). `test_the_report_has_a_row_for_every_figure...` es una guarda de deriva de claves útil (falla si el motor añade una cifra sin fila).
- Mutantes propios añadidos que mueren: quitar la guarda `available`, `_gap` sin motivo, quitar la fila de acciones, cambiar el tipo del PER, fecha del título desde otra fuente, sacar el rendimiento de la línea de balance. Solo sobrevive el de I1.

## Ficheros

- Código: `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t7/src/valor/report.py` (528-575)
- Pruebas: `.../tests/test_report.py`, `.../tests/test_report_golden.py` (203-262), `.../tests/test_golden_latest.py`, `.../tests/test_golden_peers.py`
- Mutaciones: `.../tools/mutations.toml` (fila re-anclada de la tarea 14 y las 8 de p3-7)

## Re-revisión ronda 1

Rango revisado: `d4cbf7d..079948d` (HEAD del worktree `plan3-t7`). Revisor ciego: diff, hallazgos previos, spec y código de alrededor. Todo lo que sigue lo he ejecutado yo, no está tomado del informe.

### Veredicto por hallazgo

| Hallazgo | Estado | Verificación |
|---|---|---|
| I1 (aviso `price_before_balance` sin guardar) | **FIXED** | Mutante `[cell for _, cell in ev_based]` -> `[]` en una copia limpia de HEAD: **muere** y lo mata justo `test_a_price_older_than_the_interim_balance_is_said_under_the_ltm_ratios` (1 failed, 123 passed en `test_report.py`). Sin esa prueba, el mismo mutante sobrevivía (ronda anterior). La fila `p3-7` nueva está anclada una sola vez (incluye la línea de M3 que viene detrás) y `mutate --task p3-7` la da por KILLED (assertion). |
| M1 (VE/deuda/liquidez interim sin cifras reales fijadas) | **FIXED** | (a) Mutante simple (`replace(ev, value=ev.value + 1_000_000_000)`, conserva `detail`) y mutante de la fila (`calc(...)+1.000 M`): ambos **mueren** en `test_apple_ltm_ratios_are_the_hand_calculation_on_the_interim_balance_sheet`. (b) Mutantes extra sobre `metrics/market.py`: quitar minoritarios, quitar capital temporal y quitar arrendamientos de `ev_with_leases` mueren los tres en el test nuevo de Walmart. (c) Las cifras fijadas coinciden con los `companyfacts` de las cachés (ver abajo). El VE de Apple ya no se lee de la tabla: se calcula como `cap/M + 84.344 - 62.399`. |
| M2 (etiqueta del rendimiento) | **FIXED** | «Rentabilidad FCF antes de la separación sobre VE con arrendamientos (últimos doce meses)». Es el mismo término que usa la fila «FCF antes de la separación» de `latest_ltm` (`report.py:479`) y que el motor llama `fcf_before_split` (CFO - capex total, sin estimar mantenimiento): no se confunde con las filas anuales (FCF normalizado). Coherente con la spec (486-492): numerador sin principal de arrendamientos sobre el VE que cuenta los arrendamientos. Etiqueta cambiada de forma consistente en `report.py`, 3 sitios de `test_report.py`, 3 de `test_report_golden.py` y la fila de mutación existente (anclada, KILLED). |
| M3 (fecha del recuento de acciones) | **FIXED** | Línea «Acciones: recuento de la portada del <as_of>» justo debajo de la línea de precio («su fecha se imprime junto a la de cotización», spec 441-446; «portada» = la del último 10-K/10-Q, como dice la spec para SEC). Fijada en el pin sintético, en AAPL (2026-07-17, coincide con la portada del 10-Q de la caché) y en KO (2026-04-28, coincide con el 10-Q presentado el 2026-04-30). Mutantes que mueren: quitar la línea (fila nueva), sustituir la fecha por una constante (la mata KO), invertir la condición. M3 era hueco heredado en la tabla anual `market`: sigue sin tocarse, fuera de alcance. |
| M4, M5 | aparcados | Sin cambios, como se pidió. |

### Cifras fijadas contra los `companyfacts` de las cachés (comprobadas a mano)

- AAPL (10-Q 2026-06-27): papel comercial 1.997 + deuda corriente 11.007 + no corriente 71.340 = **84.344**; caja 39.544 + valores corrientes 22.855 = **62.399** (los 84.118 de valores no corrientes se excluyen bien). Recuento de portada 14.594.180.000 a 2026-07-17.
- WMT (10-Q 2026-07-31): deuda a corto 10.479 + corriente 3.470 + no corriente 36.462 = **50.411**; caja **11.529** y ningún `MarketableSecurities` corriente (la nota «tratada como 0» es cierta); minoritarios **6.268**, capital redimible **293**, arrendamientos financieros 880 + 5.952 (los operativos 1.714 + 14.798 se dejan fuera, como pide la spec para US GAAP).
- WMT FCF LTM: CFO 41.565 (FY) + 19.710 - 18.352 = 42.923; capex 26.642 + 14.181 - 11.409 = 29.414; FCF = **13.509**. Coincide con el numerador del test.

### Puerta completa, sin regresión

- Suite con `VALOR_REQUIRE_GOLDEN=1`: **2489 passed** (2487 + las 2 pruebas nuevas), 0 fallos.
- `ruff check -q .`: limpio.
- `tools/mutate.py --task p3-7`: las 11 filas KILLED (10 por aserción, 1 por `StopIteration`, la de la cobertura de intereses, como ya era).
- `anchors.py HEAD`: 807 filas, 0 malas.
- `git status` del worktree: limpio tras la suite y tras `mutate`. Mutantes propios, en una copia fuera del worktree (borrada, igual que el directorio temporal).

### Hallazgo nuevo

**M6 (Minor, CONFIRMADO). La rama «sin fecha de recuento no se imprime la línea» no la guarda ninguna prueba.** `src/valor/report.py:569`: `[...] if count_date else []`. Mutante `if count_date` -> `if True` **sobrevive** a `test_report`, `test_report_golden`, `test_golden_latest`, `test_golden_peers`, `test_report_cli` y `test_latest_cli` (188 passed). Escenario real: una empresa con 10-Q pero sin recuento de portada (`shares` = `missing_input:shares(cover_share_count_not_available)`, que existe y `test_report_cli` ya recorre) saldría con la nota «Acciones: recuento de la portada del None». Lo contrario (quitar la defensa `or {}`) sí lo mata `test_report_tables_gives_every_table_in_order_and_the_same_bytes_twice`, así que solo falta fijar la salida. Arreglo (comprobado en copia: pasa con el código actual y falla con el mutante) en `tests/test_report.py`:

```python
def test_without_a_share_count_there_is_no_count_date_line():
    latest = latest_stub()
    latest["market"]["shares"] = cell(None, reason="missing_input:shares(cover_share_count_not_available)")
    text = latest_market_tables(latest, market_world())["latest_market"]
    assert "Acciones: recuento" not in text
```

y una fila `p3-7` con `old = "if count_date else []),"` / `new = "if True else []),"` (única en `report.py`), `tests = ["tests/test_report.py"]`. No cambia ninguna cifra ni el código de producción; no bloquea.

Observación sin acción: la prueba de Walmart usa `D(7_933_746_000)` como recuento «de la portada»; la portada dice 7.933.746.241. A una cifra decimal (millones) las dos dan lo mismo (793.374,6) y la prueba es determinista, pero el literal está redondeado a miles; si algún día cambia el precio, el redondeo de una cifra podría diferir en la última cifra.

### Resumen

- Cumplimiento: **CUMPLE** (I1, M1, M2, M3 arreglados como se pidió; M4 y M5 sin tocar, como se pidió).
- Calidad: **APPROVE** con un Minor nuevo (M6, una prueba y una fila). Hallazgos nuevos: 0 Critical, 0 Important, 1 Minor.
