# Tareas pendientes

Lo que queda por hacer después del Plan 5, en el orden recomendado. Las dos primeras necesitan la red
y la máquina de Josemi; no corren en la nube ni en la suite sin red.

## 1. Plan 4, Task 18: el banco de interrogatorio y el primer análisis real de EE. UU.

En la máquina de Josemi (SEC, Alpha Vantage, BCE, Claude Code con el plugin, la bóveda).

- Primero el banco (`valor interrogation` con los modelos de los auditores). Si los auditores o el juez
  fallan en el mundo cerrado, el análisis real no se da por bueno hasta corregir sus encargos.
- Después, un análisis real completo de una empresa de EE. UU. que elige Josemi: no financiera, con 10-K,
  doce ejercicios en la SEC, ticker de una a cinco letras, y que no sea Apple, Coca-Cola, Walmart ni Micron.
  Tres a cinco competidores, que la skill elige y justifica. Revisión con `expert-witness`; `check-note` y
  `check-pdf` tienen que pasar.
- El resultado va en `docs/decisions/0009-first-us-analysis.md`: qué empresa, qué pasó en cada paso, qué
  fallos aparecieron y en qué prueba quedó cada uno. La nota y el PDF van a la bóveda, no al repositorio.
- Paso a paso: `docs/superpowers/plans/2026-10-30-value-analyst-plan4-skill.md`, «Task 18».

Se recomienda hacerla antes del Plan 6: es la primera vez que el motor y la skill se prueban con datos reales
de punta a punta, y lo que salga puede cambiar las prioridades.

## 2. Plan 5, Task 21: los datos reales congelados de Inditex, Diageo y Unilever

En la máquina de Josemi (filings.xbrl.org, GLEIF y, para Unilever, la SEC).

- Captura real de las tres empresas como fixtures, y el golden de las tres.
- Las dos filas de mutación `p5-21` (candidatos de ingresos IFRS y el año fiscal de cierre en enero-marzo)
  van en `tools/mutations.toml`; el bloque TOML exacto está en la decisión 0010.
- Paso a paso: `docs/decisions/0010-esef-ifrs.md`, «How Task 21 is run».
- Cuidado: si una captura se corta a la fuerza (SIGKILL), queda una carpeta oculta `.capture-*` junto a la
  fixture. Se borra a mano y **nunca** se sube al repositorio.

Hasta esta tarea, los candidatos IFRS del mapeo solo están probados con datos sintéticos.

## 3. Plan 6: importar PDF

- Importar cuentas desde PDF, incluidos los años de una escisión (carve-out) que no están en XBRL.
- Informes intermedios de empresas europeas.
- Quizá las líneas `note_only` (las que el ESEF solo trae en notas). Lo decide Josemi.

## 4. Plan 7: servidor MCP y prueba final

- Servidor MCP de solo lectura.
- Pluxee como prueba final.
- La comparación a ciegas.
- La capitalización bursátil de las empresas ESEF (el número de acciones, que el ESEF no da hoy).

La hoja de ruta completa es la tabla de `docs/superpowers/plans/2026-10-21-value-analyst-phase1.md`.

## Pruebas con empresas reales

Casos pedidos para contrastar con análisis de terceros, en `pruebas/`. El primero es FRP Holdings
(`pruebas/frp-holdings.md`), que hoy queda fuera del alcance del motor por ser inmobiliaria.

## Límites conocidos que quedan aparcados

Ninguno rompe un análisis; están anotados para no olvidarlos.

- **Captura (Plan 5, Task 17):** si la restauración falla dos veces seguidas, se puede perder la captura
  anterior (git la conserva). Un SIGKILL deja la carpeta `.capture-*` (ver arriba).
- **Documentos ESEF (Task 11):** un XML malformado o demasiado anidado que lxml rechace con
  `XMLSyntaxError` o `RecursionError` no se captura como error propio del motor.
- **Lectura de la base contable (Task 9):** no hay prueba de punta a punta de `basis["readings"]` en
  `report-tables`; sí la hay de cada pieza.
- **GLEIF (Task 6):** una respuesta con atributos de ISIN que no sean un objeto daría un error; la API
  real no lo hace.
- **Detección de financieras (Task 7):** una industrial con una financiera cautiva que etiqueta partidas
  de banco se para como financiera, sin forma de forzarlo. Hace falta información por segmentos (fase 3).
- **Ficha (Task 16):** un dato que falta se muestra con un «—» sin más, como fija el plan.
- **Del README («Known limits of plan 5»):** las líneas `note_only`; sin número de acciones ESEF hasta el
  Plan 7; las cotizaciones europeas se dan a mano; los candidatos IFRS solo los prueba la Task 21.
