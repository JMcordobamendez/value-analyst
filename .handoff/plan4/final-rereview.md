# Re-revisión acotada — ronda final de arreglos del Plan 4

Commit revisado: `feat/plan4` (9b30a35), extraído con `git archive` en `/home/user/rr4`. Alcance: `git diff 852503d feat/plan4 -- src tests plugin evals tools docs README.md`. Solo lectura sobre el repositorio. Las sondas del revisor eran ficheros `tests/test_zz_rr*.py` dentro de la copia extraída (borrados al terminar).

## Veredicto: **APPROVED**

Recuento: **C 0 · I 0 · m 4** (todos nuevos; ninguno bloquea).

Pruebas ejecutadas: `test_check_delivery`, `test_report_e2e`, `test_interrogation*` (253 pasan, con `VALOR_REQUIRE_GOLDEN=1`); `test_run_cli`, `test_skill_*`, `test_eval_interrogation`, `test_cite_check`, `test_notecheck`, `test_note_cli` (270 pasan). La entrega honesta sobre el mundo dorado de Apple sigue dando `ok: true`. El diff de `notecheck.py` solo añade líneas: las puertas del Plan 3 no se han debilitado, y las líneas quitadas en el resto de `src` son el relevo de `TEMPLATE_TABLES`, `_anchor_left` y la duplicación de `_paragraph`/`_squash`.

## Estado de cada punto

| Punto | Estado | Comprobación |
|---|---|---|
| I-1 tablas del núcleo | **FIXED** | Quitar `graham`, quitar solo `metrics_cash`, envolver `graham` en un comentario HTML y quitar el núcleo entero (prueba del repo) dan `table_missing` tras render, check-note, render-pdf y check-pdf correctos. Las partes cortadas de una tabla se piden una a una. |
| I-2 cifras en palabras | **FIXED** (con límite aceptado) | Las dos frases de la revisión dan `number_in_words`. Se rechazan también «dos de cada tres dólares», «casi diez veces», «cien mil empleados», «cuatrocientos veinte mil millones», «decenas de miles de millones». Quedan libres «tres auditores», «los diez años», «una de las tres virtudes». Ver m-1 por lo que sigue pasando. |
| I-3 «no lo sé» con marcador ajeno | **FIXED** | `anchor_left` ya no da por retirada la frase con el marcador de la copia auditada (caso `v2`), ni el marcador una frase más allá, ni uno en un comentario, ni un valor `sostenida`. El banco usa la misma función. Ver m-2. |
| I-4 comentarios | **FIXED** (con una variante, m-3) | `as_printed` blanquea los comentarios conservando las líneas. 19 marcadores de Fisher/virtud en un comentario dan 19 `judgement_missing`; una cita de reexpresión, un encabezado y la línea de «sin veredicto» en comentario también fallan. Un comentario dentro de un bloque de tabla del motor lo para check-note (`table_changed`). |
| I-5 `--run` conserva peers, ventana y categoría | **FIXED** (parcial en `--years` y `--min-revenue-eur`, m-4) | Con `--fcf-window 7 --lynch cyclical`, la segunda llamada sin opciones conserva los valores y lo dice en `kept_from_run`. `--peers MSFT` a propósito los sustituye y solo ellos; `--lynch stalwart` sustituye la categoría y conserva la ventana. |
| I-6 banco | **FIXED** (convención) | Todos los `CASE.md` llevan una pregunta de A (señuelo en los demás casos); `prepare` rechaza un ancla ausente; README y 0008 piden sesión nueva fuera del repositorio, lectura de las trazas del analista y dicen que un pase no descarta que el analista conociera el caso. `cases.toml` sigue en el repositorio, declarado como convención. |
| m1 a m9 de la revisión final | **FIXED** | Contrato con `io`, `run_file`, `internal` y `findings.cause`; `cause` presente; ejemplo de `pdf-pages` probado contra el parser; lista de la bóveda con prueba; código duplicado unificado; veredictos ampliados. |

## Regresiones y usos inocentes

No hay regresiones. Pasan sin hallazgo en `check_template`: «Tres auditores revisaron cinco preguntas durante los diez años del análisis», «El margen de seguridad de la planta es amplio», «Graham pide un margen de seguridad en el precio», «Según «la acción estaba infravalorada por el mercado en 2020» dice la fuente», «Una oportunidad de adquisición para el rival» y «Hay millones de clientes y decenas de tiendas». «Apple está claramente infravalorada» da `verdict_in_note`.

## Inquietudes del implementador

1. **`MANDATORY_KINDS` sin reexpresiones: conforme a la especificación.** La especificación («Auditors») solo hace obligatoria la pregunta por cada *mapping override*; las lecturas de base (`basis_reading`) son una extensión del motor y las reexpresiones nunca fueron obligatorias. Las cubre `restatement_not_cited` en la entrega. El brief del auditor sigue al motor y lo dice. Sin objeción.
2. **Lista cerrada de palabras numéricas: aceptable, con huecos menores (m-1).** El diseño es coherente (unidad o escala) y no refuerza falsos positivos; los huecos son los de fracciones y unidades menores.
3. **Cambio en la prueba del contrato (campo opcional con punto buscado por su último nombre): aceptable.** Es mecánico, solo afecta a campos opcionales con punto, y el contrato lista `findings.cause`. No oculta un campo ausente: el campo se busca igualmente en el código.

## Hallazgos nuevos (todos menores)

- **m-1. Cifras en palabras que siguen pasando.** Fracciones y unidades menores: «casi un tercio de sus ventas», «la mitad de su caja», «tres cuartas partes de los ingresos», «el doble de caja que de deuda», «cuarenta y cuatro puntos básicos», «cuarenta y cuatro céntimos/centavos». Pasan check-note, check-pdf y check-delivery (reproducido: nota con «Casi un tercio de sus ventas y la mitad de su caja…» entregable). El fallo y writing.md ya lo reconocen para «la mitad». Arreglo barato: añadir `puntos? básicos?`, `c[eé]ntimos`, `centavos` a la lista de unidades, y `mitad|tercio|tercios|cuarto|cuartos|quinto|doble|triple|cuádruple` seguidos de `de (sus|la|el|los|las)` como control de fracciones (con su prueba de usos inocentes, p. ej. «la mitad del camino»). No bloquea porque la guía lo prohíbe y es una lista cerrada por decisión.
- **m-2. Un segundo marcador `no_lo_se` nuevo en la frase retirada cuenta como retirada.** Con la frase auditada «… acciones en circulación. [juicio: fisher.p01=no_lo_se]», añadir `[juicio: fisher.p02=no_lo_se]` en la misma frase da `anchor_left` verdadero (reproducido) aunque la afirmación siga entera. Cumple el arreglo propuesto («el marcador debe ser nuevo») y es una convención del motor, pero un marcador repetido o de otra clave es un añadido decorativo. Mitigación posible: exigir que el marcador nuevo sea de una clave que la frase no tuviera ya, o que la frase cambie algo más que el marcador. Documentar en 0008 si se deja.
- **m-3. Una definición de referencia de Markdown oculta lo mismo que un comentario.** `[//]: # ([juicio: fisher.p01=no_lo_se] … )` en lugar de los 19 marcadores: check-note 0, render-pdf 0, check-pdf 0, `check-delivery` **`ok: true`** y el PDF no imprime ningún punto de Fisher ni virtud (reproducido con `pdftotext`). Es la misma familia que I-4, pero requiere ocultarlo a propósito (el idioma `[//]: #` es conocido, pero un comentario HTML es lo natural), por eso es menor. Arreglo: que `as_printed` blanquee también las líneas `^\s{0,3}\[[^\]]+\]:\s` (definiciones de referencia), o que check-note las rechace con un código propio (`markup_unplaced` ya existe para algo cercano). `<div hidden>` sí se imprime en el PDF, así que no oculta nada.
- **m-4. `report-tables --run` conserva peers, ventana y categoría, pero no `--years` ni `--min-revenue-eur`.** Con `--years 5 --min-revenue-eur 50000` en la primera llamada y la orden sin opciones en la segunda, `params` vuelve a `years: 10, min_revenue_eur: "2000"` sin aviso (reproducido); `kept_from_run` solo habla de peers/ventana/categoría. SKILL.md no usa esas dos opciones en el paso 5, así que no es un camino del flujo escrito. Arreglo: incluirlas en `KEPT_PARAMS` o dar un aviso en la respuesta cuando difieran. Matiz relacionado: `--lynch stalwart` conserva una ventana FCF de 7 años de una corrida cíclica sin avisar.

## Nota sin cambio de estado

Una corrida sin `--peers` (paso 5 saltado) no tiene tabla `compare`, y check-delivery no la pide (la ruling pedía las tablas que la corrida *tiene*). La plantilla deja «Sin pares en este ejemplo». Un `peers_missing` en `Delivery.notes` sería barato; no es regresión.
