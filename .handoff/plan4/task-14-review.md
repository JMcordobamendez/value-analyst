# Revisión adversarial: Task 14 del Plan 4 (plantilla de la nota y guías), commit b6b8211

## Veredicto

**Aprobada con reservas: 0 Críticos, 2 Importantes, 7 menores.** La plantilla cumple la spec en secciones y orden y no invita a cifras tecleadas, precio objetivo ni veredicto. Rehecha con texto neutro, pasa render-note y check-note. Las 8 pruebas del fichero pasan, y las 8 filas de mutación p4-14 muerden. Los fallos están en dos sitios. Las pruebas no atan casi nada del contenido obligatorio de las guías. La guía de investigación omite parte de la spec, sobre todo para empresas no estadounidenses.

Cómo lo comprobé: extraje b6b8211 y ejecuté `tests/test_skill_template.py` con mi `tests/test_rv.py` (solo en la copia, ya borrada) sobre el mundo dorado de Apple. Con él rellené la plantilla, la rendericé, pasé check-note y check-delivery, y rompí una a una las reglas de la guía. También apliqué mutaciones ad hoc sobre los tres ficheros.

## 1. Plantilla contra la spec

Las secciones 0 a 11 están todas y en orden (el test `sections(TEMPLATE) == SECTIONS` lo ata). Además:
- Los subapartados «Último periodo», «Dirección y asignación de capital», «Dirección y propiedad», «Voz del cliente y del empleado» y «Los quince puntos de Fisher» existen.
- Todas las claves de `REQUIRED_JUDGEMENTS` tienen marcador.
- La línea de no veredicto está en el resumen.
- No hay cifras tecleadas. El 7 de «de 7 criterios» está liberado por `TEMPLATE_NUMBERS`.

Con la nota rellenada: render-note devuelve 0, check-note devuelve 0 y check-delivery solo da `interrogation_not_written`.

## 2. Hallazgos

### Importantes

**I1. Las pruebas no atan el contenido obligatorio de las guías ni los subapartados de la plantilla.**
- Dónde: `tests/test_skill_template.py`. Solo comprueba los títulos de nivel `##`, las claves de `KEYS` y 8 frases sueltas de `research.md` y `writing.md`.
- Reproducción: apliqué estas mutaciones, una a una, y la suite de `test_skill_template.py` y `test_skill_contract.py` pasó entera (14 passed) en todas:
  - `### Voz del cliente y del empleado` renombrado.
  - `### Dirección y propiedad` renombrado.
  - `### Los quince puntos de Fisher` renombrado.
  - `### Último periodo` renombrado.
  - Borrada la viñeta «red flags, searched explicitly».
  - Borrado el párrafo del vídeo/audio solo con transcripción.
  - Cambiada la fila del nivel D.
  - Cambiada la viñeta «owner type».
  - Borrado «Never quote from memory…».
  - Borrado «never in a table, never as an engine reference» (cifras de la web).
  - Cambiado «A trend without a number».
  - Cambiado «An ordered list is numbered».
  - Cambiado «A URL is never bare».
- Impacto: la spec exige la investigación de dirección y propiedad «obligatoria» con todos sus puntos. Hoy se puede borrar cualquiera de ellos, o la sección «Voz del cliente» de la plantilla, sin que nada falle. La única mutación del grupo que sí mordió fue quitar el marcador de Lynch.
- Arreglo:
  - Un test que compare los `###` de la plantilla con una lista fija (los cinco de arriba más los de la spec).
  - Un test que exija en `research.md` las claves `direccion.*`, `propiedad`, `virtud.*` y `promesa`, y las palabras «track record», «red flags», «transcript», «dual-class», «Forms 4» y «según la empresa».
  - Un test que exija en `writing.md` los códigos `bare_url`, `entity_not_allowed` y `latest_note`.
  - Una fila de mutación por cada una de esas ataduras.

**I2. `research.md` §1 (filings) solo sirve para un registrante de la SEC, y la spec cubre también UE, Reino Unido y Suiza.**
- Dónde: `research.md` §1 («Item 1, 1A, 7, proxy statement, 10-K») y §5 («Forms 3, 4, 5»).
- Problema: la spec pide «business description, risk factors, management report, segment notes, auditor's report, remuneration report» y «official registers». El workflow de la spec incluye PDFs de informes anuales del OAM nacional y el localizador `p. N`. La guía no menciona el informe de gestión, el informe de remuneraciones, los registros oficiales de operaciones de directivos fuera de EE. UU. (CNMV y similares) ni el localizador `p. N` de un PDF. En §2 falta además la CNMC, que la spec nombra.
- Reproducción: `grep -n "remuneration report\|CNMC\|management report\|p\. N" plugin/skills/value-analyst/references/research.md` no devuelve nada, salvo la cita de la regla 1 con `Item 1A`.
- Arreglo: añadir un párrafo «For EU/UK/Swiss filers» con el informe de gestión, el informe de remuneración, el registro nacional de operaciones de directivos, el localizador `p. N` y la CNMC.

### Menores

**m1. `writing.md` punto 1 de la lista de lo que check-note no ve: el ejemplo es falso.**
- «2000 empleados» sí lo rechaza check-note (`uncited_number`), porque la unidad que sigue lo hace recuento. Lo que pasa como año es «hay 2000 en total» o «en 2000 hubo…» (verificado).
- Arreglo: cambiar el ejemplo por «hay 2000 en total».

**m2. `writing.md` punto 3 también es falso.**
- Dice que `ROCE45` y `top-10` no se leen como número. check-note los rechaza (`uncited_number`, tokens `45` y `10`).
- Lo que sí pasa sin rechazo son los nombres cerrados de `tokens.NAMES` (`Q4`, `H1`, `FY23`, `10-K`) y las etiquetas «Item 1A».
- Arreglo: reescribir en el sentido contrario: las siglas con dígitos fuera de esa lista se rechazan, de modo que escribirlas con palabras o dejarlas fuera.

**m3. `research.md` debilita puntos de la spec.**
- Faltan: «podcasts» en lo que han dicho; «other boards, side ventures» en el tiempo dedicado; en el tipo familiar, «which generation, how the family governs, history of conflicts or succession»; el «remuneration report» como fuente de acciones en su poder.
- Arreglo: reponerlos tal cual en las viñetas de §5.

**m4. La plantilla no pide marcador `voz.*` ni dice qué hacer con `; fuentes: <<ids>>` cuando el juicio es `no_lo_se`.**
- Dónde: la sección «Voz del cliente y del empleado» solo tiene un hueco. Si el agente cita una reseña de nivel D allí sin `[juicio: voz.clientes=…; muestra=N]`, check-note da `opinion_as_fact` (comportamiento de `judgements.check`). La guía de investigación lo explica, pero la plantilla no lo recuerda.
- Verifiqué que `[juicio: foso=no_lo_se; fuentes: ]` pasa y que `[juicio: foso=amplio]` falla con `judgement_without_source`.
- Arreglo: añadir `[juicio: voz.clientes=<<…>>; fuentes: <<ids>>; muestra=<<N>>]` y `voz.empleados` a la plantilla, y una línea en `writing.md` («con `no_lo_se` se puede borrar `; fuentes: …`»). `voz.*` no está en `REQUIRED_JUDGEMENTS`, así que habría que decidir si se exige.

**m5. La Ficha de la plantilla omite parte de la spec.**
- Faltan el ISIN, el LEI (solo hay CIK), el estado de cobertura por año, y la bandera semántica del override y su justificación (solo se pide el veredicto).
- El título `# <<Empresa>> (<<TICKER>>)` no lleva fecha, aunque la spec dice «company, ticker, date» en el resumen. La fecha solo está en el nombre del fichero.

**m6. Nada impide un veredicto en el cuerpo, y `writing.md` no lo prohíbe.**
- Dónde: `writing.md` solo habla de la línea del resumen. `SKILL.md` regla 2 lo dice, pero la guía de redacción no lo repite.
- Reproducción: con «Recomiendo comprar; precio objetivo propio muy superior» en la sección 9, check-note devuelve 0 y check-delivery solo da `interrogation_not_written`. Con «Precio objetivo 300 dólares» sí falla, pero solo por el número.
- Arreglo: repetir la prohibición en `writing.md`. La detección léxica (comprar/vender/infravalorada) sería un cambio del motor y queda fuera de esta tarea.

**m7. La regla de tendencias de la spec no la hace cumplir ningún comprobador.**
- Dónde: `writing.md`, viñeta de tendencia.
- Reproducción: «Los márgenes mejoran cada año y la caja crece sin parar» pasa check-note y check-delivery. Un marcador `[juicio: foso.confianza=baja]` cualquiera en el mismo párrafo tampoco molesta.
- La guía la enuncia bien. Solo conviene decir en la guía que nadie lo comprueba, para que el agente no confíe en el verde. Lo mismo vale para el punto 7 de la lista (`1)` y `2)` pasan check-note; el PDF numera con puntos).

## 3. Lo que sí está bien

- La regla de evidencia de `research.md` coincide con `judgements._strong` y `_evidence`:
  - A sola, o dos B/C de dominios registrables distintos, con fecha y al menos una C.
  - D nunca sola, salvo el patrón `voz.*`, que exige `muestra>=30` y 2 sitios (`MIN_SAMPLE`, `MIN_VOICE_SITES`).
  - «según la empresa» para B sola, «fuente antigua» a los tres años, `lynch` y `promesa` con cifra del motor en el párrafo.
- Los límites de citas (5 palabras, 3 por trozo con puntos suspensivos) coinciden con `citations.MIN_QUOTE_WORDS` y `MIN_PIECE_WORDS`.
- `anchor_signed`, `bare_url`, `entity_not_allowed`, `no_verdict_line_missing` y `lynch_without_figures` se comportan como la guía dice. El tope de página de 3 dígitos también: `p. 9999` falla, `p. 99` pasa.
- Los comandos y opciones citados (`valor snapshot --run --tier --published`, `valor accounts --table`) existen. Las referencias `line.acquisitions`, `line.buybacks`, `line.dividends_paid`, `line.share_issuance` y `line.sbc` existen en el run.
- Idioma: los ficheros están en inglés, con marcadores y huecos en español como pide la spec. Las guías son claras para un modelo. Una nota de estilo: la plantilla mezcla huecos en español con claves en inglés, pero es lo que exige el motor.

## 4. Pruebas y mutaciones

- Las 8 filas p4-14 mueren: Fisher p07, sección 8, el 30 de la muestra, la línea de no veredicto, el marcador de `interrogation`, la independencia por dominio, la fecha y los comentarios del ancla.
- Pruebas de contenido que no existen: ver I1.
- La fila que cambia «independence is by registrable domain» por «host» solo muerde porque el test busca esa frase literal. No ata el comportamiento.
