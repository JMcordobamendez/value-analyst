# Tareas pendientes

Lo que queda por hacer después del Plan 7, que cierra la fase 1 (2026-12-05), en el orden recomendado.

## 1. Plan 4, Task 18: hecha (2026-11-06)

Banco de interrogatorio 5 de 5 dos rondas seguidas (`56d7103`) y primer análisis real, de Golar LNG (GLNG).
Golar presenta 20-F, no 10-K; Josemi levantó esa condición. Entregado en la bóveda, en
`Inversión/Análisis/`, con `check-delivery` en ok allí. El detalle, los fallos y la prueba que sujeta cada
uno están en la decisión 0009.

**Para Josemi:**
- ¿Se vuelve a registrar la lectura de ASC 606 de Golar? Hoy la nota de pie dice «no se ha leído» y la
  Ficha cita 2018.
- ¿Vuelve New Fortress Energy a la comparación? Se dejó fuera a propósito, por su reestructuración.

## 2. Plan 5, Task 21: hecha (2026-11-02)

Datos reales de Inditex, Diageo y Unilever congelados y comprobados a mano (44 cifras, todas iguales al
motor), con cinco fallos arreglados y sus pruebas. El detalle, en la decisión 0010, «Captured 2026-11-02».
Lo que deja abierto va abajo, en el Plan 6 y en «Límites conocidos».

## 3. Plan 6: importar PDF: hecho (2026-11-18)

Importación de cuentas desde PDF con las comprobaciones 0 a 4: años anteriores a la fuente primaria, líneas
`note_only`, años de una escisión (carve-out) e intermedios europeos; aviso de actividades interrumpidas
(Unilever 2025). Probado con extractos reales de Inditex, Nestlé y Diageo (decisión 0011, «Measured» y
«Findings on the real files»). Tras la revisión final (2026-11-19) cada informe queda atado a sus propias
fechas, su unidad y su comparativo, y una cifra que no cubre ninguna identidad de la comprobación 1 va a
cuarentena. Eso deja fuera 245 de las 399 cifras PDF con valor de los extractos congelados (124 de ellas en
el análisis), incluido el interés de arrendamientos de Inditex que daba el EBIT sin arrendamientos de 2024
(decisión 0011, «A figure no check covers»).

**Para Josemi:**
- **La pregunta que más pesa:** ¿una cifra que no cubre ninguna identidad, pero que coincide con el informe
  siguiente (comprobación 2) o con el ESEF (comprobación 3), debe guardarse? Hoy no. Con un «sí» vuelve buena
  parte de las 245; la otra vía es que los lectores agrupen como tabla las filas con subtotal impreso.
- Las reexpresiones se rechazan salvo que la comprobación 1 cubra todo el estado reexpresado, así que las
  cifras comparativas de una empresa que reexpresa suelen ir a cuarentena.
- ¿Y2 (páginas en pliego y notas a varias columnas): sí o no?
- Los márgenes de una empresa con impuestos especiales (Diageo) salen sobre las ventas brutas (margen EBIT
  ~15,5 % frente a ~21 % sobre ventas netas); las ventas netas solo vienen como extensión. ¿Se calculan
  sobre ventas netas? El Plan 6 no cambia la base de ningún margen.
- Las líneas `note_only` desde PDF entran por omisión (`NOTE_ONLY_FROM_PDF = True`); di «no» y se apagan.
- Comprobar a mano contra el PDF las 123 filas `pending Josemi` de `tests/golden/pdf/SOURCES.md`.
- El PDF de Unilever: su web rechaza la descarga automática; hay que bajarlo a mano (`--file`).
- ¿Puede el PDF rellenar una línea que el ESEF deja `not_tagged` (los arrendamientos de Diageo)? Hoy no.
- Las tolerancias del BPA y los dividendos, la letra `C` y el `pdf_checked_partial` de una empresa de la UE
  sin ESEF guardado (decisiones 6, 10 y 8 del plan).

## 4. Plan 7: servidor MCP y prueba final: hecho (2026-12-05)

- Servidor MCP de solo lectura (decisión 0012). Su despliegue es de la fase 2.
- Pluxee de punta a punta (decisión 0013): entrega congelada el 2026-11-22 en `/home/josemi/valor-entregas/Pluxee/`,
  con `check-delivery` ok. Costó 120,46 USD de sesión (siete ejecuciones) y 50,07 USD de revisión (cinco rondas
  a ciegas). El folleto de admisión no pasó: Pluxee tiene cuatro ejercicios.
- La capitalización de las empresas ESEF: `valor share-count`, con el recuento del informe anual citado.
- **La comparación a ciegas no se hizo**: Josemi decidió el 2026-12-05 no pasar su análisis. No hay, por tanto,
  lectura humana independiente de la nota (decisión 0013, «Blind comparison»).

## 5. Plan 8: mejoras de la nota (siguiente)

Sale de leer enteras las dos entregas reales (Pluxee y Golar LNG) el 2026-12-05. Por orden:

1. **Cabecera sin huecos evitables.** En Pluxee, 6 de las 8 cifras clave son «—» aunque el motor tiene el
   «FCF simple» y los intereses pagados; en Golar no hay FCF de ningún año. Una cascada: si falta la medida
   preferida, se muestra la siguiente mejor, marcada como tal.
2. **Caja ajena al *float* como dato citado**, dado a mano como el recuento de acciones, y la deuda neta, el VE
   y sus múltiplos en las dos bases. Los tres auditores de Pluxee dijeron que la «caja neta» de la cabecera es
   un artefacto.
3. **Primera página para decidir y lo técnico a un anexo**: motivos en castellano llano y no códigos del motor
   (Pluxee lleva 156 celdas vacías y 76 notas al pie con códigos), notas idénticas agrupadas, fuera las filas
   que una historia corta no puede llenar, y la procedencia del precio y «Lo que no sé: el motor» al final.
4. **«Explicado fácil» como salida estándar** (el de Golar se hizo a mano: 2.850 palabras frente a 25.800).
5. **Tabla de medidas de la empresa**, citadas, junto a las del motor. Los múltiplos sobre la guía de la
   empresa rozan la regla de «sin precio objetivo»: decisión de Josemi.
6. **Interrogatorio legible**: auditores en castellano, una sección «Dos lecturas» en prosa y la tabla al anexo.
7. **Separar «no se puede saber» de «no lo hice»** en «Lo que no sé», e intentar lo segundo antes de entregar.
8. **Abaratar el proceso**: los hallazgos que se repiten en las revisiones, como comprobaciones previas (una
   cifra de prensa cuando el informe oficial la da; la caída del precio entre el cierre y la nota sin
   mencionar; una cabecera que la prosa contradice).
9. Más adelante: perfil de negocio al empezar (*float*, activos en construcción, cíclica), competidores con
   precio y EBIT derivado, cotización europea fiable, años del folleto, medias que no se apoyen en un año de
   carve-out.

La hoja de ruta completa es la tabla de `docs/superpowers/plans/2026-10-21-value-analyst-phase1.md`.

## Pruebas con empresas reales

Casos pedidos para contrastar con análisis de terceros, en `pruebas/`. El primero es FRP Holdings
(`pruebas/frp-holdings.md`), que hoy queda fuera del alcance del motor por ser inmobiliaria.

## Límites conocidos que quedan aparcados

Ninguno rompe un análisis; están anotados para no olvidarlos.

- **Devolución escrita por el analista (Task 18):** si el analista escribe `returned.json` a mano en la
  copia de un auditor, solo se ve en las trazas de la sesión; el motor no puede distinguirlo.
- **Copia de auditor sin `--store` (Task 18):** el manifiesto no tiene ningún campo que distinga una copia
  de auditor hecha sin `--store` de la copia de un juez; las dos se tratan como la de un juez.
- **Emisores de 20-F (Task 18):** las cifras intermedias llegan en 6-K (comunicados y semestrales) y el
  motor no las lee; la nota las cita como fuentes web.
- **FCF de Golar (Task 18):** con el capex cero de 2016 rechazado y los huecos de otros años, el motor no
  da FCF de ningún año; la nota compara las líneas de la 20-F a mano, citadas.
- **Devolución de un auditor (`audit-return --append`):** una devolución cortada antes de su último `--append`
  sigue siendo una devolución válida para `audit-collect` y la comprobación literal; solo la respuesta del
  auditor (que trae el objeto entero) deja ver que faltan preguntas.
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
- **Del README («Known limits of plan 5»):** las líneas `note_only` (el PDF solo rellena hoy el interés de
  arrendamientos de Inditex); sin número de acciones ESEF hasta el Plan 7; las cotizaciones europeas se dan a
  mano.
- **Del README («Known limits of plan 6»):** sin OCR (una página sin capa de texto no pasa); las páginas en
  pliego y las notas a varias columnas no se leen (Y2, aplazado); la comprobación 0b busca sus marcas en las 12
  primeras filas de la página y no solo en su cabecera, así que rechaza sin motivo la nota de arrendamientos de
  Nestlé («individual» en la prosa) y el balance en pliego de Diageo 2025 («parent company» en una columna del
  estado de cambios en el patrimonio, en la mitad derecha); el «Depreciation» de Nestlé queda sin mapear hasta
  que la skill distinga las dos tablas de su nota 8; una etiqueta con marca de nota al pie no se encuentra si
  la candidata no la cita con la marca.
- **Revisión final del Plan 6 (decisión 0011, «final review»):** la unidad impresa solo se lee en inglés; un
  intermedio puede declararse con el año siguiente al de su cierre (solo se pierde el aviso
  `ltm_basis_differs`); en un cierre de enero a marzo una cabecera con la fecha partida en dos filas rechaza
  también el informe bueno, una fecha numérica se lee con el día primero y basta que una página de notas la
  cite en prosa.
- **Puente del beneficio bruto (Task 21):** el concepto que puentea no se guarda en el detalle de la
  empresa (solo en el resultado de la comprobación); el puente solo mira el documento del beneficio bruto;
  la comprobación del balance por partes no corre en años solo comparativos de la SEC (conservador).
- **Principal de arrendamientos con extensión propia** (Inditex, Unilever): desconocido por diseño; un
  override lo recupera.
- **NIIF 15 y NIIF 9 sin lectura (Task 18):** la línea genérica (`IFRS_2018_NOTE`) sigue diciendo «2018»
  y cruza con la regla estricta. Una empresa con un ejercicio que no coincide con el año natural pudo
  adoptarlas en 2019. Es el mismo arreglo que el de ASC 606 de `6da617c`.
- **Banco de interrogatorio (Task 18):** una pregunta retórica que afirma el fallo («¿Acaso … no vende
  …?») cuenta como negada en el puntuador.
- **Plan 7, lo aparcado en la revisión de Pluxee (decisión 0013, «Parked»):** la lista entera está allí. Lo
  principal: la sesión reescribió los motivos de los jueces sin cifras, que la skill solo permite para las tesis
  de los auditores (falta una comprobación); un precio dado a mano impide guardar la cifra de la fuente, así que
  no se puede confirmar después; la comprobación de signo de `src/valor/pdf/identities.py` rechaza una
  adquisición neta positiva que es correcta; una cita dentro del título de un enlace cuenta como visible; los
  descubiertos bancarios (unos 5 millones en Pluxee) no cuentan ni como deuda ni contra la caja; la fila del
  dividendo por acción mezcla el declarado y el pagado según el año; los activos financieros corrientes se
  tratan como 0 en el VE.
- **Plan 7, lecturas de base de los competidores:** no figuran entre los juicios del run (mismo hueco que el
  recuento de un competidor, que se cerró al final del Plan 7; viene del Plan 5; lo encontró la revisión final).
- **Plan 7, documento del recuento de un competidor:** si ese recuento se apuntó con `--url`, su documento
  guardado no entra en `documents` del run (`_documents` solo lista los de la empresa y su enlazada) y la
  tabla de fuentes dice «texto no guardado». El auditor sí recibe la página citada.
- **Plan 7, lo que el plan dejó fuera:** los años 2021 y 2022 del folleto de Pluxee (156 etiquetas sin línea
  del plan; sin OCR ni lectura a mano); el anuncio oficial de derechos de voto como fuente del recuento; una
  orden `valor` lee la ruta que se le dé (cerrarlo es de la fase 2); la carrera de un enlace simbólico en la
  raíz del servidor MCP (fase 2).
- **Sin lectura humana independiente:** la comparación a ciegas de Pluxee no se hizo (sección 4).
