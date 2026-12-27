Pieces that `note.md` takes for a property company. Each goes at the end of the section it names, under its own
heading, except the first. The text in English stays out of the note.

In section 4, «la rentabilidad del capital» is here the yield on the property against the cost of the debt.
The rows that the general tables say are left out by rule are not looked for, and the `fcf_bridge` and `compare`
markers are deleted. If the run has no `price_discount` table (the company also develops, or no figure of it exists),
first look in «Lo que no sé» for the figure it says is missing or copied at another scale. If the report prints it,
record it (again) and run `valor report-tables` again. Only if there is still no table, delete the heading, the
marker and the paragraph of «Qué descuenta el precio».
In «Último periodo» of the summary the change of EBIT holds changes of value: give instead the change of the rents
(and, if it also develops, of the homes delivered), quoted from the interim report.

**Resumen**, in place of the line «De qué depende»:

De qué depende: <<en una o dos frases: qué tiene que pasar con las rentas (y con las ventas de viviendas, si también promueve) y con el coste de la deuda que vence, y el dato que avisaría primero>>.

**Section 1**

### Los inmuebles

<<Qué tiene, dónde y para quién: tipo de edificio, ciudades, los primeros inquilinos, en tus palabras y con sus pasajes detrás, [dato: id, lugar; «pasaje»]. Qué parte está alquilada, qué parte en obras y qué parte es suelo. Quién gestiona y cómo cobra. Régimen fiscal (SOCIMI o general) y qué lo haría perder. Las cifras de cartera, con su referencia o con el pasaje que las imprime, [dato: id, lugar; «pasaje»; cifra impresa; escala]; la base de la ocupación, dicha.>>

**Section 4**, after the general tables

### Rentas, deuda y valor

{{valor-table:metrics_real_estate}}

{{valor-table:ffo}}

{{valor-table:printed_measures}}

<<El valor: quién tasa, cada cuánto y con qué rentabilidades exigidas; a cuánto se vendieron los inmuebles del año frente a su última tasación; qué dice la propia empresa que pasa si la rentabilidad exigida sube.>> [juicio: inmuebles.valoracion=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<La deuda: lo que vence en tres años y a qué tipo está, lo que pagó la empresa en su última emisión, coberturas, compromisos con los bancos, quién responde de cada préstamo y qué parte no se sabe; deuda de los negocios conjuntos y avales. Si la deuda neta de la empresa no es la del motor, las dos y la diferencia.>> [juicio: inmuebles.deuda=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Lo que queda para el accionista: lo que cuesta mantener la renta según la empresa y según las cuentas; de dónde sale el dividendo; las acciones emitidas en la década, a qué precio frente al valor neto de los activos, y qué fue después de lo que gana cada acción.>> [juicio: inmuebles.reparto=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

### Qué descuenta el precio

{{valor-table:price_discount}}

<<Qué tiene que ser verdad para que el precio esté bien, y qué para que acierten los tasadores: la rentabilidad que sale a ese precio frente a la que publica la empresa. Al lado, la sensibilidad que publica la propia empresa, con su pasaje y su base: si mueve una rentabilidad de salida, mueve menos que una rentabilidad inicial, así que no las presentes como la misma prueba. Sin ninguna palabra que recomiende.>>

**Section 9**

### Del beneficio a lo que se repite

<<Qué parte del resultado del año es revalorización, venta de inmuebles o resultado de negocios conjuntos, partida a partida con su referencia, y qué queda al quitarla según la tabla de la sección 4 (con el nombre que ella le da: en una empresa que también promueve no es un FFO). El cálculo es solo el del motor: si le falta una partida, se dice cuál. Si la empresa publica EPRA Earnings o una cifra recurrente propia, las partidas que suma y las que quita, cada una con su página, y cuáles vuelven todos los años; si no publica ninguna, se dice. Si cambió de criterio contable, desde qué año y qué cifras dejan de ser comparables.>>
