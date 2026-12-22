# <<Empresa>> (<<TICKER>>)

## Resumen

<<Dos o tres frases: qué es la empresa, cómo gana dinero y a quién se lo vende, sin cifras escritas a mano.>>

{{valor-table:summary_figures}}

Clasificación de Lynch: <<categoría, en una frase con su razón>>. Graham: cumple {{valor:graham.passed}} de 7 criterios. Foso: <<conclusión y confianza, en una frase>>.

Dos lecturas. A favor: <<la lectura favorable, en una o dos frases y solo con referencias del motor; se escribe ahora, antes de la copia de auditoría, para que los auditores la interroguen; sin punto final>>. En contra: <<tras el interrogatorio: una frase por auditor, con su tesis contraria y el dato que la resolvería; sin punto final>>.

Último periodo: <<dos o tres líneas con referencias {{valor:latest...}} a la variación de las ventas y del EBIT y a cualquier cambio de previsiones citado; si la corrida trae latest_note, dilo en una línea>>.

Lo que no sé, lo más importante: <<los tres puntos de la sección 10 que más pesan>>.

Sin precio objetivo ni veredicto: la decisión es tuya.

## 1. Ficha

{{valor-table:identity}}

<<Empresa, ticker, CIK o LEI e ISIN (los da la tabla identity), código sectorial, norma contable, moneda y unidades, cierres de ejercicio, cotización (precio, moneda, bolsa, fuentes, fecha) y fecha del recuento de acciones, fechas de descarga, cobertura por año, reexpresiones y cambios de base (con la cita del informe que reexpresa), cambios de concepto, la interpretación del VE y qué líneas se restaron. Todo con referencias del motor; nada tecleado.>>

{{valor-table:overrides}}

<<Si la corrida no tiene la tabla overrides, borra su marcador y este hueco.>> <<tras el interrogatorio: el veredicto de cada override.>>

## 2. Clasificación de Lynch

<<La categoría y por qué, con las cifras de crecimiento y estabilidad del motor en el mismo párrafo.>> [juicio: lynch=<<categoría del motor o no_lo_se>>]

## 3. Contabilidad a 10 años

{{valor-table:accounts_is}}

{{valor-table:accounts_bs}}

{{valor-table:accounts_cf}}

{{valor-table:restatements}}

<<Si la corrida no tiene restatements, borra su marcador. Si la tiene: qué reexpresó cada informe y por qué, citando la nota del informe que reexpresa.>>

## 4. Métricas a 10 años

{{valor-table:metrics_returns}}

{{valor-table:metrics_cash}}

{{valor-table:metrics_solidity}}

{{valor-table:metrics_growth}}

{{valor-table:metrics_per_share}}

{{valor-table:metrics_stability}}

{{valor-table:market}}

### Último periodo

{{valor-table:latest_quarter}}

{{valor-table:latest_ytd}}

{{valor-table:latest_ltm}}

{{valor-table:latest_balance}}

{{valor-table:latest_market}}

<<Qué cambió en el último periodo; las previsiones vigentes que la empresa haya publicado, citadas, y cualquier cambio en ellas. Sin informe intermedio: borra los marcadores latest_* y dilo en una línea.>>

## 5. Graham

{{valor-table:graham}}

<<Qué criterios fallan o no se saben, y por qué importa.>>

## 6. Fosos (Dorsey)

<<Intangibles: evidencia cuantitativa (rentabilidad sobre el coste de capital del motor) y cualitativa citada.>> [juicio: foso.intangibles=<<presente|ausente|no_lo_se>>; fuentes: <<ids>>]

<<Costes de cambio.>> [juicio: foso.costes_de_cambio=<<presente|ausente|no_lo_se>>; fuentes: <<ids>>]

<<Efecto red.>> [juicio: foso.efecto_red=<<presente|ausente|no_lo_se>>; fuentes: <<ids>>]

<<Ventaja en costes.>> [juicio: foso.ventaja_en_costes=<<presente|ausente|no_lo_se>>; fuentes: <<ids>>]

<<Escala eficiente.>> [juicio: foso.escala_eficiente=<<presente|ausente|no_lo_se>>; fuentes: <<ids>>]

<<Conclusión, confianza y amenazas.>> [juicio: foso=<<ninguno|estrecho|amplio|no_lo_se>>; fuentes: <<ids>>] [juicio: foso.confianza=<<alta|media|baja>>]

## 7. Calidad (Buffett, Munger, Fisher)

### Dirección y asignación de capital

<<Adquisiciones, recompras, dividendos, dilución y remuneración en acciones, con las cifras del motor.>> [juicio: direccion.capital=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

### Dirección y propiedad

<<Trayectoria del consejero delegado, del director financiero, del presidente y del accionista de control.>> [juicio: direccion.historial=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Lo que dijeron frente a lo que hicieron, promesa a promesa, cada una con su resultado en cifras del motor en el mismo párrafo.>> [juicio: direccion.dichos_y_hechos=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Visión a largo plazo y compromiso.>> [juicio: direccion.vision=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Acciones en su poder, compras y ventas, retribución frente a resultados y a sus pares.>> [juicio: direccion.alineamiento=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Tipo de propietario, operaciones vinculadas, clases de acciones.>> [juicio: propiedad=<<fundador|familiar|estado|financiero|dispersa|no_lo_se>>; fuentes: <<ids>>]

<<Sabiduría.>> [juicio: virtud.sabiduria=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Justicia.>> [juicio: virtud.justicia=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Valor.>> [juicio: virtud.valor=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Templanza.>> [juicio: virtud.templanza=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Señales de alarma buscadas y lo que salió.>>

### Voz del cliente y del empleado

<<El patrón de las reseñas (qué se elogia, qué se critica, cómo cambia), si las críticas son razonables y las señales de reseñas falsas; con ejemplos citados y el tamaño de la muestra. Con 30 reseñas o más en dos sitios, al final de cada párrafo del patrón el marcador [juicio: voz.clientes=favorable|desfavorable|mixta|no_lo_se; fuentes: ids; muestra=N] (voz.empleados para los empleados); sin esa muestra no hay marcador y no se cita ninguna reseña: se dice que no hay muestra bastante.>>

### Los quince puntos de Fisher

<<Cada punto es un párrafo propio. Con si o no, el párrafo cita el pasaje en que se apoya, entre comillas y con su [cita: id, lugar]; una cifra del motor no es un pasaje. Sin pasaje citado, el punto es no_lo_se.>>

<<Punto uno.>> [juicio: fisher.p01=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto dos.>> [juicio: fisher.p02=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto tres.>> [juicio: fisher.p03=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto cuatro.>> [juicio: fisher.p04=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto cinco.>> [juicio: fisher.p05=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto seis.>> [juicio: fisher.p06=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto siete.>> [juicio: fisher.p07=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto ocho.>> [juicio: fisher.p08=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto nueve.>> [juicio: fisher.p09=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto diez.>> [juicio: fisher.p10=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto once.>> [juicio: fisher.p11=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto doce.>> [juicio: fisher.p12=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto trece.>> [juicio: fisher.p13=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto catorce.>> [juicio: fisher.p14=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto quince.>> [juicio: fisher.p15=<<si|no|no_lo_se>>; fuentes: <<ids>>]

## 8. Competencia

<<Los competidores y por qué cada uno, y si alguno no está cubierto, por qué.>>

{{valor-table:compare}}

<<El análisis de posicionamiento, cifra contra cifra, con referencias.>>

## 9. Señales de alerta contables

<<Beneficio que no se convierte en caja, peso de la remuneración en acciones, ajustes «subyacentes», reexpresiones, años con identidades que no cuadran, salvedades o cambios de auditor, fondo de comercio pesado: cada una con su cifra del motor.>>

## 10. Lo que no sé

<<Lo que importa y no se sabe: cada hueco de datos que pesa y cada juicio con «evidencia débil» o «no_lo_se», en un sitio. La lista de lo que el motor no sabe está en el anexo técnico, sección 12: aquí va la tuya.>> <<tras el interrogatorio: lo que el interrogatorio rebajó, el texto de cada retirada tal cual.>>

## 11. Interrogatorio

<<tras el interrogatorio: el marcador de la tabla interrogation, solo en su línea, cuando valor interrogation la haya escrito en la corrida.>>

## 12. Anexo técnico

{{valor-table:fcf_bridge}}

{{valor-table:unknowns}}

{{valor-table:sources}}
