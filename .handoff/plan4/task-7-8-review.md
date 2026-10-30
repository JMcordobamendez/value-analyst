# Revisión independiente: Tasks 7 y 8 del Plan 4 (rama `feat/plan4-B`, commits 7622183 y f558521)

Alcance: registro del interrogatorio (I: forma, topes, anclas, obligatorias; II: pruebas, rondas, resultado calculado). Sólo lectura; trabajé sobre `git archive` en `/home/user/rv4-78`. Las pruebas del plan pasan (51), `ruff` limpio y las filas `p4-7` (12) y `p4-8` (8) dan KILLED por aserción, como dice el informe de la cadena.

## Veredicto

**Cumplimiento de la spec: COMPLIANT** (ninguna regla de la spec se rompe con un registro realista; lo que se salta es contrived, ver m1). **Aprobación: CHANGES** (4 Important, todos de pruebas que no muerden o de robustez ante registros mal formados).

Recuento: **C 0 / I 4 / m 10**.

## Lo que sí cumple (comprobado ejecutando)

- Topes: 10 preguntas y 2 *dato* por auditor; la fusionada cuenta para cada autor; las obligatorias quedan fuera del tope.
- Resultado calculado en `final_outcome`, nunca tecleado. No respaldada en la última ronda da *no lo sé*; *disputada* del juez se mantiene *disputada* (aunque el analista diga *sostenida*); *no lo sé* no pasa por el juez; una segunda ronda sólo tras *no respaldada*; con tres rondas `check_structure` da `too_many_rounds`.
- I2 del review A: el turno sale del id (`(id-1+desfase) mod 3`) y los ids de override son `AUTOINCREMENT`, así que son estables. Comprobado que quitar el override 1 de {1,2,3} no mueve a los otros.
- *Sostenida* sin prueba, cita que no está en la fuente, hash cambiado, orden que no es de lectura o con `--run` separado: todos se rechazan. `year` ausente en una prueba `valor` se rechaza.
- I3 (que *no lo sé* y *corregida* cambien la nota) no está en estas Tasks: el plan lo pone en `check_record` de la Task 9 (`withdrawn_still_in_note`, `correction_not_made`). No se puede dar por cerrado aquí; la Task 9 tiene que revisarlo.

## Important

### I1. La regla «no third round» no tiene ninguna prueba
- **Dónde:** `check_structure`, `elif len(q["rounds"]) > MAX_ROUNDS` (`src/valor/interrogation.py` l. 216) y `MAX_ROUNDS = 2`.
- **Reproducción:** cambiar `MAX_ROUNDS = 2` por `3`, o `> MAX_ROUNDS` por `> 9`: los 51 tests siguen pasando (probado con un script de mutantes sobre la copia). `grep too_many_rounds tests/` no da nada. Con `rounds=[no, no, backed()]`, `check_answers` da `[]` (la ronda 3 la acepta) y `final_outcome` devuelve `('sostenida','respaldada')`: lo único que lo impide es `check_structure`.
- **Efecto:** la regla de la spec que cierra el bucle de rondas puede romperse sin que ninguna prueba falle. Falta además una fila de mutación.
- **Arreglo:** añadir al parametrizado de `test_interrogation_record.py` un caso con tres rondas (`[no, no, backed()]`) esperando `too_many_rounds`, y una fila `p4-7` sobre `MAX_ROUNDS`/`> MAX_ROUNDS`. Mejor aún: que `check_answers` también marque la tercera ronda (`second_round_not_allowed` cuando `n > MAX_ROUNDS`), para que no dependa del orden de llamada.

### I2. La prueba de tipo `cita` nunca se ejercita con una fuente real
- **Dónde:** `_evidence_problem`, rama `cita` (l. 270-275); `tests/test_interrogation_answers.py` sólo prueba la cita con una fuente inexistente.
- **Reproducción:** sustituir `problem = verify(...)` por `problem = None`: los 51 tests pasan. Con una fuente web real en la corrida (probado a mano) la cita buena da `[]`, la que no está en el texto da `citation_quote_not_found` y una buena más una mala da un problema; el código es correcto, pero nada lo protege. «Accepted citation» es una de las tres vías de *sostenida* de la spec.
- **Arreglo:** una prueba con un documento/instantánea en la corrida (texto en `tmp_path`, `text_sha256` correcto) que acepte una cita presente, rechace una ausente y rechace `citation_quote_elsewhere`/localizador equivocado; más una fila de mutación.

### I3. Constantes y comprobaciones de ruta que ninguna prueba fija (mutantes que sobreviven)
Las pruebas importan `MAX_QUESTIONS`, `MAX_DATO`, etc., así que cambiar el valor no las rompe. Sobreviven (probado):
- `MAX_QUESTIONS = 11` y `MAX_DATO = 3`: los topes de la spec (10 y 2) no están fijados por literal. Además `asked[(a,"dato")] >= MAX_DATO` sobrevive: falta el caso «exactamente 2 *dato* es válido».
- `MIN_ANCHOR_CHARS = 5` (la prueba usa «foso», de 4 letras) y `MIN_WITHDRAWN_WORDS = 3`.
- Rama `command`: quitar `output.is_absolute()`, quitar `".." in output.parts`, quitar `argv[0] == "valor"` o `len(argv) >= 2` sobrevive. La prueba de `../x.json` es tautológica: el fichero no existe y el mensaje alternativo («…beside the record») también contiene «beside». Con un `../x.json` existente el código sí lo rechaza, pero nada lo comprueba. Quitar `json.loads(data)` (salida que no es JSON) también sobrevive.
- **Arreglo:** literales en las pruebas (`== 10`, `== 2`), un caso de exactamente 2 *dato*, ancla de 11 caracteres rechazada y de 12 aceptada, retirada de 3 palabras rechazada y de 4 aceptada; tests con fichero existente fuera de la carpeta (`../x.json`, ruta absoluta) esperando el mensaje «relative path», y con salida que no es JSON.

### I4. Un registro mal formado revienta con excepciones sueltas en Tasks 7 y 8
- **Dónde:** `check_structure`, `_texts`, `check_answers`, `check_finals`: sin guardas de tipo.
- **Reproducción** (cada una cambia un campo de un registro válido):
  - `AttributeError`: un auditor o una pregunta que es un `str`; una ronda `str`; `positions` lista o `str`; `text` o `change` un número; `reason` un número con `verdict: no_respaldada` (`.strip()`/`.get` sobre no-dict).
  - `TypeError`: `evidence: 3`; `mandatory.id` una lista; `askers: [[1]]`; `thesis` un número; `model` o `id` de auditor una lista (conjuntos/hash de no hashables).
  - `KeyError`: `check_finals` con una ronda sin `outcome` o un `mandatory` sin `kind`/`id`; `IndexError` con `rounds: []` (inalcanzable tras `check_structure`).
- **Efecto:** ninguna da un `Problem` con `where`. Según el plan, la Task 9 lo tapa con un `except (TypeError, KeyError, AttributeError, ValueError)` en el CLI que lo vuelve `interrogation_record` («campo de otra forma»). Funciona para la spec, pero (a) el mensaje es el de la excepción de Python, sin saber qué pregunta ni qué campo, (b) un fallo interno real de esas funciones se disfraza de «registro mal formado», (c) lo que no esté en esa tupla (por ejemplo `RecursionError`) sería `internal`. La instrucción del plan es «un campo de otra forma … nunca `internal`»; hoy depende de una red de seguridad y no de las reglas.
- **Arreglo:** en `check_structure` (y al inicio de `check_answers`) validar la forma: `auditors`, `questions`, `rounds`, `evidence` son listas; sus elementos, `dict`; `positions`, `judge` y `mandatory` son `dict` o nulos; los textos libres son `str`; ids/askers/modelos son `str`. Devolver `Problem("record_shape", where, …)` y no seguir. Prueba parametrizada con los casos de arriba esperando `record_shape` y ninguna excepción.

## Minor

- **m1. Preguntas obligatorias «rancias» fuera de tope.** `check_finals` acepta una pregunta con `mandatory:{kind:override,id:50}` si acabó en *no lo sé*, sin que ese juicio haya existido; no cuenta en el tope ni se comprueba su auditor. Probado: 10 preguntas normales de A más 5 «obligatorias» con ids 50-54 en *no lo sé* con `withdrawn` pasan `check_structure` y `check_finals`. Un analista realista no lo hace, pero abre el tope. Arreglo: contar para el tope del auditor las obligatorias cuyo juicio ya no está en la corrida (o exigir que su id haya existido).
- **m2. `--run` no se detecta en la forma `--run=ruta`** (ni en abreviaturas de argparse como `--ru`): `["valor","report-tables","AAPL","--run=r.json"]` + un `o.json` con su hash pasa como «orden de lectura». Además un symlink dentro de la carpeta que apunta fuera se acepta. Arreglo: rechazar cualquier argumento que empiece por `--r`, y `Path.resolve()` dentro de la carpeta.
- **m3. Anclas de frases con cifras.** El ancla se compara contra el texto crudo de `.audited.md`, que lleva `<!--valor:…-->` y `<!--/valor-->` dentro de la frase: «Las ventas de 2023 fueron 383.285,0 M USD ✓» da `anchor_not_in_note` (sólo pasa si copia los comentarios). Un auditor que cita la frase tal como la ve renderizada falla y tiene que reintentar. Lo mismo con `**negrita**`, comillas tipográficas o normalización Unicode (NFC/NFD). Arreglo: quitar comentarios HTML y marcas de énfasis, y normalizar NFKC y comillas, en ambos lados antes de comparar.
- **m4. Cuenta de frases de la tesis.** La regex cuenta puntuaciones finales: «Los ingresos de EE. UU. caen. Otra frase.» cuenta 4 y se rechaza (dos frases válidas); «Es p. ej. así. Y así.» también. Al revés, cuatro frases con la última sin punto final cuentan 3 y pasan. Arreglo: contar también el resto sin puntuación como frase y tratar abreviaturas habituales, o relajar a una cota de palabras.
- **m5. La rotación puede no rotar.** El turno es `(id-1) mod 3` y los ids de override son globales a todas las empresas: dos overrides con ids 7 y 10 son del mismo auditor, y con dos o tres jugadas el reparto puede ser desigual. Es la contrapartida de la estabilidad que pedía I2; documentarlo. Además `id: true` coincide con `(kind, 1)` (`True == 1`), exótico.
- **m6. «Nombra el cambio» y «dos posturas» se cumplen con un carácter.** `change="x"` y `positions={"nota":"a","contraria":"b"}` pasan (de hecho la prueba usa «a»/«b»). Y el mutante `positions.nota and positions.contraria` → `or` sobrevive: no hay prueba de «sólo una postura». También sobrevive exigir `positions` sólo por el dictamen y no por el resultado (`outcome == disputada` con veredicto `respaldada`). Arreglo: mínimo de palabras, como `MIN_WITHDRAWN_WORDS`, y los tres casos en pruebas.
- **m7. Cifras en letras.** `has_figures` sólo mira dígitos: «trescientos ochenta mil millones», «el doble», «dos tercios» entran por una tabla del motor que `check-note` da por buena. Consistente con la regla de dígitos del resto, pero la protección de la decisión 1 queda en la mitad. Además quitar `reason` de `_texts` sobrevive (no hay prueba de dígitos en el motivo del juez).
- **m8. Modelos.** La spec fija auditores en Sonnet/Opus/Fable y juez Sonnet; el registro admite cualquier cadena con tres distintas y un juez con cualquiera (un juez que sea el mismo modelo que un auditor). Decisión 6 lo deja como constancia; la skill o la Task 9 deberían avisar.
- **m9. Obligatoria con autores de más.** `found[0].get("askers") != [ids[turn]]` obliga a uno solo; el mutante «el del turno está entre los autores» sobrevive: falta el caso `["A","B"]` en la prueba.
- **m10. Tipo `omision` sin acento.** La spec escribe *omisión*; un registro con «omisión» da `question_type` (el mensaje enumera las permitidas, así que se arregla solo, pero conviene aceptar ambas grafías o normalizar).
- (Sin gravedad, nota para la Task 9: una pregunta obligatoria que acaba *corregida* queda exenta de `correction_not_made`; nada obliga a que la corrida o la nota cambien.)

## Mutantes ejecutados (resumen)

Probé 52 mutantes a mano sobre `interrogation.py`; murieron 33 y sobrevivieron los que se detallan arriba (I1, I2, I3, m6, m9 y algunos equivalentes, como `return "no_lo_se", last["verdict"]`, que es `None` siempre).

## Limpieza

Borrados `/home/user/rv4-78` y `/home/user/rv4-78-tmp`.
