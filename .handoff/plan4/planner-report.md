# Plan 4 — informe del planificador

Plan: `docs/superpowers/plans/2026-10-30-value-analyst-plan4-skill.md` (rama `feat/plan4-plan`). 18 tareas.

## Tareas

| # | Tarea | Dónde corre |
|---|---|---|
| 1 | `judgements` en la corrida: overrides, cifras reexpresadas, lecturas de base (lo que la nota tiene que responder) | nube |
| 2 | El informe en español: `data/labels_es.toml` + `in_spanish`, `marks.LEGEND_ES` en el PDF | nube |
| 3 | ASC 606: `valor basis-reading` (cita comprobada contra el 10-K guardado, migración 3), línea de ASC 606 con lo leído, evento `M` si es retrospectivo modificado | nube |
| 4 | Regla 7 de `check-note`: marcadores `[juicio: …]` con vocabulario cerrado y los niveles A-D de sus fuentes | nube |
| 5 | Fuentes: `snapshot_excluded` (servicios de IA por dominio) y la tabla `sources` de la corrida | nube |
| 6 | Tabla `unknowns` (huecos y notas de juicio explicados) y el encabezado que viaja con su tabla vertical en el PDF | nube |
| 7 | Registro del interrogatorio I: forma, tres auditores/modelos, topes 10/2, anclas en `.audited.md`, obligatorias con turno, sin cifras en texto libre | nube |
| 8 | Registro II: pruebas (valor, cita, orden de solo lectura), rondas, resultado final calculado | nube |
| 9 | `valor interrogation`: valida todo y escribe la sección 11 como tabla del motor; `render-note` por nombre base | nube |
| 10 | `valor audit-copy`: la copia de los auditores (sin configuración, citas comprobadas en la copia) | nube |
| 11 | `valor pdf-pages` (PNG + hoja de contactos) y el registro de revisión visual `valor-review/1` | nube |
| 12 | `valor check-delivery`: plantilla completa (secciones, tablas, juicios, huecos, tablas a mano, URL desnudas, no veredicto, reexpresiones citadas) y la cadena hasta la revisión visual | nube |
| 13 | Plugin (marketplace local), `SKILL.md`, `contract.toml` y la prueba de contrato contra la CLI real | nube |
| 14 | Plantilla de la nota y guías de investigación y redacción (la plantilla rellenada pasa `check-note`) | nube |
| 15 | Tres auditores, juez, guías del interrogatorio y de la revisión visual, ejemplo de registro que el motor acepta | nube |
| 16 | Banco de pruebas del interrogatorio: cuatro casos sembrados, `prepare` y `score` sin red | nube |
| 17 | Decisión 0008 y README | nube |
| 18 | Instalación del plugin, el banco con modelos, el análisis real de EE. UU. con `expert-witness`, decisión 0009 | **máquina de Josemi** |

## Paralelismo

1 primero. Tras ella, 2, 3 y 4 a la vez (2 y 3 se unen a mano en `report.py` y `cli.py`). 5 tras 1 y 2; 6 tras 2, 3 y 5. La cadena 7 → 8 → 9 tras la 1, en paralelo con 2 a 6. Cadena 9 → 10 → 11 → 12 por `cli.py` (cada una ancla en el `set_defaults` de la anterior); 12 además tras 4, 5 y 6. 13 tras 1 a 12. 14 y 15 a la vez tras la 13. 16 tras 10, 14 y 15. 17 tras todas. 18 la última. Ficheros compartidos: `cli.py` (1, 2, 3, 5, 9-12), `report.py` (2, 3, 5, 6), `pdfreport.py` (2, 6), `interrogation.py` (7-9), y las pruebas `test_report_cli.py`, `test_report_golden.py`, `test_golden_peers.py` (2, 5, 6, en ese orden). Todas añaden filas a `tools/mutations.toml`.

## Decisiones abiertas que tomé (las 14 de «Decisiones fuera de la spec» y las de cada tarea; las que más pesan)

- Forma de un juicio en la nota: `[juicio: clave=valor; fuentes: ids; calificativos]`, vocabulario cerrado; el motor comprueba niveles, no contenido.
- Forma del registro del interrogatorio (`valor-interrogation/1`), copia de la nota interrogada (`.audited.md`), textos libres sin cifras (porque la sección 11 es tabla del motor), «no lo sé» no va al juez, resultado final calculado.
- Sección 11 como tabla del motor escrita en la corrida por `valor interrogation`; un `report-tables --run` nuevo la borra.
- La tabla `sources` como forma de «tier shown with every citation» sin tocar la sintaxis de `[cita: …]`.
- ASC 606 como lectura citada con efectos limitados (línea de la tabla y evento `M` solo en el método modificado); pregunta obligatoria también por lectura.
- Etiquetas en español en un fichero aparte, sin tocar el plan de cuentas ni su versión.
- Tercer modelo de auditor declarado `fable`; si no resuelve, la Task 18 lo cambia.
- Banco en mundo cerrado (fuentes de prueba sembradas, auditores sin web), para que los resultados sean comparables.
- Carpeta de trabajo fuera de la bóveda (`~/.local/share/valor/runs/`); la bóveda solo al entregar.
- La empresa del análisis real la elige Josemi (no financiera, 10-K, 12 años, no una de las cuatro doradas).

## Qué se prueba sin red y qué solo con el banco

- **Sin red (aquí):** todas las reglas del motor nuevas, cada una vista rechazar y con filas de mutación (104 filas tras las enmiendas, ninguna sobrevive, todas por aserción). Cada tarea se reejecutó tal como está escrita sobre una copia limpia de la cabeza: árbol final idéntico y 4695 pruebas en verde con `VALOR_REQUIRE_GOLDEN=1`; que la plantilla rellenada pasa `check-note`; que los ficheros de la skill solo nombran órdenes, opciones, campos y códigos que existen (la prueba de contrato ejecuta cada orden sobre el Apple congelado); que el ejemplo de registro lo acepta el motor; que el banco prepara los cuatro casos (cada nota pasa `check-note`, porque el fallo sembrado es invisible para él) y puntúa bien registros escritos a mano.
- **Solo con el banco y modelos (Task 18):** que los auditores encuentren el foso inventado, la cita recortada y la tendencia del año equivocado; que el juez mantenga la afirmación sólida; la calidad de la investigación; que el plugin se instala y los modelos resuelven; el análisis real.

## Enmiendas (ronda tras las revisiones A y B)

Regla del coordinador (última entrada de `.handoff/plan4/progress.md`): los 14 importantes, arreglados; los menores baratos, arreglados; el resto, aparcados con su línea en «Lo que este plan deja fuera». Cada arreglo del motor tiene su prueba vista fallar y su fila de mutación (24 filas nuevas: de 80 a 104).

| Hallazgo | Qué se hizo | Dónde |
|---|---|---|
| A-I1 fila 4 de `p4-1` rota | Arreglado: `old` y `new` sin la coma final | Task 1, paso 5 |
| A-I2 turno de la obligatoria por posición | Arreglado: `turn_of(kind, id)` con `TURN_OFFSET`; prueba de quitar el override 1 de 3; fila | Task 7 |
| A-I3 *no lo sé* / *corregida* sin cambiar la nota | Arreglado: `withdrawn_still_in_note`, `correction_not_made` (el ancla no sigue fuera de las secciones 10 y 11); pruebas; fila | Task 9 (y el banco, Task 16) |
| A-I4 cita de ASC 606 ajena al método; aviso apagado | Arreglado: `METHOD_WORDS` → `reading_quote_method`; `not_material` conserva el aviso genérico al lado; pruebas; dos filas | Task 3 |
| A-I5 fuente web sin fecha como vigente | Arreglado: sin `published` no cuenta como B/C independiente (pide «evidencia débil»); prueba; fila | Task 4 |
| A-m1 dígitos en nombres («ASC 606») | Arreglado: ejemplos en la guía y prueba del caso | Tasks 7 y 15 |
| A-m2 registro mal formado → `internal` | Arreglado: `interrogation_record`; prueba; fila | Task 9 |
| A-m3 anclas y retiradas sin mínimo | Arreglado: 12 caracteres (`anchor_too_short`), 4 palabras; pruebas; filas | Tasks 7 y 8 |
| A-m4 modelo del juez; `output` sin atar a `argv` | Modelo: arreglado (`judge.model`, `judge_model`, línea «Juez» en la tabla; fila). `argv`: aparcado | Task 7, 9; «deja fuera» |
| A-m5 nivel declarado, 10-K nunca antiguo, lista de IA corta | Aparcado | «deja fuera» |
| A-m6 ASC 606 en FY2020 | Aparcado | «deja fuera» |
| A-m7 pasos 2 que no corren los ficheros cambiados | Aparcado | «deja fuera» |
| A-m8 `test_store.py` en el «Esperado» del paso 2 | Arreglado: el texto dice que esas aserciones las corre el paso 4 | Task 3 |
| B-I1 la prueba de contrato no lee la prosa | Arreglado: `test_every_field_and_code_the_skill_names_is_in_the_contract_or_the_engine` (campos y códigos entre comillas invertidas, contra el contrato o `[vocabulary]`, este contra el fuente); órdenes ejecutadas también fallando (`issues`, `findings`, `problems`); contrato completado; fila | Task 13 |
| B-I2 `{{valor-table:interrogation}}` en el paso 7 | Arreglado: huecos `<<tras el interrogatorio: …>>` (sin cifras) para tesis, veredictos, retiradas y el marcador; prueba que renderiza la plantilla del paso 7 y pasa `check-note`; fila | Tasks 13 y 14 |
| B-I3 guardas sin prueba que las vea rechazar | Arreglado: pruebas y filas de `audit_copy_check_failed`, `audit_copy_source_missing`, `external_without_tier`, `pdf_not_checked` (ok falso y otro hash), `note_not_checked` (sin fichero y ok falso) | Tasks 10 y 12 |
| B-I4 copias dentro del análisis; juez sin confinar | Arreglado: `audit_copy_inside_analysis`; guía con `mktemp -d`, una raíz por auditor y otra para el juez (sin almacén, sin registro); juez con solo `Read`, `Grep`, `Glob` y frase de confinamiento; decisión 0008 y Task 18 dicen que el confinamiento de `Bash` es de convención y se revisan las trazas | Tasks 10, 15, 17, 18 |
| B-I5 `expected.json` y `CASE.md` al alcance | Arreglado: `prepare OUT --scratch DIR --expected FILE`, tres sitios que no se contienen (rechazado si no); `CASE.md` sin lo esperado en la carpeta del análisis; prueba; fila | Task 16 |
| B-I6 encargos con pistas; sin control | Arreglado: encargos sin los fallos sembrados ni lo esperado (prueba; fila); caso `control` (prueba; fila); `RESULTS.md` lo explica | Tasks 15 y 16 |
| B-I7 mapa de paralelismo falso | Arreglado: cadena 9 → 10 → 11 → 12 | Cabecera, «Orden y paralelismo» |
| B-I8 `valor` fuera del `PATH` | Arreglado: `export PATH=…/.venv/bin:$PATH` y `valor status` desde la sesión en el paso 1 de la Task 18; README; `SKILL.md` lo comprueba | Tasks 13, 17, 18 |
| B-I9 auditores sin instantáneas | Arreglado: `valor snapshot` en su copia e ids en `sources` (`question_sources`) | Tasks 7 y 15 |
| B-m1 cómo se leen los bloques | Arreglado: frase en «Cómo se ha comprobado» | Cabecera |
| B-m2 `find` ambiguo con salida 2 | Arreglado: sale 0, se lee `total` | Task 13 |
| B-m3 cotización y fuentes en el resumen | Arreglado: hueco en la plantilla | Task 14 |
| B-m4 la revisión visual manda tocar el motor | Arreglado: la skill solo cambia la nota; un defecto del motor queda abierto y bloquea | Task 15 |
| B-m5 `HOME` sin aislar en `prepare` | Arreglado: `HOME` y `XDG_CONFIG_HOME` vacíos | Task 16 |
| B-m6 README que se adelanta | Arreglado: «Plan 4 (engine and skill) is done; … Task 18» | Task 17 |
| B-m7 trailers en los commits | Arreglado: `-m "$TRAILERS"` en cada commit, definido en Global Constraints | Todas |
| B-m8 caso sólido débil, una ejecución | Aparcado: la Task 18 repite y añade la pregunta insistente | «deja fuera» |
| B-m9 hash de `check.json`; almacén entero en la copia | Hash: arreglado (`note_changed_since_check`; prueba; fila). Almacén: aparcado | Task 10; «deja fuera» |
| B-m10 ruta de la bóveda | Arreglado: se pregunta una vez y no se guarda | Task 13 |

Totales: 14 de 14 importantes arreglados; de 18 menores, 12 arreglados, 2 en parte (A-m4, B-m9: lo barato arreglado, el resto aparcado) y 4 aparcados (A-m5, A-m6, A-m7, B-m8).

**Réplica tras las enmiendas.** Tareas 1 a 16 aplicadas literalmente desde el Markdown del plan (`02f9c11`) sobre `git archive 1af06cd` (el código es el de `c8e64ea`; la cabeza solo añade documentos), paso a paso: en las 16 el paso 2 falló con su «Esperado» exacto, el paso 4 pasó con el suyo y `ruff` salió limpio; cada ancla apareció exactamente una vez (93 «sustituye»). Árbol final idéntico, fichero a fichero, al de redacción. Suite completa con `VALOR_REQUIRE_GOLDEN=1`: **4695 passed** en 5 min 11 s (antes 4667). `tools/mutate.py --task p4-1` a `p4-16`: **104 de 104 KILLED**, todas por aserción (4, 4, 7, 8, 5, 4, 12, 8, 7, 7, 4, 12, 5, 5, 6, 6), ninguna `SURVIVED` ni `BROKEN`.
