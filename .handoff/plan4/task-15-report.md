# Informe de la Task 15: los auditores, el juez y las guías

Rama feat/plan4-t15, base 005e9fb. Etiqueta de mutación p4-15.

## Hecho
- Cuatro agentes en `plugin/agents/`: tres auditores (sonnet, opus, fable) con el mismo encargo (una prueba lo exige) y el juez (sonnet; solo Read, Grep, Glob).
- Guías `references/interrogation.md` y `references/visual-review.md`, y `templates/interrogation.example.json` (el motor lo acepta, prueba incluida).
- `tests/test_skill_agents.py` (4 pruebas) y 9 filas p4-15 en `tools/mutations.toml`.
- `contract.toml`: solo añadida una clave al final de `[vocabulary]` (`interrogation`: auditors.model, change, reason, verdict, judgements, seen).

## Desviaciones del plan (puntos pedidos)
- Encargo de los auditores escrito desde la spec, sin ejemplos que reflejen los fallos del banco: sin foso, sin «estable/cíclica», sin «cita cortada», sin año. Los cuatro tipos (dato, cita, juicio, omisión) son genéricos («¿es lo que la frase dice que es?», «¿respalda la cita lo que la nota le atribuye, en su contexto?», «¿qué prueba lo sostiene y cuál lo contradiría?», «algo relevante que la nota no dice»). Las pruebas rechazan palabras como moat, stalwart, cyclical, negation, wrong year, reverse.
- Postura de abogado del diablo genérica («construye el caso contrario de cada conclusión»), tesis contraria declarada antes de preguntar; topes 10 / 2 dato; preguntas obligatorias fuera de los topes.
- Confinamiento escrito como regla del encargo: solo su carpeta; nunca la bóveda ni la configuración; nunca `valor find` (necesita red); nunca nada del repositorio (`evals/`, `tools/`, `docs/`, `tests/`, `src/`, `plugin/`); solo órdenes de lectura del manifiesto y `valor snapshot` a su copia. Pruebas y 2 filas de mutación lo fijan. Es convención, como dice el plan (la Task 18 revisa trazas).
- Juez sin ninguna mención de tesis/contraria, ni de presión ni de insistencia, ni resultado esperado; confinado a su carpeta y sin el repositorio; no puede dictaminar «no lo sé»; la guía registra `"judge": {"model": "sonnet"}`.
- Guía de la revisión visual: no pide arreglar la hoja de estilo ni las tablas (son del motor); un defecto ahí queda abierto (sin `fixed_in`) y bloquea la entrega; ejemplo con `"fixed_in": "note"`; agnóstica del formato más allá de los campos existentes (format, pdf_sha256, contact_sheet_seen, pages[].page/seen/defects[].what/fixed_in, ok), con la indicación de seguir lo que diga el motor si rechaza la forma.
- Guía del interrogatorio: añade que el modelo del auditor se registra tal como corrió y que el encargo no se amplía con pistas.
- Tercer modelo `fable` (alternativa en la Task 18).
- Mutación del plan «cita cortada antes de una negación» re-anclada a mi texto.

## Puerta (visto)
- pytest completo con VALOR_REQUIRE_GOLDEN=1: 4833 passed in 367.64s.
- ruff: sin salida.
- mutate --task p4-15: 9 KILLED, `KILLS by assertion 9, by error 0, unknown 0`.
- 1728 filas, ninguna con `old` ausente o repetido.

## Ronda de arreglos (rama feat/plan4-t15fix)
- I1: la guía manda pegar en el encargo del juez la salida guardada de una prueba de orden, y rehacer la copia del juez en una carpeta nueva (`$SCRATCH/judge-2`) tras un `snapshot` nuevo, con `check-note` otra vez. Prueba y filas.
- I2: el registro de ejemplo trata arrendamientos, trayectoria de la dirección, base de clientes y un ajuste de ingresos; la prueba usa su propia nota de ejemplo (ya no comparte frases con `AUDITED`, que no se toca) y prohíbe acciones, servicios, foso, caída, marca, ciclo, cuota, deuda, pico. El motor sigue aceptándolo.
- I3: pruebas que derivan los turnos de `turn_of`, el tope de rondas, «nobody, the judge included», «Decide only whether…», «Josemi decides»; una fila de mutación por cada una (11 filas nuevas p4-15; la fila de la cita re-anclada).
- m1: auditores, juez y guía dicen que el confinamiento es una convención revisada en las trazas. m2: `cita` del auditor y texto del juez sin «en su contexto». m5: `positions` también cuando el juez dictamina disputada. m6: qué hacer con una tesis fuera de reglas (`thesis_length`, dígitos). m7: ancla y retirada distintas en el ejemplo.
- m3 (motor): `pdf-pages` puede repetir en su carpeta: sustituye solo ficheros `page-NNN.png` y `contact.png`; cualquier otro fichero sigue dando `pages_not_empty` sin tocar nada. Prueba y 2 filas p4-11 (la fila «a file is a place for the pages» re-anclada).
- m4: la guía registra la desviación de la spec (hoja de estilo/tablas = cambio del motor, queda abierto) y el mensaje de `review_open_defects` ya no promete arreglos en la hoja de estilo; la prueba compara el texto sin saltos de línea.
- m8: sigue para la Task 18.
- contract.toml: solo añadidas líneas al final (`interrogation_codes = ["thesis_length"]`).

Puerta (visto): pytest completo 4912 passed in 324.37s; ruff sin salida; mutate p4-15 `KILLS by assertion 20, by error 0, unknown 0`; mutate p4-11 `KILLS by assertion 15, by error 2, unknown 0` (sin SURVIVED ni BROKEN); 1774 filas (base 1761), ningún label con menos filas, todos los `old` únicos.
