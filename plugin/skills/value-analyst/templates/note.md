# <<Empresa>> (<<TICKER>>)

## Resumen

<<Dos o tres frases: qué es la empresa, cómo gana dinero y a quién se lo vende, sin cifras escritas a mano.>>

{{valor-table:summary_figures}}

Clasificación de Lynch: <<categoría, en una frase con su razón>>. Graham: cumple {{valor:graham.passed}} de 7 criterios <<si la corrida tiene la referencia graham.not_applicable (una aseguradora o un banco), pon «({{valor:graham.not_applicable}} no aplicable)», con «no aplicables» si son más de uno; si no la tiene, borra este hueco y el espacio de antes>>. Foso: <<conclusión y confianza, en una frase>>.

De qué depende: <<en una o dos frases, lo que tiene que seguir siendo verdad para que la empresa gane lo que gana y el dato que avisaría primero>>.

Dos lecturas. A favor: <<la lectura favorable, en una o dos frases, con la razón de negocio que más pesa, probada en el cuerpo de la nota, y las cifras del motor que la respaldan; se escribe ahora, antes de la copia de auditoría, para que los auditores la interroguen; sin punto final>>. En contra: <<tras el interrogatorio: una frase por auditor, con su tesis contraria y el dato que la resolvería; sin punto final>>.

Último periodo: <<dos o tres líneas con referencias {{valor:latest...}} a la variación de las ventas y del EBIT (en un banco o una aseguradora, lo que diga su plantilla) y a cualquier cambio de previsiones citado; si la corrida trae latest_note, dilo en una línea>>.

Lo que no sé, lo más importante: <<los tres puntos de la sección 10 que más pesan>>.

Sin precio objetivo ni veredicto: la decisión es tuya.

## 1. Ficha

<<El negocio, en tres a seis párrafos y antes de la tabla: qué vende y qué problema resuelve; quién paga y por qué vuelve; de qué segmentos y países sale el beneficio, y no solo las ventas; qué mueve los ingresos (volumen, precio, mezcla) y qué mueve los costes; en qué momento del ciclo está y qué regulación puede cambiarlo. Con pasajes del último informe anual: las cifras de segmentos se dicen en la frase, cada una con su marcador dato detrás (writing.md, «Passages behind the prose»), nunca como una fila pegada entre comillas. Lo que el informe no dice, se dice.>>

{{valor-table:identity}}

<<Empresa, ticker, CIK o LEI e ISIN (los da la tabla identity), código sectorial, norma contable, moneda y unidades, cierres de ejercicio, cotización (precio, moneda, bolsa, fuentes, fecha) y fecha del recuento de acciones, fechas de descarga, cobertura por año, reexpresiones y cambios de base (con la cita del informe que reexpresa), cambios de concepto, la interpretación del VE y qué líneas se restaron. Todo con referencias del motor; nada tecleado.>>

{{valor-table:overrides}}

<<Si la corrida no tiene la tabla overrides, borra su marcador y este hueco.>> <<tras el interrogatorio: el veredicto de cada clasificación de una partida de las cuentas, nombrando la partida y los periodos, sin números de registro ni palabras de la herramienta.>>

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

<<Lo que cuentan las tablas de las secciones 3 y 4: de tres a cinco hechos de la década que cambian lo que se piensa de la empresa, el que más pesa primero y cada uno en su párrafo: el hecho con sus referencias, su causa contada en tus palabras con el pasaje del informe detrás, [dato: id, lugar; «pasaje»] (o «no sé la causa») y qué tendría que pasar para que se repita. Entre ellos, la rentabilidad del capital y, salvo en un banco o una aseguradora, el destino de la caja y la deuda con sus vencimientos. No repite la tabla en prosa.>>

### Las partes y lo que paga el precio

{{valor-table:sum_of_parts}}

<<Qué paga el precio por el resto del grupo, a cuántas veces su resultado, qué partes pesan y de quién es su valor, y qué deja fuera la cuenta. Sin cifra por acción ni cifra intermedia. Si el run no tiene la tabla, fuera este apartado entero.>> [juicio: partes.valoracion=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Una frase: si el grupo consolida un banco, una aseguradora o un negocio de préstamo de peso, según la nota de segmentos.>> [juicio: limite.financiera_cautiva=<<no_material|no_lo_se>>; fuentes: <<ids>>]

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

<<Primero, en un párrafo, lo que un foso tendría que haber dejado en las cuentas: el nivel y la estabilidad del ROIC y del margen en la década (en un banco, del ROTE; en una aseguradora, de la rentabilidad sobre el patrimonio y del margen técnico), y frente a los competidores. Después cada fuente. Intangibles: qué haría un cliente si el precio subiera, y la prueba citada.>> [juicio: foso.intangibles=<<presente|ausente|no_lo_se>>; fuentes: <<ids>>]

<<Costes de cambio.>> [juicio: foso.costes_de_cambio=<<presente|ausente|no_lo_se>>; fuentes: <<ids>>]

<<Efecto red.>> [juicio: foso.efecto_red=<<presente|ausente|no_lo_se>>; fuentes: <<ids>>]

<<Ventaja en costes.>> [juicio: foso.ventaja_en_costes=<<presente|ausente|no_lo_se>>; fuentes: <<ids>>]

<<Escala eficiente.>> [juicio: foso.escala_eficiente=<<presente|ausente|no_lo_se>>; fuentes: <<ids>>]

<<Conclusión, confianza, si el foso se ensancha o se estrecha y quién lo está atacando.>> [juicio: foso=<<ninguno|estrecho|amplio|no_lo_se>>; fuentes: <<ids>>] [juicio: foso.confianza=<<alta|media|baja>>]

## 7. Calidad (Buffett, Munger, Fisher)

### Dirección y asignación de capital

<<Adquisiciones, recompras, dividendos, dilución y remuneración en acciones, con las cifras del motor.>> [juicio: direccion.capital=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

### Dirección y propiedad

<<Trayectoria del consejero delegado, del director financiero, del presidente y del accionista de control.>> [juicio: direccion.historial=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Lo que dijeron frente a lo que hicieron, promesa a promesa, cada una con su resultado en cifras del motor en el mismo párrafo.>> [juicio: direccion.dichos_y_hechos=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Visión a largo plazo y compromiso.>> [juicio: direccion.vision=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Acciones en su poder, compras y ventas, retribución frente a resultados y a sus pares.>> [juicio: direccion.alineamiento=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Tipo de propietario, operaciones vinculadas, clases de acciones.>> [juicio: propiedad=<<fundador|familiar|estado|financiero|dispersa|no_lo_se>>; fuentes: <<ids>>]

<<Las cuatro virtudes en un solo párrafo, una frase cada una: qué dice de la dirección lo que ya se ha contado arriba, sin contarlo otra vez. Solo una prueba nueva se cuenta entera.>> <<Sabiduría.>> [juicio: virtud.sabiduria=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>] <<Justicia.>> [juicio: virtud.justicia=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>] <<Valor.>> [juicio: virtud.valor=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>] <<Templanza.>> [juicio: virtud.templanza=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Señales de alarma buscadas y lo que salió.>>

### Voz del cliente y del empleado

<<El patrón de las reseñas (qué se elogia, qué se critica, cómo cambia), si las críticas son razonables y las señales de reseñas falsas; con ejemplos citados y el tamaño de la muestra. Con 30 reseñas o más en dos sitios, al final de cada párrafo del patrón el marcador [juicio: voz.clientes=favorable|desfavorable|mixta|no_lo_se; fuentes: ids; muestra=N] (voz.empleados para los empleados); sin esa muestra no hay marcador y no se cita ninguna reseña: se dice que no hay muestra bastante.>>

### Los quince puntos de Fisher

<<Primero los puntos con respuesta, cada uno en su párrafo con su pregunta delante; al final, en un solo párrafo, los que quedan en no_lo_se, sin la pregunta en negrita: qué se buscó, qué haría falta para saberlos y todos sus marcadores. Con si o no, el párrafo lleva el pasaje en que se apoya: entre comillas y con su [cita: id, lugar], o detrás de la frase en un [dato: id, lugar; «pasaje»] (así, si la fuente está en otro idioma); una cifra del motor no es un pasaje. Sin pasaje citado, el punto es no_lo_se.>>

**¿Hay mercado para que las ventas crezcan varios años?** <<Punto uno.>> [juicio: fisher.p01=<<si|no|no_lo_se>>; fuentes: <<ids>>]

**¿Buscará la dirección nuevos productos cuando se agoten los de hoy?** <<Punto dos.>> [juicio: fisher.p02=<<si|no|no_lo_se>>; fuentes: <<ids>>]

**¿Rinde la investigación para el tamaño de la empresa?** <<Punto tres.>> [juicio: fisher.p03=<<si|no|no_lo_se>>; fuentes: <<ids>>]

**¿Es buena la organización de ventas?** <<Punto cuatro.>> [juicio: fisher.p04=<<si|no|no_lo_se>>; fuentes: <<ids>>]

**¿Tiene un margen que merezca la pena?** <<Punto cinco.>> [juicio: fisher.p05=<<si|no|no_lo_se>>; fuentes: <<ids>>]

**¿Qué hace para mantener o mejorar el margen?** <<Punto seis.>> [juicio: fisher.p06=<<si|no|no_lo_se>>; fuentes: <<ids>>]

**¿Son buenas las relaciones con los empleados?** <<Punto siete.>> [juicio: fisher.p07=<<si|no|no_lo_se>>; fuentes: <<ids>>]

**¿Son buenas las relaciones entre los directivos?** <<Punto ocho.>> [juicio: fisher.p08=<<si|no|no_lo_se>>; fuentes: <<ids>>]

**¿Hay directivos de fondo detrás del primero?** <<Punto nueve.>> [juicio: fisher.p09=<<si|no|no_lo_se>>; fuentes: <<ids>>]

**¿Son buenos el control de costes y la contabilidad?** <<Punto diez.>> [juicio: fisher.p10=<<si|no|no_lo_se>>; fuentes: <<ids>>]

**¿Qué detalles del sector la distinguen de sus competidores?** <<Punto once.>> [juicio: fisher.p11=<<si|no|no_lo_se>>; fuentes: <<ids>>]

**¿Mira el beneficio a largo plazo?** <<Punto doce.>> [juicio: fisher.p12=<<si|no|no_lo_se>>; fuentes: <<ids>>]

**¿Necesitará ampliar capital y diluir al accionista?** <<Punto trece.>> [juicio: fisher.p13=<<si|no|no_lo_se>>; fuentes: <<ids>>]

**¿Habla claro la dirección cuando las cosas van mal?** <<Punto catorce.>> [juicio: fisher.p14=<<si|no|no_lo_se>>; fuentes: <<ids>>]

**¿Es íntegra la dirección, sin duda alguna?** <<Punto quince.>> [juicio: fisher.p15=<<si|no|no_lo_se>>; fuentes: <<ids>>]

## 8. Competencia

<<Los competidores y por qué cada uno, y si alguno no está cubierto, por qué.>>

{{valor-table:compare}}

<<El posicionamiento: en qué gana la empresa a cada competidor y en qué pierde, y sobre todo por qué (precio, coste, mezcla, escala, contabilidad), con un pasaje del informe del competidor detrás, [dato: id, lugar; «pasaje»], cuando lo haya. Las cifras de la empresa, con referencias; las de un competidor no tienen referencia: se nombra la fila de la tabla en palabras («en la tabla, el margen EBIT de X está por encima»), sin teclear la cifra.>>

<<Qué puede romper este negocio: de dos a cuatro riesgos, el que más pesa primero y cada uno en su párrafo: el mecanismo, la prueba citada de que puede pasar (no la lista genérica de riesgos del informe), qué línea de las cuentas golpearía y qué dato lo enseñaría primero. Al menos uno que la empresa no destaque.>>

## 9. Señales de alerta contables

<<Beneficio que no se convierte en caja (no en un banco ni en una aseguradora), peso de la remuneración en acciones, ajustes «subyacentes», reexpresiones, años con identidades que no cuadran, salvedades o cambios de auditor, fondo de comercio pesado: cada una con su cifra del motor.>>

## 10. Lo que no sé

<<Lo que importa y no se sabe: cada hueco de datos que pesa y cada juicio con «evidencia débil» o «no_lo_se», en un sitio. La lista de lo que el motor no sabe está en el anexo técnico, sección 12: aquí va la tuya.>> <<tras el interrogatorio: lo que el interrogatorio rebajó, el texto de cada retirada tal cual.>>

## 11. Interrogatorio

<<tras el interrogatorio: el marcador de la tabla interrogation, solo en su línea, cuando valor interrogation la haya escrito en la corrida.>>

## 12. Anexo técnico

{{valor-table:fcf_bridge}}

{{valor-table:unknowns}}

{{valor-table:sources}}
