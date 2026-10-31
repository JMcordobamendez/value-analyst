# Revisión independiente, Task 13 del Plan 4 (plugin, `SKILL.md`, contrato con el motor)

Commit revisado: `005e9fb` (diff contra `31f7b39`). Método: copia con `git archive`, ejecución real de la prueba y de las 9 filas p4-13, y una batería propia de unas 60 mutaciones sobre una copia de `SKILL.md`. El repositorio no se ha tocado y las copias de trabajo se han borrado.

## Veredicto: CAMBIOS NECESARIOS (0 Críticos, 3 Importantes, 7 menores)

Lo que está bien:
- Las 6 pruebas de `tests/test_skill_contract.py` pasan (5,5 s).
- Las 9 filas p4-13 aparecen una vez y mueren por aserción.
- El manifiesto es válido. `marketplace.json` tiene `name`, `owner` y `plugins[{name, source: ./plugin}]`. `plugin.json` tiene `name`, `version`, `description` y `author`. El frontmatter de `SKILL.md` (`name`, `description`) se parsea como YAML. Lo único que no se puede comprobar aquí es la instalación real, y el plan la deja a la Task 18.
- Los diez pasos van en el orden de la spec.
- No hay ninguna cifra tecleada por el modelo: todo son referencias `{{valor:…}}` o `{{valor-table:…}}`.
- No se pide precio objetivo ni veredicto, y la línea «Sin precio objetivo ni veredicto: la decisión es tuya» coincide con `delivery.NO_VERDICT`.
- Se detiene y pregunta a Josemi ante una empresa ambigua, ante una financiera y para la ruta de la bóveda.
- Las órdenes `override remove` y `basis-reading remove` existen en `cli.py` (líneas 333 y 380).

## Importantes

### I1. La rama de la filial financiera cautiva no se puede ejecutar
Ubicación: `SKILL.md`, paso 1 («An industrial with a material captive finance arm is analysed, but its leverage and EV figures are stated as a known limitation (judgement mark)…»).

La spec pide mirar el informe de segmentos y, si hay un negocio financiero material, poner la marca de juicio en apalancamiento y EV. El texto tiene tres defectos:
1. No dice cuándo ni dónde mirar. Ningún paso manda leer el informe de segmentos, y el modelo no tiene motivo para detectar el caso.
2. No dice a quién se avisa. No pide confirmar con Josemi si la filial es material.
3. La «judgement mark» no existe en el motor. `grep -ri captive src/` no da nada y `judgements.KEYS` no tiene ninguna clave para esto (solo foso, lynch, fisher, dirección, propiedad, virtud, promesa, voz). Un `[juicio: …]` con una clave inventada lo rechaza `check-note` con `judgement_unknown` (`judgements.py` línea ~180).

El modelo que intente cumplir la frase acaba con un hallazgo que no puede cerrar, o sin dejar la limitación en la nota. El plan 4 copió la frase de la spec sin darle forma ejecutable.

Arreglo, a elegir:
- Añadir a la skill un paso explícito: leer la nota de segmentos del 10-K; si hay financiación cautiva material, avisar a Josemi y escribir la limitación como texto de «Lo que no sé» y como prosa con `[externa…]`/sección propia. Para ello hay que decidir qué marca existe (por ejemplo una clave `limite.financiera` en `KEYS`, que es trabajo del motor).
- O dejar constancia en el plan de que se difiere, y no dar a la skill una instrucción que el motor rechaza.

### I2. `quote`: solo se trata `single_source`; `disagree` y `unavailable` quedan sin instrucción
Ubicación: `SKILL.md`, paso 5. Estados reales (`quote.py` líneas 79 y 220-240): `agreed | manual | disagree | single_source | unavailable`.

La skill dice «if `quote.status` is `single_source`, read its `hint`…». Con `disagree` (dos fuentes que no concuerdan en precio, moneda o fecha) o `unavailable` (ninguna fuente respondió), el motor tampoco da precio. El modelo no tiene instrucción: puede continuar a `report-tables` sin precio, o dar un precio manual sin leer la causa.

Reproducción: en `Decision`, `disagree`/`unavailable` devuelven precio `None`, igual que `single_source`. El contrato solo lee `quote.status` y `hint`, y ninguna prueba contrasta los valores de `status` con la prosa (`single_source` está en `vocabulary.engine` solo porque se busca en el fuente).

Arreglo: «if `quote.status` is anything but `agreed` or `manual`, read `hint`…». Mejor aún: «`agreed` or `manual` continue; `single_source`, `disagree`, `unavailable`: read `hint`, then…». Y que la prueba compare los estados que la prosa nombra con `quote.Decision`.

### I3. La prueba de contrato comprueba nombres de forma global, no por orden; el objetivo de B-I1 solo se cumple a medias
Ubicación: `tests/test_skill_contract.py`, `known_words()` y `test_every_field_and_code_the_skill_names_is_in_the_contract_or_the_engine`. El implementador lo reconoce en parte («la comprobación de campos de una palabra es global»), pero el alcance real es mayor: afecta también a los campos con punto y a los códigos de error.

Repro: sobre una copia de `SKILL.md` apliqué mutaciones y ejecuté la prueba. Sobreviven todas estas, aunque dejan a la skill leyendo un campo o un código que esa orden no da:

| Mutación en `SKILL.md` | Resultado |
|---|---|
| `Read \`order\`, \`tables\`…` → `Read \`hint\`, …` (paso 5) | sobrevive |
| `only when it answers \`ok\` true` → `\`pdf\` true` (`check-delivery`, paso 10) | sobrevive |
| `fix every \`issues[].code\`` → `\`findings[].code\`` (`render-note`, paso 7) | sobrevive |
| `\`run_changed_since_check\`: run check-note again` → `\`audit_copy_not_empty\`` (`render-pdf`, paso 10) | sobrevive |
| `\`note_changed_since_check\`, \`run_changed_since_check\`` → `\`note_changed_since_check\`, \`snapshot_refused\`` | sobrevive |
| `\`findings[].code\`. Read its \`notes\`` → `\`issues[].code\`` (`check-delivery`) | sobrevive |
| `\`audited_note_missing\` and \`section_10_missing\`` → `\`audited_note_missing\` and \`judgement_weak\`` | sobrevive |
| `then \`valor fetch\` again.` → `…, \`interrogation_invalid\`.` | sobrevive |

Tampoco se comprueban los valores literales (`--sign -1` → `--sign 2`, `full_retrospective|modified_retrospective|not_material` → `full|modified|none`, `--tier A|B|C|D` → `A|B|C|E`), el mínimo de 7 años de ventana FCF («at least 7 years» → «at least 3 years») ni los códigos de salida (`exit code 3` → `9`, `exit code 2` → `7`). Las enumeraciones sí están en el motor (`--tier` en `TIERS`, métodos en `readings.METHODS`, `WINDOW_MIN` en `analysis.py`), así que bastaría leerlas.

Detectan el cambio de nombre aislado (`fiscal_years`, `ordr`, `okay`, etc.: unas 30 de mis mutaciones mueren), pero no un nombre real colocado en el sitio equivocado, que es el error más probable de un editor humano.

Arreglo: atar cada `code span` a la orden que lo introduce y comprobarlo contra `reads`/`errors`/`findings` de esa orden. Por ejemplo, cada `code span` pertenece a la última orden `valor <cmd>` o `<cmd>` nombrada en el mismo punto de la lista. Alternativa: marcar en la skill `` `check-delivery`.`ok` ``. Además, validar contra el motor los valores de enumeración y los códigos de salida (`EXIT_*` de `cli.py`).

## Menores

- **m1. `contract.toml` afirma una salida de `find` que no existe.** `[commands.find] errors = ["not_found"]`, pero `cmd_find` (`cli.py` 195-206) nunca falla: con 0 resultados emite `total: 0`. El test lo da por bueno porque `"not_found"` aparece en `cli.py` (lo emiten `fetch` y otras). La skill dice bien «exit code 0 whatever it finds», pero no dice qué hacer con `total` 0 (no se encontró; preguntar a Josemi, nunca elegir). Sin `modules` por orden, la comprobación `'"code"' in cli.py` casi no discrimina para las órdenes que solo usan `cli.py`.
- **m2. El contrato no está completo, contra lo que dice el informe («códigos completos de cada grupo»).** Códigos de hallazgo del motor ausentes de `[findings.*]`:
  - check-note: `judgement_unknown`, `judgement_unknown_source`, `citation_locator_unsupported`, `citation_page_missing`, `citation_section_missing`, `citation_text_changed`, `citation_text_missing`.
  - check-pdf: `blank_page`, `fonts_not_embedded`, `footer_wrong`, `legend_missing`, `pdf_image_found`, `report_missing`, `report_not_on_fresh_page`, `summary_missing`, `summary_not_first_page`, `table_anchor_missing`.
  - interrogation: `mandatory_duplicate`, `mandatory_unknown`, `verdict_missing`, `rounds_missing`, `positions_missing`, `withdrawn_missing`, entre otros.

  La skill dice «one it reads and rejects has its own `judgement_*` code», pero ese `judgement_unknown` no está en el contrato, así que si una guía de las Tasks 14/15 lo nombra la prueba la rechazará. Falta un test que compare el contrato con los códigos que los módulos definen, no solo al revés.
- **m3. `check-delivery.reads` no incluye `findings`.** La skill nombra `findings[].code` de `not_deliverable`, pero el contrato solo lee `ok` y `notes`; `findings` y `findings.code` se aceptan por el vocabulario global. La fixture `check-delivery (failed)` sí tiene los campos reales (los he visto), solo falta declararlos para que se comparen. Igual con `check-pdf`: `findings.code` nunca se lee de una respuesta real (la lista sale vacía).
- **m4. Paso 3 no dice dónde está un hueco `no_mapping`.** La respuesta de `gaps` lo da en `unavailable_or_disputed[].reason`, no en un campo propio, y la skill (y `reads`) solo nombran `unavailable_or_disputed` sin su `reason`. El modelo tiene que adivinarlo. Además, el paso mezcla override, basis-reading, 9 códigos de rechazo y retirada en un solo párrafo de unas 20 líneas, lo que cuesta de seguir para un modelo.
- **m5. Campos leídos sin acción asociada (paso 2).** «Read `fiscal_years`, `restated_years`, `inconsistent_years`, `extension_scan`, `overrides` and `notes`» no dice qué hacer con cada uno (por ejemplo, `inconsistent_years` debería acabar como limitación en «Lo que no sé»). La spec 2 pide además informar de qué años quedaron `pdf_checked`/`unverified`; la skill lo difiere con razón («PDF import is a later plan») pero no avisa a Josemi si la empresa no es SEC.
- **m6. Paso 5 omite Graham y las métricas de pares.** La spec dice «Get metrics, Graham criteria and the competitors' metrics». La skill solo ejecuta `valor metrics` para clasificar y deja `graham`/`compare` en el contrato sin usarlos; probablemente `report-tables` ya los incluye, pero la skill no lo dice.
- **m7. El paso 1 no dice qué hacer tras elegir candidato.** Si `candidates` tiene más de 3, `in_scope` no viene; al elegir uno la skill no manda repetir `find <ticker>` para obtenerlo y confía en que `fetch` dé `out_of_scope`. Funciona, pero a costa de un fetch. La guía `references/*` y `templates/note.md` que la skill cita aún no existen (Tasks 14/15), lo que es esperable pero deja el flujo no verificable de extremo a extremo.

## Mutaciones (p4-13)
Las 9 filas (opción inventada en contrato, campo inventado en contrato, opción no listada en la skill, código inexistente, campo inexistente en la skill, campo de una palabra, código bajo una orden que no lo define, código retirado del contrato, código inexistente en la skill) tienen `old` una vez y mueren por aserción en la prueba correspondiente. Faltan filas para lo que I3 enseña que sobrevive (campo o código en la orden equivocada, valores de enumeración).
