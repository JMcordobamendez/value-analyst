What the note of a bank adds to `note.md`: the piece under «Resumen» replaces one line, and the others are added at
the foot of their section with the heading they carry. Nothing written here in English goes into the note.

In section 4 the return on capital is here the ROTE with its two parts, and in section 6 too: a bank has no ROIC. A
row the general tables leave out by rule stays as it is. Delete the lines of the tables fcf_bridge and compare. In
section 5 the criteria that say «No aplicable» are said as such, never as failed. In «Último periodo» of the summary
the change of EBIT does not exist: give the change of the net interest income, quoted from the interim report.

Each efficiency, bad-loan ratio, CET1 or LCR, and a ROTE the bank prints, needs, in its own paragraph, the passage that
gives its definition or basis, of the latest year the paragraph says. Our efficiency has the levies, so its passage is
that of `regulatory_charges`, not the ratio the bank prints. Ours of ROTE is not checked: say in words what it is. The price to tangible book goes
beside the ROTE.

Four places of `note.md` do not serve a bank:

- In «Resumen», the sentence on Graham reads: «Graham: cumple {{valor:graham.passed}} de los cinco criterios que se le
  piden; dos no aplican.»
- In section 1, where the hole asks for «la interpretación del VE y qué líneas se restaron», say that a bank has no
  value of the firm: its debt is its raw material.
- In section 4, where the hole asks for «el destino de la caja y la deuda con sus vencimientos», tell what the loans
  cost, where the funding comes from and what reaches the shareholder.
- In section 9, take out «Beneficio que no se convierte en caja»: the cash of a bank is its depositors'.

**Resumen**, in place of the line «De qué depende»:

De qué depende: <<en una o dos frases: qué tiene que pasar con los tipos y con la morosidad para que el banco siga ganando lo que gana, y el dato que avisaría primero>>.

**Section 1**

### De qué vive: el margen y los tipos

<<De dónde sale el ingreso: margen de intereses, comisiones y lo demás; a quién presta y a qué plazo; de qué países. Qué parte de los créditos es a tipo variable y qué dice el propio banco que pasa con el margen si los tipos bajan cien puntos, con su pasaje y su base. Lo que cuesta el depósito frente al tipo del banco central. Ninguna cifra de este apartado va sin su referencia o sin su [dato: id, lugar; «pasaje»].>>

**Section 4**, after the general tables

### El banco, año a año

{{valor-table:metrics_bank}}

{{valor-table:printed_measures}}

<<La rentabilidad y de dónde sale: qué parte es de la rentabilidad de los activos y qué parte del apalancamiento, y en qué momento de los tipos se logró.>>

### Los créditos: qué puede salir mal

<<Sectores y países donde se concentra, préstamos refinanciados, adjudicados, litigios, lo que el banco provisiona frente a lo que ha llegado a perder en el peor año visto; la serie no cubre una crisis de crédito si no llega antes de 2015.>> [juicio: banca.provisiones=<<prudentes|justas|insuficientes|no_lo_se>>; fuentes: <<ids>>]

### Los depósitos y la liquidez

<<Quién deposita, qué parte está asegurada, lo que pesan los diez mayores, el recurso a mercados mayoristas y sus vencimientos, y la pérdida latente de los bonos frente al capital, con sus coberturas.>> [juicio: banca.depositos=<<estables|mixtos|volatiles|no_lo_se>>; fuentes: <<ids>>]

### El capital y lo que llega al accionista

<<El capital exigido y el margen sobre él, con las reglas y la fecha; los AT1 y quién cobra antes que el accionista; las tasas y los fondos de garantía, dónde se apuntan y si alguno cambió de sitio; lo pagado en dividendos y recompras frente al beneficio.>>
