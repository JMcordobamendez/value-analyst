# FRP Holdings (FRPH): análisis manual

Fecha: 2026-11-04. Hecho a mano, fuera del motor `valor`. El motor no admite FRP porque su SIC es 6500
(inmobiliaria) y porque cambió el cierre del ejercicio en 2016-2017 (ver `frp-holdings.md`).

**Reglas de este documento.**
- Sin precio objetivo y sin veredicto de compra o venta.
- Cada cifra lleva su fuente.
- Las estimaciones mías van marcadas **[E]**, con su supuesto al lado.
- Lo que no he encontrado se dice: «no consta».
- Las cifras van en miles de dólares (US$ miles) salvo que se diga otra cosa.
- **Prueba a ciegas:** escrito sin abrir las transcripciones de los dos vídeos ni ninguna tesis de
  inversión publicada sobre FRP. La comparación con los vídeos viene después, en
  `frp-holdings-comparacion.md`.

**Claves de las fuentes.** Todos los ficheros están en `~/.cache/frph/txt/`, descargados de EDGAR.

| Clave | Documento |
|---|---|
| K25 | 10-K del ejercicio 2025, presentado el 2026-04-15 |
| K24 | 10-K del ejercicio 2024, presentado el 2025-03-18 |
| K23 | 10-K del ejercicio 2023, presentado el 2024-03-26 |
| K18 | 10-K del ejercicio 2018 |
| Q1'26 | 10-Q del primer trimestre de 2026, presentado el 2026-05-14 |
| Q2'26 | 10-Q del segundo trimestre de 2026, presentado el 2026-08-06 |
| PX | Proxy (DEF 14A), presentado el 2026-04-16 |
| CF | XBRL `companyfacts` de la SEC |
| NT | NT 10-K, presentado el 2026-03-31 |
| 8-K | 8-K del 10 de abril, 12, 13 y 15 de mayo y 4 de agosto de 2026 |

Los informes de trabajo con el detalle de cada número están en `~/.cache/frph/reports/`:
- A: negocio
- B: histórico financiero
- C: valor de los activos (NAV)
- D: directivos
- E: riesgos

---

## 1. Resumen

- **Qué es.** FRP es una sociedad anónima normal (C-corp), no un REIT. Tiene cuatro negocios.
  - **Regalías mineras.** 14 canteras de áridos en Florida, Georgia y Virginia, unos 16.640 acres en
    propiedad. Las explotan Vulcan, Martin Marietta, Cemex, Quikrete y The Concrete Company. FRP no pone
    casi coste.
  - **Pisos de alquiler en sociedades conjuntas.** 1.827 viviendas, el 77 % en Washington D. C. y el
    resto en Greenville (Carolina del Sur).
  - **Naves industriales en Maryland**, hoy medio vacías.
  - **Promoción.** Suelo y proyectos de naves en Florida y Nueva Jersey, y de viviendas en Greenville,
    Estero y Washington D. C.
- **Tamaño.** Tiene 25 empleados y 19,2 millones de acciones. Los fondos propios atribuibles son 428.946
  a 30-06-2026, unos 22,34 $ por acción (K25 p.5-6; Q2'26).
- **Rentabilidad.** El beneficio contable es casi nulo: 3.330 en 2025, 96 en los doce meses hasta junio
  de 2026 y pérdidas en los dos trimestres de 2026. El flujo de caja operativo es sano: 29.677 en 2025.
  La diferencia está en tres partidas:
  - la amortización;
  - los intereses;
  - las pérdidas contables de las sociedades conjuntas de pisos, de −9.105 en 2025 (informe B; K25 p.61).
- **NAV a 30-06-2026.** Con los activos valorados por sus ingresos y supuestos marcados, sale **entre
  21,8 y 29,3 $ por acción después de impuestos (central 25,7)**, y entre 25,3 y 35,2 $ antes de
  impuestos (informe C, §0). El valor en libros es 22,34 $. Antes de capitalizar los gastos
  generales, el NAV central queda unos 3 $ por encima del valor en libros.
- **Dos efectos que se compensan en el NAV.**
  - Las canteras están en libros por 47,7 millones, pero rinden unos 15 millones al año. Valen mucho
    más que su coste contable.
  - Los pisos de Washington D. C. están en libros por encima de lo que su NOI actual justifica a los
    tipos de capitalización de hoy.
- **Lo que no entra en ese rango y pesa más que cualquier otro supuesto: los gastos generales de la
  sociedad.**
  - Fueron 12.965 en los doce meses hasta junio de 2026: 10.655 en 2025, más 7.772 en el primer semestre
    de 2026, menos 5.462 del primer semestre de 2025 (K25; Q2'26).
  - Si se capitalizan al 7 % como lo haría un comprador [E], restan **unos 9,6 $ por acción antes de
    impuestos y unos 7,2 $ después**. Al ritmo del primer semestre de 2026, anualizado, restan unos 11,6 $
    antes de impuestos y 8,7 $ después.
  - **Restados del NAV central después de impuestos, el NAV queda por debajo del valor en libros:
    entre 17 y 18,5 $ por acción al 7 %, y entre 15,5 y 19,3 $ con tipos del 6 % al 8 % [E].** Ver §5.4.
- **Lo que más pesa en la valoración:**
  - el tratamiento de los gastos generales;
  - el múltiplo de las regalías mineras, sin ninguna transacción que lo ancle;
  - el tipo de capitalización de los pisos, con poco capital propio delante de 250 millones de deuda
    proporcional;
  - si se da o no crédito a los activos de promoción (unos 178 millones en libros, sin el fondo de
    comercio).
- La cotización va aparte, en la caja de datos de §1.1, sin compararla con el NAV.

### 1.1 Datos de mercado

| Dato | Valor | Fuente |
|---|---|---|
| Cierre del 2026-06-30 | 24,99 $ | Q2'26, nota de opciones |
| Cierre del 2026-11-03 | 18,44 $ (cierre anterior 18,86 $) | Alpha Vantage, **sin confirmar a mano** |
| Precio implícito de la compra familiar del 2026-03-23 | Unos 20,90 $ | 13D/A n.º 3 [E] |

Entre junio y noviembre la cotización cae un 26 % según Alpha Vantage. Hay que confirmarlo con una
segunda fuente antes de usarlo.

## 2. El negocio

### 2.1 Regalías mineras (informe A §3; K25 p.35, 42, 52)

**Las canteras.**
- 14 canteras y unos 16.640 acres en propiedad plena.
- Se explotan 10, con 15.058 acres. Hay 4 alquiladas sin explotar, con 1.582 acres.
- Aparte está **Brooksville**: 4.280 acres en una sociedad 50/50 con Vulcan. FRP cobra el 100 % de la
  regalía y el terreno tiene permisos para 5.800 viviendas.

**Cómo se cobra.**
- La regalía es un porcentaje del precio medio de venta por tonelada del año anterior (carta del
  consejero delegado, K25 p.31).
- Si un yacimiento se agota pero el inquilino sigue necesitando la finca, paga un alquiler mínimo.
- El inquilino carga con la restauración y el medio ambiente, «al menos en lo que exija la ley» (K25
  p.6).
- Los costes de FRP son casi nulos: 65 de gastos operativos y 310 de impuesto sobre la propiedad frente
  a 14.380 de ingresos en 2025.

**Volumen y precio.**

| Año | Toneladas, canteras propias | Toneladas, Brooksville |
|---|---|---|
| 2023 | 9.569.000 | 239.000 |
| 2024 | 9.351.000 | 203.000 |
| 2025 | 8.845.000 | 198.000 |

- Total 2025: unos 9,04 millones de toneladas (K25 p.42).
- En 2025 la regalía por tonelada subió un 12,8 % sin contar un ajuste del año anterior (K25 p.52). Los
  ingresos subieron un 11,9 % con unas 500.000 toneladas menos.
- En el primer semestre de 2026 las toneladas suben un 7,3 % y el precio por tonelada un 5,9 %. El NOI
  minero sube un 15 % en el primer trimestre y un 12 % en el segundo (Q1'26 p.30, 36; Q2'26 p.30, 38).
- El consejero delegado esperaba volúmenes «planos, si no algo a la baja» en 2026 (K25 p.31). Por ahora
  van mejor que eso.

**Lo que no consta.**
- El porcentaje de regalía.
- Los vencimientos de los contratos.
- Las reservas y la vida de las minas. K25 Item 2, p.14 dice que los contratos no obligan a los
  inquilinos a dar informes técnicos. El único dato de vida es un contrato con «20 años de vida
  restante estimada» (K24).

**Concentración.** Vulcan es el 26 % de los ingresos consolidados de 2025 y el 26,4 % del primer
semestre de 2026 (K25 Nota 14; Q2'26 p.16). Eso son unos 11,1 millones [E: 26 % × 42.846], **unos tres
cuartos de los ingresos mineros**, suponiendo que todo lo de Vulcan sea minero.

**La «segunda vida» del suelo.**
- Fort Myers tiene 1.907 acres.
  - K24 y K25 dicen que hay aprobación para 105 parcelas residenciales de un acre cuando acabe la
    extracción.
  - Q2'26 p.24 habla ahora de buscar permisos para **497 viviendas**, ligado a la prolongación de Alico
    Road.
  - El cambio no se explica en el 10-Q.
- Brooksville, ya descrito arriba.
- En total hay 6.187 acres de «segunda vida significativa». Ninguno tiene fecha (informe A §3).

### 2.2 Pisos de alquiler (informe A §1.4; K25 p.37-39, 49-50; Q2'26 p.22-23)

| Edificio | Viviendas | FRP | Contabilidad |
|---|---|---|---|
| Dock 79 (D. C.) | 305 | 52,8 % (66,0 % antes de vender el 20 % en 2022) | Consolidado |
| The Maren (D. C.) | 264 | 56,3 % (70,41 % antes de esa venta) | Consolidado |
| The Verge (D. C.) | 344 | 61,37 % | Puesta en equivalencia |
| Bryant Street (D. C.) | 487 | 72,1 % | Puesta en equivalencia |
| Riverside (Greenville) | 200 | 40 % | Puesta en equivalencia |
| .408 Jackson (Greenville) | 227 | 40 % | Puesta en equivalencia |

- **Ocupación.** La media fue del 93,0 % en 2025 (92,7 % en 2024). Bajó al 92,1 % en el primer trimestre
  de 2026 y al 93,2 % en el segundo, frente al 94 % del año anterior en ambos.
- **NOI.** El NOI proporcional de pisos cae un 12 % en el primer trimestre de 2026 y un 9 % en el
  segundo. La empresa lo atribuye a la sobreoferta en D. C., a más descuentos al inquilino, a impagos y
  a costes más altos (Q1'26; Q2'26).
- **Renovaciones.** Solo renuevan entre el 51 % y el 71 % de los inquilinos (Q2'26, informe E §4).
- **El mercado de D. C.** Matthews da una tasa de pisos vacíos del 4,6 % en el tercer trimestre de 2026.
  El sureste de la ciudad, donde están Dock 79 y The Maren, es el submercado más apretado, con un 3,3 %.
  The Verge está en Buzzard Point (1800 Half St, K25), al lado, y no consta en qué submercado lo cuenta
  Matthews. **Bryant Street, el mayor de los cuatro, está en el noreste** (500 Rhode Island Ave NE, K25).
  No consta el dato de ese submercado.
  El ritmo de entregas de obra nueva ha bajado un 49 % en doce meses (informe E §4, Matthews Q3 2026).
- **La pérdida contable.** Bryant Street y The Verge pierden dinero en contabilidad. Tienen mucha deuda y
  mucha amortización: la cobertura de intereses de Bryant Street es de unas 0,98 veces [E] (informe E
  §1.4).

### 2.3 Naves industriales (informe A §1.1; K25 p.51-52; Q2'26 p.35)

- Diez edificios en Maryland: 773.356 pies² de naves más 33.708 pies² de oficina.
- **Ocupación a 30-06-2026:** 49,4 % alquilado y 47,5 % ocupado.
  - Sin 755 Chelsea Road, una nave especulativa de 258.279 pies² vacía al 100 %, la ocupación es del
    69,9 %, frente al 77,9 % de un año antes.
  - Hubo un desahucio y varios contratos vencidos.
- **La comparación con el mercado.** La tasa de naves vacías en Baltimore es del 8,9 % (Cushman &
  Wakefield, tercer trimestre de 2026), así que la de FRP es mucho peor que la media.
  - Parte del problema puede ser del submercado: Marcus & Millichap señala Harford County, donde están
    Cranberry Run y Chelsea, como el submercado más débil de la costa este a principios de 2026
    (informe C §3.3).
  - Otra parte puede ser de las propias naves [E].
- **Lo que dice la dirección.** Unos 400.000 pies² vacíos darían 3-3,5 millones de NOI a rentas de
  mercado y con poca inversión (K25 p.46-47). Es una afirmación de la dirección sin comprobar.

### 2.4 Promoción (informe A §1.3 y §4)

**Naves propias.**

| Proyecto | Participación | Tamaño | Estado |
|---|---|---|---|
| Lakeland (Florida) | 100 % | 201.420 pies² | Retrasada al tercer trimestre de 2026 |
| Davie (Florida) | 100 % | Unos 183.000 pies² | Retrasada al tercer trimestre de 2026 |
| Camp Lake (Florida) | 95 % | 377.892 pies² | Primera nave en el primer trimestre de 2027 |

La dirección espera **unos 9,3 millones de NOI para FRP** cuando las tres estén estabilizadas, hacia
2028 (K25 p.32, 47).

**Altman Logistics**, comprada el 21-10-2025.
- Precio: 33,5 millones en efectivo, 23,5 millones netos.
- Fondo de comercio: 6.893.
- Gastos de la compra: 2,5 millones.
- Trae participaciones del 8,5-10 % en Delray, Hamilton y Parsippany, que son «promoción para vender»,
  y el suelo de Southwest Ranches, comprado en julio de 2026 por un precio que no consta (K25 Nota 17;
  Q2'26 p.27).

**Viviendas.**
- Woven (Greenville, 214 viviendas, 64,85 %, proyecto de 87,8 millones, final de 2027).
- Estero (Florida, 16 %, final de 2027).
- Riverfront fases III/IV (D. C., unas 590 viviendas, permisos del 10-10-2025, obra a empezar en tres
  años).
- Buzzard Point (D. C., 50 %, fase previa).

**Préstamo a promotor.**
- Aberdeen Overlook: 31,1 millones al 10 %, más un 20 % de rentabilidad preferente.
- A 30-06-2026 se han vendido 248 de las 344 parcelas, por 32,5 millones. FRP ha aportado 28,7 de los
  31,1 millones comprometidos y ha reconocido 7,4 millones de beneficio (Q2'26 p.37).

**Inversión prevista.**
- 75 millones en 2026 y 114 millones después (K25 p.56).
- A junio: 42 millones para el resto de 2026 y 112 millones para 2027-2030. Esta segunda cifra incluye
  ahora el mantenimiento, así que no es comparable (Q2'26 p.46).

## 3. Trece años de cifras (informe B)

### 3.1 Cuenta de resultados y caja

| Concepto | 2022 | 2023 | 2024 | 2025 | 12 meses hasta jun-2026 |
|---|---|---|---|---|---|
| Ingresos | n. d. | 41.506 | 41.774 | 42.846 | 43.367 |
| Beneficio operativo | 7.996 | 11.700 | 11.704 | 7.028 | 5.017 |
| Resultado de sociedades conjuntas | −5.721 | −11.937 | −11.359 | −9.105 | −9.729 |
| Beneficio neto atribuible | 4.565 | 5.302 | 6.385 | 3.330 | 96 |
| Flujo de caja operativo | 22.338 | 32.971 | 28.986 | 29.677 | 28.262 |
| Inversión en inmuebles | 27.615 | 11.217 | 51.194 | 51.137 | 69.495 |
| Inversión en sociedades conjuntas | 21.578 | 46.693 | 16.372 | 20.380 | 30.532 |

(Fuente: informe B, a partir del XBRL y de los 10-K.)

**El cambio de ejercicio.**
- El ejercicio cerraba en septiembre hasta el de 2016.
- Hay un trimestre de transición, de octubre a diciembre de 2016, recogido en el 10-K de 2017.
- Desde 2017 cierra en diciembre (informe A §7; CF).
- Los ingresos de 2017 se presentaron primero como 43.191 y se rehicieron a 15.602 al pasar a
  operaciones interrumpidas lo vendido en 2018.

### 3.2 Valor en libros por acción

- Pasó de 9,31 $ (septiembre de 2015) a 22,42 $ (diciembre de 2025), con el desdoblamiento 2 por 1 del
  12-04-2024 ya ajustado. Es un **8,95 % anual compuesto**.
- El número de acciones bajó un 0,24 % al año (informe B).
- **La mayor parte de ese crecimiento salió de tres partidas puntuales, no de beneficio recurrente.**
  Suman unos 199 millones de los unos 246 millones que crecieron los fondos propios [E]:

| Año | Origen | Total | Parte de FRP | Tipo |
|---|---|---|---|---|
| 2017 | Revalorización de Dock 79 al consolidarlo | 60.196 | 39.727 | Bruto, antes de impuestos |
| 2018 | Venta de las naves y su explotación hasta la venta (operaciones interrumpidas) | 122.129 | 122.129 | Neto de impuestos |
| 2021 | Revalorización de The Maren al consolidarlo | 51.139 | 37.174 | Bruto, antes de impuestos |

(Fuentes: K25 p. de Dock 79 y The Maren: «of which $20,469,000 / $13,965,000 was attributed to the
noncontrolling interest»; XBRL `IncomeLossFromDiscontinuedOperationsNetOfTax` de 2018.)

- **ROE de 2025:** 0,8 % (informe B).

### 3.3 Balance y deuda

**Caja.** Bajó de 177.497 (2022) a 105.361 (diciembre de 2025, de los que 11.394 están restringidos) y a
100.975 (junio de 2026) (informe B; Q2'26).

**Deuda consolidada.**
- Era de 178.557 en diciembre de 2022 y de 178.853 en diciembre de 2024. Subió a 192.554 en diciembre
  de 2025 y a 214.618 en junio de 2026 (K25 Nota 4; Q2'26).
- El grueso es el préstamo de TIAA sobre Dock 79 y The Maren: 180.070 a tipo fijo del 3,03 %, solo
  intereses, con vencimiento el 1-4-2033.
  - Su valor razonable es de 148.736, un 17 % por debajo del nominal (K25 Nota 11).
  - **No vence deuda consolidada en 2026 ni en 2027.** En 2028 vencen 13.888 (K25 Nota 4).
- La línea de crédito de Wells Fargo es de 50 millones, con 11 millones dispuestos a junio de 2026.

**Deuda proporcional**, la que corresponde a FRP incluidas las sociedades conjuntas: 277.451 en
diciembre de 2025 y 306.334 en junio de 2026 (K25; Q2'26; informe E §0).

**Recompras.** 5,7 millones (2018), 8,2 (2019), 21,3 (2020), 2,0 (2023) y 0,46 (2025). **Nunca ha
pagado dividendo** (informe D §4; K25 Item 5).

### 3.4 Caja disponible y usos previstos [E]

| Fuentes y usos | Importe | Fuente |
|---|---|---|
| Caja a 30-06-2026 | 100.975 | Q2'26 |
| De ella, restringida (el 10-Q no aclara si incluye los 10 millones de FRP Guaranty) | 11.570 | Q2'26 |
| Disponible en la línea de crédito | 38.590 | Q2'26 |
| Flujo de caja operativo de los últimos doce meses | 28.262 | Informe B |
| Impuesto de las zonas de oportunidad, a más tardar el 15-04-2027 | Unos 31.000 | K25 Nota 8 |
| Inversión prevista, resto de 2026 | 42.000 | Q2'26 p.46 |
| Inversión prevista, 2027-2030 | 112.000 | Q2'26 p.46 |
| Compromisos firmados a 31-12-2025: promoción | 56.100 | K25 Nota 13 |
| Compromisos firmados a 31-12-2025: préstamos a promotores | 13.600 | K25 Nota 13 |

- Los compromisos firmados se solapan en parte con la inversión prevista.
- La línea de crédito ya financia un «préstamo puente» a Woven.
- Lo único que saco de aquí: **el impuesto de 2027 y la inversión tiran de la misma caja.**

## 4. La dirección y el gobierno (informe D, más comprobaciones mías)

### 4.1 Quién manda

- **Consejero delegado.** John D. Baker III, de 41 años, desde mayo de 2024. Fue director financiero de
  2019 a 2024 y es hijo del presidente.
- **Presidente ejecutivo.** John D. Baker II, de 77 años. Fue consejero delegado de Florida Rock
  Industries de 1996 a 2007, cuando la vendió a Vulcan por unos 4.200 millones al cierre (nota de prensa de Vulcan, no comprobado en EDGAR).
- **Presidente y director de operaciones.** David H. deVilliers III, hijo del vicepresidente del
  consejo.
- **Director financiero.** Matthew C. McNulty, desde mayo de 2024 (PX).
- En 2024 cambió de golpe todo el equipo de arriba. De los siete altos cargos del proxy, cuatro son de
  las familias Baker o deVilliers: Baker II, Baker III, deVilliers Jr. y deVilliers III (PX).
- Las cifras de la venta de Florida Rock y de Patriot salen de notas de prensa (informe D), no de los
  documentos de FRP. No las he comprobado.

### 4.2 Propiedad

- **Familia Baker:** en torno al **35 %** (K25, factores de riesgo).
- **Consejeros y directivos juntos:** 24,0 % (PX).
- **Estructura:** una sola clase de acciones, sin píldora venenosa y con el consejo entero elegido cada
  año. Cinco de los nueve consejeros son independientes.
- **Compra de 2026.**
  - El 2026-03-23 el fideicomiso de Baker II compró 478.468 acciones a CLB 1965, LLC por unos 10 millones
    «con fondos propios», unos 20,90 $ por acción [E] (13D/A n.º 3, presentado el 2026-03-25).
  - Que CLB 1965 sea de la familia es una inferencia mía [E]: el proxy la agrupa con Cynthia P. Ogden. El
    13D/A no lo dice.
  - El dinero no salió de la empresa.
- **Compras en bolsa en 2025:**
  - Baker II: 14.971 acciones (carta del consejero delegado, K25; 13D/A).
  - Baker III: 4.166 acciones (carta del consejero delegado, K25).
  - McNulty: unas 2.000 acciones. Esta cifra sale de un agregador de terceros, no de su Formulario 4.
- **Ventas:** deVilliers III y deVilliers Jr. vendieron el 31-12-2025, en la fecha en que se les liberaban
  acciones (*vesting*). Parecen ventas para pagar impuestos [E, dato de agregador].

### 4.3 Retribución

- **Consejero delegado:** 1,18 millones en 2025 (PX).
- **Bonus:** fue del 92 % del sueldo, **por debajo del objetivo del 100 %**. El máximo es el 125 % (PX).
- **Cómo se mide el bonus** (PX). Tiene dos partes:
  - **El 65 % es el «NOI+»:** el NOI de todos los segmentos *menos el minero*, contando también la parte
    de los socios de las sociedades conjuntas, más los «eventos de beneficio y de caja» antes de
    impuestos. Su objetivo era de 43,95 millones, y no consta lo que se logró.
  - **El 35 % son los pies² alquilados.** En 2024 este peso era solo del 5 %, y el objetivo pasó de 8.842
    a 133.476 pies².
  - No se mide por valor por acción ni por rentabilidad del capital.
- **Contexto del año, que no es la métrica del bonus:**
  - el beneficio neto cayó un 47,8 % (K25);
  - la rentabilidad total para el accionista de la tabla del proxy pasó de 134 a 100 (PX).
- **Votaciones de la junta** (8-K del 2026-05-13):
  - La retribución de los directivos, en voto consultivo, tuvo 12.758.112 votos a favor y 294.780 en
    contra (98 % a favor).
  - El plan de acciones de 2026, de 1,5 millones de acciones y una dilución potencial del 8,7 %, tuvo
    10.122.237 a favor y 2.614.214 en contra (alrededor de un 20 % en contra).

### 4.4 Lo contable y lo de auditoría

Lo he comprobado yo en EDGAR.

- **El 10-K de 2025 salió tarde.**
  - El NT 10-K del 2026-03-31 pide más tiempo para cerrar las cuentas y la auditoría, y dice que no hay
    desacuerdos.
  - El 10-K se presentó el 2026-04-15, último día de la prórroga.
  - Los años anteriores salió en marzo.
- **Hubo dos cambios de auditor en un año.**
  - Hancock Askew, auditor durante 19 años, fue absorbido por Baker Tilly, que firmó las cuentas de 2025
    (K25 p.93; PX).
  - El 8-K del 2026-05-15 informa de que Baker Tilly fue cesado y de que Forvis Mazars se nombra para
    2026 tras un concurso. Dice que no hubo desacuerdos ni «hechos que informar».
  - El proxy de abril aún decía que no se había elegido auditor; ya está desfasado.
  - **Forvis Mazars ya había trabajado sobre el ejercicio 2025 antes de ser nombrado.** Según el mismo
    8-K: «The Company engaged Forvis Mazars for income tax provision preparation services, valuation
    services, and technical accounting advisory services for the year ended December 31, 2025».
- **Honorarios de auditoría:** pasaron de 353.615 a 669.928 $ (PX).
- **Asuntos clave de auditoría** (K25 p.92-94):
  - Uno es nuevo: la contabilidad de la compra de Altman como combinación de negocios.
  - El otro, la consolidación de sociedades conjuntas, ya lo tenía Hancock Askew en 2024. Ahora se centra
    en las sociedades nuevas.
- **Lo que no hay:**
  - reformulación de cuentas;
  - debilidad material del control interno;
  - salvedades en la opinión (K25 p.2, 17-18).
- **Fallos menores:**
  - Formularios 4 presentados con ocho días hábiles de retraso en marzo de 2025 (PX).
  - Una diferencia de 157 sin explicar entre el beneficio neto del 10-K (3.330) y el de la tabla de
    retribución del proxy (3.173). El proxy corregido (DEFR14A) del 2026-04-23 repite los 3.173.

### 4.5 Historial de asignación de capital (informe D §4; K18)

- **2015:** escisión del negocio de transporte (Patriot), que se vendió en 2023 por 16,26 $ por acción (prensa, no comprobado).
- **2018:** venta de 40 naves y 3 parcelas en el corredor Baltimore-Washington a una filial de Blackstone
  Real Estate Partners VIII por 347,2 millones, cerrada el 21-05-2018. Lo comprobé en K18. FRP se quedó
  con las canteras y el suelo de D. C.
- **2021-2023:** 160-180 millones parados en caja, con un NOI de solo 17,6 millones a finales de 2021.
- **2025-2026:** compra de Altman e inversión fuerte en promoción.
- **Recompras:** no hubo apenas en los mínimos de 2025, salvo unas 20.000 acciones en diciembre.

### 4.6 Cómo se comunica la dirección (K25, K24 y K23, cartas a los accionistas)

**Señales de franqueza:**
- La carta de 2025 reconoce que «donde nos quedamos cortos fue en preparar la compañía para crecer en
  2026».
- Avisa de que el NOI crecerá poco, de que el FFO bajará y de que 2026 será «un año de luces y sombras».
- La carta de 2024 avisó de un 2025 plano, y así fue.
- El consejero delegado escribe que el mercado «solo da crédito a los activos que producen renta. Lo que
  está en desarrollo sale prácticamente gratis» y que les trata como una historia de «demuéstramelo»
  (K25).

**Cautelas:**
- Hay promesas sin contraste externo: los 9,3 millones de NOI hacia 2028 y los 3-3,5 millones de llenar
  naves, que «puede llevar un año, puede llevar dos».
- La dirección presenta los resultados por NOI y suma de partes, nunca por BPA ni por ROE.
- **Valoración de la propia dirección.** La carta de 2025 habla de «our sum of the parts valuation» y
  dice: «I refuse to believe that the market will continue to look at this company and say "your dollar
  is worth sixty cents"» (K25).
  - Es una afirmación de la dirección.
  - El cálculo de la suma de partes no está en los 10-K. No lo he leído y no lo uso como dato.

## 5. Lo que vale: NAV en rango (informe C)

### 5.1 Método

- Base proporcional a 30-06-2026. La tabla proporcional de la empresa cuadra exactamente con los fondos
  propios: 503.234 − 66.900 − 7.388 = 428.946 (Q2'26 p.29).
- Sustituyo el valor en libros de lo que da renta por un valor según esa renta.
- Dejo lo demás a valor en libros: la promoción, la caja y el resto.

### 5.2 Supuestos y resultado

Todos los tipos y múltiplos de esta tabla son **[E]**.

| Componente | Bajo | Central | Alto |
|---|---|---|---|
| Pisos: NOI proporcional de 12 meses, 17.143, a tipo de capitalización de | 6,25 % | 5,75 % | 5,25 % |
| Pisos: valor neto tras 250.013 de deuda proporcional | 24.275 | 48.126 | 76.520 |
| Naves: valor sin deuda (NOI 3.153 a 6.403; tipo del 7,5 % al 6,5 %) | 42.040 | 68.257 | 89.508 |
| Minas: NOI devengado 14.945 (ingresos GAAP menos costes) por un múltiplo de | 10× | 13× | 16× |
| Minas: valor | 149.450 | 194.285 | 239.120 |
| Promoción a valor en libros, menos el fondo de comercio | 178.354 | 178.354 | 178.354 |
| Caja y corporativo, neto de la línea de crédito | 91.671 | 91.671 | 91.671 |
| **NAV antes de impuestos, por acción** | **25,3 $** | **30,2 $** | **35,2 $** |
| Menos los 66,9 millones de impuesto diferido ya en balance | 21,8 $ | 26,8 $ | 31,7 $ |
| Menos un 25 % adicional sobre la plusvalía sobre libros | **21,8 $** | **25,7 $** | **29,3 $** |

- La tabla resume el informe C, §3.2. Brooksville a valor en libros (7.197) y otros pasivos y minoritarios
  (−7.388) entran en el total, aunque no tienen fila propia.
- Acciones: 19.198.301 a 04-08-2026 (Q2'26, portada).
- Las minas usan la cifra devengada, que es la más baja. Con el NOI de la empresa, de 15.564 en doce meses
  y más cercano a la caja porque el pago atrasado de 2024 se reparte en 20 años, se sumarían unos 0,42 $
  por acción antes de impuestos [E].
- El caso central suma la mitad de la mejora por llenar naves, pero no le resta coste. Si se le restara
  la mitad de los 9 millones del caso alto, bajaría unos 0,23 $ [E].
- Al sustituir los activos de pisos por NOI dividido por el tipo, se pierde la parte de FRP en la caja y
  en las cuentas por cobrar de las sociedades conjuntas, que es de unos pocos millones [E]. Es menor.
- Referencias: valor en libros por acción 22,34 $, y 25,83 $ antes del impuesto diferido.

### 5.3 Las pruebas de mercado que hay (informe C §2-3)

**Pisos.**
- **Venta del 20 % de Dock 79 y The Maren en 2022**, a Steuart Investment Co., por 65,3 millones.
  - Implica unos 326,5 millones por el 100 %.
  - Eso es un 3,9 % sobre el NOI de 2025 [E]. Es la única venta entre partes independientes de un activo
    que FRP conserva, y tiene cuatro años.
  - Al 5,75 % central, esos dos edificios valdrían unos 222 millones.
- **Mercado de D. C.:** tipo medio de capitalización del 5,65 % (Matthews, segundo trimestre de 2026).

**Naves.** En Baltimore el tipo está en torno al 7,1-7,7 % (Lee & Associates y CoStar; los vi en el
resumen de la búsqueda, no en la página).

**Minas.**
- No encontré ninguna transacción que dé un múltiplo de regalía de áridos.
- Las ventas de regalías de Vulcan en 2013 salen a 0,52-0,60 $ por tonelada de producción futura, pero no
  dan el porcentaje y no se pueden convertir a múltiplo.
- La expropiación de 27,6 acres en Lake Louisa se depositó a unos 93.500 $ por acre, frente a unos
  11.700 $ por acre en mi caso central [E]. Es una franja para una carretera y no sirve para valorar el
  resto.

### 5.4 Lo que queda fuera del rango, a propósito

- **Gastos generales** (resta). El NOI de la tabla es antes de esos gastos.
  - Fueron 10.655 en 2025. En el primer semestre de 2026 fueron 7.772, frente a 5.462 un año antes, al
    alza por la integración de Altman (Q2'26). Los 2,5 millones de gastos de la compra no están en esta
    partida, sino en los gastos de promoción (K25 Nota 17).

    | Base de gastos generales | Al 6 % | Al 7 % | Al 8 % | Al 7 %, después de impuestos al 25 % |
    |---|---|---|---|---|
    | Últimos doce meses, 12.965 | 11,3 $ | 9,6 $ | 8,4 $ | 7,2 $ |
    | Primer semestre de 2026 anualizado, 15.544 | 13,5 $ | 11,6 $ | 10,1 $ | 8,7 $ |

    (Todos los tipos son [E]; las cifras son por acción, sobre 19.198.301 acciones.)
  - Un comprador de la empresa entera los capitalizaría. Un accionista que se queda los soporta mientras
    no se repartan sobre una cartera más grande.
  - **Es la mayor partida que separa el NAV de los activos del valor para el accionista.** Restada del
    NAV central después de impuestos (25,7 $), deja **entre 17,0 y 18,5 $ al 7 % (entre 15,5 y 19,3 $ con tipos del 6 % al 8 %), por debajo del valor en libros
    de 22,34 $ [E].**
- **Deuda de TIAA a valor razonable** (suma). Serían unos 0,91 $ por acción [E].
  - Solo se materializa si un comprador puede subrogarse en el préstamo.
  - Para hacerlo, el préstamo exige una rentabilidad de la deuda del 7,5 %, y hoy da un 7,1 % (12.786 /
    180.070). Hoy no la cumple.
- **Promoción frente a su coste** (puede sumar o restar). En mi rango cuenta como cero.
  - Si se cumplen los 9,3 millones de NOI de 2028, hay valor por encima del coste.
  - Si hay sobrecostes, cuesta alquilar o fallan las garantías, hay menos.
  - Un 10 % por debajo de libros resta unos 0,93 $ por acción.
- **«Segunda vida» del suelo minero** (Brooksville, Fort Myers): está a valor en libros o dentro del
  múltiplo. No encontré tasaciones.
- **Zonas de oportunidad.** Las sociedades conjuntas de Bryant Street, Verge, Riverside y .408 Jackson
  podrían venderse sin impuesto sobre la plusvalía a partir de 2030 (K25, informe de gestión). En mi
  rango no cambia nada, porque esos pisos valen menos que en libros.

### 5.5 Sensibilidad (informe C §4)

| Cambio | Antes de impuestos | Después de impuestos |
|---|---|---|
| +1× en el múltiplo minero | +0,78 $ | +0,58 $ |
| Pasar de 10× a 16× en el múltiplo minero | +4,7 $ | +3,5 $ |
| −25 pb / +25 pb en el tipo de los pisos | +0,71 $ / −0,65 $ | n. d. |
| Tipo de los pisos al 7 % | Se lleva casi todo el capital propio de los pisos | |
| Pasar del caso B al C (impuesto sobre la plusvalía) | | −1,1 $ en el central y −2,3 $ en el alto |

## 6. Riesgos (informe E)

1. **Bryant Street.**
   - Préstamo de 110 millones de Rialto, a tipo variable (SOFR + 2,9 %), con suelo del 6,90 % y tope de
     SOFR en el 5,35 %.
   - Vence al principio hacia diciembre de 2026 y tiene dos prórrogas de un año [E sobre los plazos
     declarados]. El 10-Q de junio no dice si se ha prorrogado.
   - FRP garantiza el coste de los intereses en su proporción.
   - La cobertura de intereses del edificio es de unas 0,98 veces [E].
   - Es el vencimiento más cercano y está fuera del balance consolidado.
2. **Garantías de las promociones de Altman y de las naves propias.**
   - Hay garantías de devolución, de terminación y de sobrecostes. Solo la de devolución tiene un máximo
     declarado: las otras dos no lo tienen. La exposición máxima a devolución era
     de 48,8 millones sobre 101,2 millones de deuda en diciembre de 2025, y de 25,0 millones sobre 121,7
     millones en junio de 2026. FRP Guaranty tiene 10 millones en caja para esto (K25 Nota 12;
     Q2'26 p.16).
   - El factor de riesgo de deuda ya no dice «sin recurso», y hay un riesgo nuevo de sobrecostes (diff
     de los factores de riesgo de K24 a K25, informe E §3).
3. **Concentración en Vulcan:** unos tres cuartos de los ingresos mineros [E].
4. **Construcción en Florida.**
   - Los permisos residenciales caen un 7 % en el primer semestre de 2026. En Lee County, donde está Fort
     Myers, caen un 30 %, y en Florida central un 17 % (Florida Realtors, julio de 2026).
   - Vulcan y Martin Marietta no dan cifras por estado. Por ahora el precio compensa el volumen.
5. **Naves vacías en Maryland:** ocupación del 47,5 % en un mercado con un 8,9 % de naves vacías.
6. **Tipos de interés.** La Reserva Federal mantuvo el 28-10-2026 la horquilla en el 3,75-4,00 %, con dos
   votos a favor de subir. Lo leí en la nota de la Fed vía el informe E. Una subida en septiembre que
   citaban fuentes secundarias **no está comprobada y la dejo fuera**.
7. **Impuesto.** Unos 31 millones del impuesto diferido corresponden a zonas de oportunidad y **se
   pagan, a más tardar, el 15-04-2027**, aunque no se venda nada (K25 Nota 8).
   - Parte de la plusvalía queda exenta si la inversión se mantiene cinco años (un 10 %) o siete (otro
     5 %). Por eso lo que se pague puede no coincidir con la partida de 31.075 [E].
   - Ver la tabla de caja de §3.4.
8. **Control familiar:** en la práctica, nadie puede comprar la empresa sin la familia.
9. **Equipo pequeño:** 25 personas, que dependen de pocas cabezas.
10. **Litigios:** no son materiales. La expropiación de Lake Louisa es una ganancia posible, no una
    pérdida.
11. **Contaminación en Riverfront fases III/IV.**
    - El factor de riesgo dice que «nos someterá a una responsabilidad y unos costes medioambientales
      importantes a medida que avance la obra» (K25).
    - No hay obligación de limpiar hasta que se comprometa la construcción, pero la fase IV debe empezar
      en tres años desde octubre de 2025.

## 7. Empresas comparables (informe E §5)

| Empresa | En qué se parece |
|---|---|
| St. Joe (JOE) | Suelo convertido en renta, pero en una sola región |
| Tejon Ranch (TRC) | Suelo, regalías y naves |
| Texas Pacific Land (TPL) | Terrateniente de regalías, pero de petróleo y mucho mayor |
| Stratus Properties (STRS) | Pequeña promotora con pisos en sociedades conjuntas. Su consejo aprobó la liquidación en marzo de 2026 |
| JBG SMITH (JBGS) | Pisos en D. C. Sus ingresos por pisos caen un 9 % en el segundo trimestre de 2026, en línea con FRP |

No he calculado múltiplos de estas empresas.

## 8. Lo que no sé

- El porcentaje de regalía, los vencimientos de los contratos mineros y las reservas.
- Las condiciones de la prórroga de Bryant Street (ratios de cobertura del servicio de la deuda, que se
  piden para prorrogar) y cuándo vence su tope de tipo.
- Si los 9,3 millones de NOI de 2028 se cumplirán, y cuánto costarán de verdad las promociones.
- Por qué Fort Myers pasa de 105 parcelas a 497 viviendas.
- Por qué subió la inversión en préstamos a promotores en el primer semestre de 2026, de 14,8 a 19,7
  millones, si el texto dice que los saldos bajan.
- El precio pagado por el suelo de Southwest Ranches.
- Los resultados del tercer trimestre de 2026, que aún no estaban en EDGAR cuando descargué.
- El NOI+ que se logró de verdad en el bonus de 2025.
- El precio de la acción confirmado a mano. Alpha Vantage da una caída del 26 % desde junio.

## 9. Qué miraría a continuación

Solo preguntas, sin opinión de compra.

- Si el 10-Q del tercer trimestre confirma la prórroga de Bryant Street y el alquiler de Lakeland y
  Davie.
- Si la ocupación de naves en Maryland empieza a subir.
- Si la regalía por tonelada sigue creciendo con la caída de permisos en Florida.
- Si la dirección recompra acciones, y a qué precio.
- Cómo se paga el impuesto de abril de 2027 sin frenar la inversión prevista.
