# Ronda de arreglos de la revisión final del Plan 5 (rama feat/plan5-final, desde 52317e0)

- F1 (MED): `_analysable` toma la moneda del 20-F cuando la fuente primaria es la SEC (`cli.py`). Test: `test_with_the_sec_as_primary_the_figures_carry_the_currency_of_the_20f` (tests/test_esef_cli.py).
- F2 (MED): `precedence.merge` recibe `own_years` (los años de los informes ESEF, `_merged` en `cli.py`). Un año que el primario solo tiene como comparativo se toma del año propio del 20-F y sus líneas comparativas se siguen comparando (conflicto si discrepan; nunca se pierde un valor frente a un hueco). Tests: cuatro en tests/test_precedence.py y `test_a_year_the_esef_has_only_as_a_comparative_is_the_20fs_own_year`. Efecto esperado: `cross_check_years` pasa a [2020, 2021, 2022] en el mundo de pruebas (ajustados test_esef_cli y test_identity_table).
- F3 (LOW): `gaps` añade `primary_gaps` (`sec:<CIK>` o null); SKILL.md paso 3, contrato, README y decisión 0010. Tests: `test_gaps_with_the_sec_as_primary_point_to_the_gaps_of_the_20f`, `test_the_skill_sends_the_gaps_of_a_sec_primary_to_the_20f`.
- F4 (LOW): un `--sec` repetido conserva el primario guardado salvo `--primary`; `chosen_by` dice «kept from the earlier fetch (...)». Test: `test_fetching_the_20f_again_keeps_the_primary_unless_one_is_given`.
- F5 (LOW): corregidos README, decisión 0010 y SKILL.md (el ticker solo es compartido si `--ticker` es el ticker de la SEC; si no, nombra solo el 20-F). Test: `test_a_ticker_other_than_the_sec_one_names_the_20f_alone_and_the_texts_say_so`; actualizada la aserción de `test_after_sec_...`.
- F6 (LOW): README corregido (amort_other y provisions tienen candidatos IFRS; other_finance_costs ninguno; client_funds_obligations es extensión). Test: `test_the_readme_does_not_claim_ifrs_candidates_for_all_four_empty_lines`.
- F7 (LOW): `precedence.relabel_events` pasa los eventos de base de la fuente no primaria a las etiquetas del primario por `period_end`. Tests: `test_the_events_of_the_other_source_take_the_primarys_year_labels_by_period_end` y `test_the_basis_events_of_the_20f_take_the_labels_of_the_primary`.
- F8 (LOW): `refuse_isin_shape` (sec/client.py) se llama en `cmd_find` y `cmd_fetch` antes de `_sec_ready`. Test: `test_a_mistyped_isin_is_unsupported_without_the_sec_contact`.
- Todos los tests nuevos fallan con el código viejo (comprobado con git stash de src: 7 fallos en test_esef_cli).
- Mutaciones: 9 filas `p5-final`; re-ancladas 4 filas (3 de p5-14 en cli.py, 1 de p5-19 en SKILL.md) y desambiguada 1 de p5-13 (la línea unit=/currency= estaba duplicada).

Puerta, tal como se vio:
- pytest completo con VALOR_REQUIRE_GOLDEN=1: `5379 passed, 34 skipped in 519.52s (0:08:39)` (una primera pasada dio 1 failed, test_identity_table, ajustado y repetido).
- ruff: limpio.
- mutate p5-final: 9 KILLED (9 assertion); p5-13: 11 KILLED; p5-14: 26 KILLED; p5-19: 18 KILLED.
- Comprobación de anclas: 2099 filas, 0 malas.

## Segunda ronda (N1, N2, M)

- N1: `cmd_override` (también `override remove`) nombra, para una empresa `sec:` enlazada a una `lei:`, el comando `valor fetch <LEI> --sec <ticker SEC>` (`_refetch_command`); un fetch por el ticker compartido solo reharía el cruce y nunca aplicaría el override. SKILL.md paso 3 lo dice. Test: `test_an_override_on_the_20f_names_the_fetch_that_applies_it` (corre ese comando y comprueba que la serie primaria lleva el override).
- N2: `chosen_by` se conserva tal cual si ya empieza por «kept from the earlier fetch»; un solo envoltorio. Test: `test_chosen_by_is_said_once_however_often_the_20f_is_fetched_again`.
- M: `_from_comparative` ya no mezcla líneas: un año solo comparativo en el primario es el año completo del 20-F (un hueco suyo sigue siendo hueco, con su razón y fuente); el comparativo solo se compara (acuerdo o conflicto si ambos tienen valor). Docstring del módulo ajustado. Test: `test_a_comparative_year_is_the_cross_checks_whole_even_where_it_has_a_gap` (sustituye al anterior).
- Filas nuevas p5-final: 3 (total 12), todas KILLED.

Puerta: pytest completo con VALOR_REQUIRE_GOLDEN=1: `5381 passed, 34 skipped in 501.73s (0:08:21)`; ruff limpio; mutate p5-final 12 KILLED, p5-13 11 KILLED, p5-14 26 KILLED; anclas: 2102 filas, 0 malas.
