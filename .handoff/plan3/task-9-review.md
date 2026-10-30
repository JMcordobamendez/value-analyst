# Task 9 review (feat/plan3-t9, 899c39a..ec725f4)

Verdict, spec compliance: **CUMPLE**
Verdict, quality: **CHANGES** (0 Critical, 2 Important, 7 Minor)

## What I checked and found right

- The five new files, the `cli.py` hunks, `conftest.py` and the 18 `p3-9` rows are byte-identical to the code blocks of the brief (diffed programmatically: 0 differing lines in `references.py`, `runfile.py`, `run_support.py`, both test files; `mutations.toml` additions equal the brief's toml block).
- `pytest tests/test_references.py tests/test_run_cli.py`: 38 passed. `tools/mutate.py --task p3-9`: 18 KILLED (16 assertion, 2 `KeyError`), 0 survived, `git status` clean afterwards. `ruff check -q .`: silent. `tests/test_report_cli.py`, `test_report_golden.py`, `test_mutate.py`: 90 passed.
- Reference values vs tables, on a fresh Apple world (237 ids, 345 gap values): for each of the 1,075 numeric cells of `accounts_*`, `metrics_*`, `metrics_stability`, `market`, `latest_*` and `summary_figures`, the cell text (footnote stripped) is the reference `text` minus its unit, same rounding, sign ("Caja neta"), `<0,1` and mark. The only reference texts not found as a table cell are `graham.*` (counts) and `avg.roce.full` / `avg.roic.full` (no table prints a full-window average). For all 237 ids, `spanish(value/scale)` is inside `text`; 0 mismatches.
- A figure without value: `resolve` raises `reference_without_value` with the engine reason for every gap I tried (series year, `avg.roic.full`, `latest.balance.*` without balance, `market.*` with no stored quote: reason `quote_not_stored`). A `value` of `"0"` is not treated as missing, which is right.
- Ambiguity: on Apple only `dps`, `eps_diluted` and `shares_diluted` are ambiguous bare names; all three are refused with the id list. `year_required`, `year_not_applicable`, `year_not_available` behave as the brief says.
- Marks and notes: marks (`✓J`, `✓EJ`, `QEJ`, `✓RM`...) are in `mark` and in `text`; the cell footnotes (`tratada como 0: ...`, `calculada: 9M − 6M`, `usa una cifra calculada ...`) are in `caveats` with the table's wording.
- Determinism: built the world in three separate processes with `PYTHONHASHSEED` 1, 2, 3; the run files are byte-identical once the data-dir prefix of `text_path` is normalised. References are sorted; `documents` sorted by id.
- Secrets: no e-mail-like match (`valor.redact._EMAIL`) in the 329 KB Apple run; no `User-Agent`, `Bearer`, `apikey`. The only `@` are `line@year` footnotes. `Document.detail`, `raw_path` and `sha256` of the raw bytes are not copied.
- Atomic write: temp + `os.replace`; a failed replace never touches the target (see M1 for the leftover).
- Snapshots survive and a run of another company is refused with exit 1 and the file untouched (both tests are real: their mutants are killed).

## Important

### I1. Nothing ties the references to the table cells, so the foundation claim rests on 8 spot checks (CONFIRMED)

The brief's own sentence ("el texto de una cifra es la celda de la tabla más su unidad") is true today (above), but the kind/unit of most ids is typed again in `references.py` instead of read from the table builders, and the tests only pin revenue, net profit, EPS, price, `per`, `fcf_yield_ltm`, `shares`, `net_debt`. I applied hand mutants in a copy of the worktree; every one of these passes 38/38:

- `src/valor/references.py:138` yields `"pct"` -> `"times"` (`fcf_yield_adjusted_last5` would read `0,0x Q`).
- `references.py:135-136` `market_cap` `"millions"` -> `"plain"`; `ev_*` `"millions"` -> `"plain"`.
- `references.py:128` averages `"pct"` -> `"times"`; `references.py:132` stability `"pct"` -> `"times"`.
- `references.py:35` `LATEST_KIND = {}` (every quarter/ytd margin reads as millions: `32,6` instead of `32,6 % ✓`).
- `references.py:36` `"latest.ytd"` renamed (Apple has a ytd block; no test asks for an `latest.ytd.*` id), and the `prior` side dropped from `("current", "prior", "change")`.
- `_entry` storing `value` rounded to an integer (`Decimal(...).quantize(Decimal("1"))`: `avg.roce.last5` value `0.587...` -> `"1"`). `check-note` (Task 11) tolerance is computed from `value`/`scale`, so a wrong stored value is the worst case, and no test of this task reads a small `value`.

Fix: add one crosswalk test on `aapl_world`. I wrote it in the copy (`/var/tmp/rev9/wt/tests/test_crosswalk_rev.py`, not in the worktree) and it kills the yield, market_cap, EV, price_book, stability, averages, `LATEST_KIND`, change-kind and line-kind mutants; the `LATEST_KIND.get(key, "millions")` default for LTM is an equivalent mutant. Core of it: collect every table cell (`re.sub(r"\s*\[\d+\]", "", cell).strip()`), and for each reference except `graham.*` and `avg.*.full` require `text` with ` M USD`/` M acc.`/` USD` removed to be in that set. Add: for every id with a value, `spanish(Decimal(value)/Decimal(scale), places)` is in `text`; `any(i.startswith("latest.ytd.") ...)` on Apple.

### I2. `--run` replaces any file that is not a run, including the Markdown note (CONFIRMED)

`src/valor/cli.py:658-669` (`_guard_run_path`) and `runfile.py:72-83` (`load_run`): a path whose content is not valid JSON is "garbage" and is rewritten. The note and its run sit in the same folder with the same stem (`<note>.md` / `<note>.json`), and the spec's commands take both paths (`check-note <note.md> <run.json>`). Run: `main(["report-tables","AAPL","--years","10","--run","<dir>/Apple.md"])` on a file holding `# Mi nota ...` -> exit 0, the file is now `{"format": "valor-run/1", ...}`; the hours of prose are gone. Brief decision 2 was written for "basura, formato viejo", not for a human document.
Fix: in `cmd_report_tables`, refuse (`usage`) a `--run` that does not end in `.json`, and make the guard refuse to replace a file that is not parseable JSON; keep replacing JSON that is not a run (that is what `test_a_file_that_is_not_a_run_is_replaced` locks, with `x.json`). Add a test with a `.md` file whose bytes stay unchanged.

## Minor

### M1. Atomic write is untested and leaves a fixed-name temp file (CONFIRMED for the leftover; concurrency PLAUSIBLE)
`runfile.py:64-69`. Replacing `tmp.write_text(...); os.replace(tmp, path)` by a direct `path.write_text(...)` survives all 38 tests, so "whole or not at all" has no test (the brief's review criteria name it). With `--run` pointing at a directory the command exits with `{"error": "io"}` but leaves `adir.tmp` behind. The temp name is `<name>.tmp` for everybody, so two simultaneous runs on one path write the same temp file. Fix: `tempfile.NamedTemporaryFile(dir=path.parent, delete=False)` (or `os.getpid()` in the name) with cleanup in `except`, and a test that makes `os.replace` raise and checks the previous file is intact and no temp remains.

### M2. An exact id silently beats a namespace-less alias (CONFIRMED on Apple)
`references.py:176-178`. `market.market_cap` and `market.ev_with_leases` are full ids of the annual market table and also the alias (minus `latest.`) of `latest.market.market_cap` / `latest.market.ev_with_leases`. `resolve(refs, "market.ev_with_leases", None)` returns the annual `3.693.735,0 M USD QJ`; the interim figure is only reachable by its full id, and a writer who drops `latest.` as the module docstring allows gets a real but different number, with no `ambiguous_reference`. Low odds, but the guarantee is "an ambiguous bare name is refused". Fix: when `name` is an exact id and also the suffix of other ids, return both (so it is refused), or forbid aliases that contain a dot.

### M3. Decision 7's headline is wider than what is built (CONFIRMED)
"Toda cifra que una tabla del motor imprime se puede citar" is false for: the Graham table figures (`per3`, `price_book`, `revenue_eur`, `current_ratio`, `long_term_debt`, `net_current_assets`, `eps_avg_*`; `build_references` receives `graham` but reads only the five counts), the `Original` column of `restatements`, and the whole `compare` table with `--peers`. In the other direction `avg.roce.full` / `avg.roic.full` are quotable but printed in no table, so a reader cannot check them in the note. It fails closed (a note citing them hits rule 6), so not blocking; reword decision 7 or add the ids in a later task, and say which.

### M4. Table-level provenance does not reach the reference (PLAUSIBLE)
`caveats` is only what `figure()` footnotes. What the tables say in their foot lines is lost: the quote date and `price_before_balance` (`_price_line`), the balance-sheet lag (`_balance_lines`), the years a window average really used (`window_label`: the table says `ROCE medio (3 años)` when there are three, the reference label is `ROCE medio (last5)`), the BPA year of the PER and the EBIT year of EV/EBIT (`PER (BPA 2025)` in the table, label `per` in the reference), ASC 606 / split-check / per-share-guard warnings. Labels of market ratios, yields, stability and Graham ids are raw keys (`per`, `fcf_yield_adjusted_last5`). The note keeps the engine tables with their foot lines, so this is not a leak, but a sentence built from the `text` alone says "PER 33,5x Q" with nothing else. Suggest `label` from the tables' own labels and a `window`/`years` field.

### M5. Untested edges of `runfile` (CONFIRMED by surviving mutants)
- `load_run`'s format check: replacing `run.get("format") != RUN_FORMAT` by `False` survives; the only "not a run" case tested is invalid JSON.
- `document_id` fallback (`doc-<sha12>`), a missing text file (`text_sha256: None`), `documents` ordering, `check_path`: no test (Apple has one filing with an accession).
- `params` with non-default values: the test only has `lynch: None`/`fcf_window: None`; replacing `args.lynch` by `None` survives.
- `snapshots_of` returns `list(x)` of whatever is there: a run file with `"snapshots": "abc"` is rewritten with `['a','b','c']`; a file with the right `format` and `company_id` but no `snapshots` key raises `KeyError` (swallowed to `[]`, ok) but a file with `format` and snapshots and no `company_id` keeps its snapshots under a new company while the guard calls it "not a run". Validate `isinstance(list)` and each entry a dict.

### M6. No test that the run file carries no User-Agent / e-mail (CONFIRMED absence; run is clean today)
`redact.py` promises to keep the User-Agent out of everything "printed, stored or raised"; `write_json` bypasses `redact` and the Apple world has no User-Agent configured, so the check could not fail. Today nothing copies it (verified above), but later tasks add web URLs and snapshots to the same file. Add a world run with `VALOR_SEC_USER_AGENT="Name x@y.test"` set and assert the string and the e-mail regex find nothing in the file. Also `text_path` is an absolute path of the local data dir (it exposes the user's home layout and makes a copied run in a scratch directory point back at the original; Task 13 reads it as is).

### M7. Small things
- `test_the_run_file_holds_the_tables_exactly_as_printed` hard-codes `"valor 0.1.0; chart "`; it breaks at the next version bump for no reason.
- `test_without_run_nothing_is_written_and_the_answer_has_no_run_key` asserts only the missing key; `tmp_path` is unused, the "nothing is written" half is not checked.
- README line 30 lists `report-tables` without `--run` (the brief does not list the README, so not a deviation).

## Task-compliance notes

- No deviation from the brief found; the report's claims (TDD red = collection errors, 38 tests, 18 KILLED, ruff clean) all reproduced.
- Report line "full suite 2540 passed": see the last line of this file.
  I did not reproduce it: I started the full suite, stopped it at about 11 % (no failure so far) because it takes far longer than the review, and instead ran the affected files (38 + 90 passed, above). `/tmp` was full during the review, so scratch work and `PYTEST_DEBUG_TEMPROOT` were under `/var/tmp` (the worktree is untouched: `git status` empty).
- Nothing was modified in the worktree. Ad-hoc mutants and the crosswalk test lived in a copy at `/var/tmp/rev9/wt`.

---

# Re-revisión ronda 1

Revisado: worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t9fix`, HEAD `e1a1b37` (rango `f099ab8..e1a1b37`, 4 commits). Revisor: rerev9. Los experimentos (pruebas ad hoc, mutantes a mano, `mutate`) se hicieron en copias de `git archive HEAD` bajo `/home/josemi/.cache/va-pt/rerev9`, borrada al terminar; el worktree queda con `git status` limpio.

## Veredictos

- **Cumplimiento de la ronda 1: CUMPLE.** I1, I2, M1, M5 y M6 están corregidos; N1 y N2 (de la revisión de la Tarea 10) y la clave presente pero `null` también. M2, M3, M4 y M7 siguen aparcados, sin tocar, como se acordó.
- **Calidad: APPROVED** (0 críticos, 0 importantes, 2 menores nuevos de estilo/mensaje y 1 nota fuera de la ronda).

## Puerta reproducida

| Comprobación | Resultado |
|---|---|
| `pytest -q` con `VALOR_REQUIRE_GOLDEN=1`, en el worktree | 2764 passed (12 min 40 s, con la máquina cargada por otras revisiones); el informe decía 2763 antes de la prueba de modo |
| `ruff check -q .` | sin salida |
| `tools/mutate.py --task p3-9` (copia idéntica de HEAD, `--root`) | 40 KILLED (38 assertion, 2 error), 0 SURVIVED/BROKEN |
| `tools/mutate.py --task p3-10` (idem) | 36 KILLED (31 assertion, 5 error), 0 SURVIVED/BROKEN; "the file loses its mode" ya muere |
| `anchors.py HEAD` | `rows 944 bad 0` |
| `git status` del worktree | limpio (`src/` de las copias de `mutate` comparado con el original: sin restos) |

El informe del implementador dice "35 filas" de `p3-10`; yo cuento 36 (31 + 5). Es solo una cuenta distinta: todas mueren.

## Estado por hallazgo

| Hallazgo | Estado | Comprobación |
|---|---|---|
| I1 nada ata las referencias a las celdas | **FIXED** | Las tres pruebas nuevas pasan y las nueve filas nuevas de `p3-9` (rendimientos, capitalización, VE, medias, estabilidad, `LATEST_KIND = {}`, `ytd` renombrado, lado `prior`, valor redondeado) mueren, es decir, los mismos mutantes de mano de mi revisión. Probé tres más fuera de las filas: cambiar los ratios de `times` a `pct` muere; cambiar la unidad `per_share` por `currency` y la del precio sobreviven, pero son equivalentes (`unit_text` solo distingue `"shares"`; cualquier otra cadena de `unit` da el mismo texto) |
| I2 `--run` sustituye lo que no es una corrida | **FIXED** | Reproducido: `--run <dir>/Apple.md` sobre una nota existente (`# Mi nota ...`) da `usage` (salida 1) y la nota queda byte a byte igual, con el mismo `mtime`. Lo mismo con `Apple.MD`, `Apple`, `Apple.txt`, `Apple.md.bak`, `.json` y `a.json.md`. Una nota con nombre `.json` (o un `.json` binario, vacío, roto o con BOM) da `run_file` y queda intacta. Un enlace simbólico `link.json` -> `real.md` da `run_file` y ni la nota ni el enlace cambian. Un JSON de otro formato (`valor-run/0`, lista, objeto) se reescribe |
| M1 escritura atómica | **FIXED** | No queda `.tmp` fijo en ningún camino: éxito, reescritura (solo `r.json`), `os.replace` que falla (por la CLI: `io`, el fichero viejo intacto), `--run` sobre una carpeta `adir.json`, padre que es un fichero, `KeyboardInterrupt` en `os.replace`. Cuatro hilos escribiendo 150 veces cada uno sobre el mismo fichero con un lector concurrente: el lector nunca ve un fichero a medias y al acabar solo queda `r.json`. El modo 0640 de un fichero existente se conserva por la CLI. Mutante de mano quitando el `chmod` del fichero nuevo: muere. Mutante con `prefix="."`/`suffix=""` (el temporal pierde el nombre del fichero) sobrevive, pero es equivalente: el nombre sigue siendo único |
| M5 bordes de `runfile` | **FIXED** | Mutantes de mano contra las pruebas nuevas, todos muertos: la guarda sin comprobar `format`, `snapshots` sin comprobar los elementos (`[{"id":"x"}, "y"]`), `load_run` sin validar `snapshots`, `references` aceptando `null`. Las filas de `p3-9` cubren `format` de `load_run`, `document_id`, `text_sha256`, el orden de `documents`, `params` (`lynch`) y los snapshots de un JSON que no es corrida. `company_id` ausente, `None`, lista o diccionario da `run_of_another_company` y el fichero queda intacto |
| M6 sin prueba de User-Agent | **FIXED** | La prueba no es vacía: `config.py:59` lee `VALOR_SEC_USER_AGENT` y, al copiar `ctx.config.sec_user_agent` a `params` en una copia, la prueba falla (con otras dos). `text_path` queda absoluto, aceptado: no provoca ningún fallo que yo haya visto |
| N1 corrida de otra empresa sin `order`/`tables`/`references` | **FIXED** | Reproducido con cuatro combinaciones (sin `order`, sin `tables`, sin `references`, sin `order` ni `tables`) más la corrida completa de otra empresa: `run_of_another_company`, salida 1, fichero byte a byte igual, sin temporales. Una corrida dañada de esta empresa se reescribe conservando sus `snapshots` (prueba). La lectura del JSON crudo no tiene efectos laterales que yo haya encontrado |
| N2 llave de más pegada a una referencia buena | **FIXED** | Por la CLI sobre Apple: `{{valor:line.revenue:2023}}}`, `{{{valor:...}}`, `{{{valor:...}}}`, `{{{{valor:...}}}}` y `{{valor:...}}}}` dan un solo `malformed_reference` en su línea, `render_failed`, nota intacta. Sin regresiones: dos referencias pegadas, con coma, en líneas seguidas, entre paréntesis, en negrita y en una celda de tabla se renderizan (código 0) y volver a renderizar no cambia la nota |
| Clave presente pero `null` o de otro tipo | **FIXED** | `references`, `tables`, `order` con `None`, `3`, `"x"`, `[]` o `{}` (según el tipo esperado) dan `run_file` por `render-note` y `check-note`, y la nota queda intacta. `{}`/`[]` del tipo correcto se aceptan, como debe ser |

## Hallazgos nuevos

### Menores

**R1. Los dos mensajes nuevos de `--run` están en castellano y todos los demás de la CLI en inglés.** CONFIRMADO (`grep` de `src/valor`: son los únicos). `src/valor/cli.py:682-683` y `689-690`; dos pruebas fijan el texto (`"no es un fichero de ejecución"`). No rompe nada, pero `run_of_another_company` y el resto del vocabulario de errores del mismo comando salen en inglés. Si es intencionado (el informe lo dice), basta con anotarlo en el README; si no, pasarlos al inglés y cambiar las dos aserciones.

**R2. Mensaje y comentario de la guarda ya no describen lo que ocurre.** CONFIRMADO. (a) `cli.py:687`: "a folder is the write's own error", pero con `--run adir.json` el error lo da `snapshots_of` antes de escribir (`run_file`, "cannot be read (Is a directory)"), no la escritura (`io`); el resultado es seguro, solo el comentario y el código de error cambiaron. (b) Un fichero con modo 000 dice "no es JSON legible", cuando la causa es el permiso. Cosmético; sin efecto en la integridad de ningún fichero.

### Nota (fuera de esta ronda)

**R3. `check-note` y `snapshot` siguen dando `internal` con una corrida dañada en claves que no están en `NOTE_KEYS`.** CONFIRMADO con una corrida a mano que tiene las tres claves y nada más: `check-note` da `internal` con `'engine'` (`notecheck.py:191` lee `run["engine"]` y `run["as_of"]`); `snapshots.py:136` lee `run["snapshots"]`. Los ficheros que escribe `build_run` llevan siempre todas las claves, así que solo ocurre a mano. Es la misma clase que la clave `null`, pero de otra tarea; no bloquea. Si se quiere cerrar, ampliar `NOTE_KEYS` (o una lista aparte para `check-note`).

## Notas

- La prueba `test_the_run_file_must_be_a_json_file` crea `Apple.md` inexistente y comprueba que no se crea; la protección de una nota que ya existe se apoya además en la guarda de "no es JSON", y esa tiene su propia prueba. Las dos capas matan sus mutantes (`if False:` y `if True:`).
- Los `.tmp` de nombre fijo que quedan en el repositorio (`snapshots.py:114`, `http.py:190`) son de otras tareas y no entran en M1.
- Temp root `/home/josemi/.cache/va-pt/rerev9` borrado.
