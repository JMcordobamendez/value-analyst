# Revisión Tarea 7 (Plan 5): detección financiera fuera de la SEC

Rama `feat/plan5-t7` (cabeza 210c7b8) frente a la base común `feat/plan5...feat/plan5-t7`. Nota: el diff de dos puntos que se me dio (`feat/plan5..feat/plan5-t7`) arrastra el borrado de lo que `feat/plan5` ya tiene de las tareas 5 y 4 (package.py, task-5-*), porque la rama de la tarea 7 sale de antes. Es normal en ramas paralelas, pero en la unión hay que fusionar, no tomar el diff de dos puntos. El diff de tres puntos solo contiene los 6 ficheros de la tarea 7.

## 1. Veredicto: APROBADA

El código es idéntico, carácter por carácter en lo esencial, al texto del plan (toml, scope.py, pruebas y 3 filas p5-7). No hay hallazgos bloqueantes. Hay 2 de severidad media y 3 bajas, todas sobre límites del diseño del plan, no desviaciones del implementador. Ninguna impide fusionar; las medias conviene anotarlas para la Task 11/21.

## 2. Hallazgos

1. **Media. `scope.py:33-37`: no se limita al año reciente.** `found` recoge cualquier fecha de los hechos que se le pasen (la tarea 11 le pasará hasta 12 años y comparativos). Verificado: `DepositsFromCustomers` no nulo en 2015 y nada en 2025 devuelve `('bank', '... tagged at 2015-12-31')`. Una industrial que vendió su banco hace diez años quedaría parada como financiera. Mismo problema para real_estate (ahí sí se ordena por fecha, pero se acepta cualquier año). Arreglo: en la Task 11 pasar solo los hechos del último ejercicio (o filtrar aquí por `end == max(end)` de `Assets`), con prueba de un banco antiguo que ya no lo es. Declararlo como límite si se deja.
2. **Media. Filial financiera cautiva de una industrial (`financial_concepts.toml:14-15`).** `LoansAndAdvancesToCustomers`, `LoansAndAdvancesToBanks`, `DepositsFromBanks` y `CashAndBankBalancesAtCentralBanks` con cualquier valor no nulo bastan. Un fabricante de coches o de equipos (la spec, línea 589, pide que NO se pare, solo juicio en apalancamiento/EV) que etiquete sus créditos de financiación de clientes con el elemento estándar `LoansAndAdvancesToCustomers` sería parado como banco. `CashAndBankBalancesAtCentralBanks` también lo etiquetan algunas no financieras con caja en bancos centrales. El plan acepta el falso positivo "diciendo el concepto" (decisión 4), pero la spec dice para la cautiva que se continúe con marca de juicio. No hay prueba de industrial con cautiva. Arreglo: o bien exigir además `DepositsFromCustomers` (rasgo que la cautiva no tiene) o un umbral relativo al activo, o bien añadir la prueba y la nota en la Task 11/21 de que el parón es revisable por Josemi. Sin cambio, el riesgo está declarado pero no probado.
3. **Baja. `scope.py:36`: la evidencia no es la más reciente.** `sorted({(concepto, fin)})[-1]` ordena por nombre de concepto primero, no por fecha. Verificado: `LoansAndAdvancesToCustomers` en 2015 y `DepositsFromCustomers` en 2025 dan evidencia de 2015. Solo afecta al texto de la evidencia. Arreglo: `max(found, key=lambda t: (t[1], t[0]))`. Ninguna prueba lo ve (todas con una sola fecha).
4. **Baja. `scope.py:38`: `Assets` duplicado en la misma fecha, gana el último.** Gemelos de idioma o dos unidades distintas con la misma fecha: verificado que `Assets` 100 y 1000 en la misma fecha con `InvestmentProperty` 90 da `None` o inmobiliaria según el orden de entrada (no determinista). Arreglo: usar el máximo o exigir igualdad de unidad (`f.unit`), y probar que mezclar monedas no divide.
5. **Baja. Cobertura de pruebas.** Las pruebas cubren 2 de 5 conceptos de banco y 2 de 4 de aseguradora; nada prueba `DepositsFromBanks`, `InsuranceServiceResult`, `LiabilitiesUnder...`, ni fecha distinta de `Assets` e `InvestmentProperty`, ni `start is None` en inmobiliaria, ni varios años. Una implementación que quitara cualquiera de esos conceptos del toml, que dividiera por el activo de otra fecha o que ignorase `start` sobreviviría (solo se mató InsuranceRevenue). El filtro `startswith("ifrs-full:")` (línea 31) es código muerto en la práctica: la comparación con `names`/`ifrs-full:...` ya excluye las extensiones; ninguna mutación puede matarlo. No bloquea.

Comprobaciones sin hallazgo:
- Nombres de elementos: `DepositsFromCustomers`, `DepositsFromBanks`, `LoansAndAdvancesToCustomers`, `LoansAndAdvancesToBanks`, `CashAndBankBalancesAtCentralBanks`, `InsuranceContractsIssuedThatAreLiabilities`, `InsuranceRevenue`, `InsuranceServiceResult`, `LiabilitiesUnderInsuranceContractsAndReinsuranceContractsIssued`, `InvestmentProperty`, `Assets` son nombres plausibles del ifrs-full (de memoria; sin red no los he podido cotejar con la taxonomía).
- Emisor de vales: restricted cash, fondos de clientes y vales no están en el toml; la prueba de vales pasa y detectaría añadir `RestrictedCashAndCashEquivalents` (aunque no se probó con el elemento de depósitos de clientes de una pagadora; ver 2).
- Ceros: un cero no cuenta (fila 1 lo mata). Extensión con el mismo nombre: no cuenta.
- Hechos dimensionales: no llegan (el lector los descarta; `RawFact` no lleva dimensiones).
- Umbral del 50% inclusivo (`>=`): la prueba 500/499 lo fija; la fila 2 lo mata (0,4 daría 499 = 49,9% como inmobiliaria).
- Filas p5-7: las 3 tienen sentido y mueren por aserción; 1933 filas, cada `old` exactamente una vez.

## 3. Cifras de la puerta (vistas por mí)

- `pytest tests/test_esef_scope.py`: 7 passed in 0.08s.
- `ruff check -q --extend-exclude .handoff .`: sin salida (código 0).
- `mutate.py --task p5-7`: 3 KILLED (todas assertion); "KILLS by assertion 3, by error 0, unknown 0".
- `old` único: 1933 filas, 0 malas.
- `git status` limpio tras todo; temp root borrado. Suite completa no ejecutada (se me pidió omitirla); el implementador declara 5170 passed.

## Re-revisión (cabeza e87ddf3)

Veredicto: CAMBIOS (un cambio pequeño, punto 6). Los cinco puntos del dictamen están bien aplicados.

1. Solo la última fecha: correcto y probado (`test_only_the_latest_balance_sheet_date_counts`; la fila `f.end <= latest` lo mata). Pero ver punto 6.
2. Cautiva: sin cambio de código, docstring con el falso positivo conocido y prueba que fija el comportamiento actual (`..._stops_as_a_bank_today`). Correcto.
3. Evidencia determinista por `(end, concept)`: correcto; la prueba cubre ambos órdenes y la fila `found[0]` la mata.
4. `Assets` en conflicto en una fecha: se descartan (set de valores distintos); gemelos iguales siguen valiendo. Probado en ambos sentidos y la fila lo mata.
5. Prueba parametrizada de los 5 conceptos que faltaban: bien. Nota menor: la lista del toml tiene 9 conceptos y las pruebas ya cubren todos (2+3 banco, 2+... aseguradora incl. InsuranceRevenue e InsuranceContracts...).
- Fila de cero reescrita: `old`/`new` coherentes con el código nuevo; la mutación quita `f.value != 0` y el test del cero la mata. Sigue protegiendo.

6. **Media. `scope.py` (`latest = max(f.end for f in facts)`): un hecho suelto con fecha posterior oculta al banco.** Verificado: `Assets` 100 y `DepositsFromCustomers` 50 a 2025-12-31 más un único hecho `ifrs-full:DividendsProposed` a 2026-02-15 devuelve `None`. Los hechos posteriores al cierre (dividendo propuesto, hechos posteriores, duraciones que terminan después) existen en ESEF reales y harían un falso negativo silencioso, que es justo el que el plan dice no querer. Sí: "última fecha" debe ser la última fecha con un `Assets` de instante (`start is None`), con respaldo al máximo de todos los hechos solo si no hay ningún `Assets`. Arreglo: `dates = [f.end for f in facts if f.concept == "ifrs-full:Assets" and f.start is None] or [f.end for f in facts]; latest = max(dates)`. Añadir prueba con un hecho posterior suelto y la fila de mutación correspondiente (`max(dates)` por `max(f.end ...)`).

Cifras vistas: task tests 16 passed; ruff sin salida; `mutate.py --task p5-7`: 6 KILLED, "KILLS by assertion 6, by error 0, unknown 0"; mutations.toml 1936 filas, 0 con `old` distinto de una vez; git status limpio, temp root borrado.
