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
