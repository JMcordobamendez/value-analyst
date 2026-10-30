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

1 primero. Tras ella, 2, 3 y 4 a la vez (2 y 3 se unen a mano en `report.py` y `cli.py`). 5 tras 1 y 2; 6 tras 2, 3 y 5. La cadena 7 → 8 → 9 tras la 1, en paralelo con 2 a 6. 10 y 11 tras la 9 (solo por `cli.py`). 12 tras 4, 5, 6, 9 y 11. 13 tras 1 a 12. 14 y 15 a la vez tras la 13. 16 tras 10, 14 y 15. 17 tras todas. 18 la última. Ficheros compartidos: `cli.py` (1, 2, 3, 5, 9-12), `report.py` (2, 3, 5, 6), `pdfreport.py` (2, 6), `interrogation.py` (7-9), y las pruebas `test_report_cli.py`, `test_report_golden.py`, `test_golden_peers.py` (2, 5, 6, en ese orden). Todas añaden filas a `tools/mutations.toml`.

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

- **Sin red (aquí):** todas las reglas del motor nuevas, cada una vista rechazar y con filas de mutación (80 filas, ninguna sobrevive; dos mueren por excepción, explicadas). Cada tarea se reejecutó tal como está escrita sobre una copia limpia de `c8e64ea`: árbol final idéntico y 4667 pruebas en verde con `VALOR_REQUIRE_GOLDEN=1`; que la plantilla rellenada pasa `check-note`; que los ficheros de la skill solo nombran órdenes, opciones, campos y códigos que existen (la prueba de contrato ejecuta cada orden sobre el Apple congelado); que el ejemplo de registro lo acepta el motor; que el banco prepara los cuatro casos (cada nota pasa `check-note`, porque el fallo sembrado es invisible para él) y puntúa bien registros escritos a mano.
- **Solo con el banco y modelos (Task 18):** que los auditores encuentren el foso inventado, la cita recortada y la tendencia del año equivocado; que el juez mantenga la afirmación sólida; la calidad de la investigación; que el plugin se instala y los modelos resuelven; el análisis real.
