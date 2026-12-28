# value-analyst

Una skill de Claude Code que analiza una empresa cotizada con criterio de *value investing* y entrega un
informe en español, en PDF, con cada cifra atada a su documento oficial.

**No da precio objetivo ni dice si comprar o vender.** Reúne lo que hay que saber para decidir, separa lo
comprobado de lo que es opinión y escribe «no lo sé» cuando no puede probar algo.

Tiene dos piezas:

| Pieza | Qué hace |
|---|---|
| **El motor, `valor`** | Un programa que baja las cuentas, calcula y comprueba. Las mismas cuentas dan siempre las mismas cifras. Aquí no interviene ningún modelo de IA. |
| **La skill** | Las instrucciones con las que Claude investiga el negocio, escribe el informe y lo somete a un interrogatorio. Tiene prohibido calcular o teclear una cifra del motor: solo puede pedírsela. |

## Qué recibes

Un informe con un resumen de dos páginas al principio y el detalle detrás. Los de prueba han salido de entre
30 y 43 páginas.

| Apartado | Qué contesta |
|---|---|
| Resumen | Qué es la empresa, sus cifras clave, de qué depende y dos lecturas, una a favor y otra en contra |
| 1. Ficha | Cómo gana dinero, a quién se lo cobra y de dónde salen los datos |
| 2. Lynch | Qué tipo de empresa es: de crecimiento lento o rápido, cíclica, en recuperación… |
| 3 y 4. Cuentas y métricas | Diez años de cuentas, caja, solidez, crecimiento, cifras por acción y valoración |
| 5. Graham | Cuáles de sus siete criterios cumple |
| 6. Fosos (Dorsey) | Qué ventajas tiene frente a la competencia y con cuánta evidencia |
| 7. Calidad (Buffett, Munger, Fisher) | Dirección, uso del capital, clientes y los quince puntos de Fisher |
| 8. Competencia | Comparación con tres a cinco rivales |
| 9. Señales de alerta | Lo que chirría en las cuentas |
| 10. Lo que no sé | Lo que falta, separando lo que no se puede saber de lo que no se encontró |
| 11. Interrogatorio | Las preguntas de los auditores, las respuestas y el fallo del juez |
| 12. Anexo técnico | De dónde sale cada cifra y cada cita |

En un banco o una aseguradora cambian las cifras de los apartados 3 y 4, y el 8 no lleva tabla comparativa:
nombra los rivales y los explica con citas de sus informes. En las inmobiliarias el 8 es igual.

## Qué empresas puede analizar

| | |
|---|---|
| ✅ **EE. UU.** | Las que presentan cuentas en la SEC |
| ✅ **Europa** | Las que publican su informe anual en el formato electrónico europeo (ESEF) |
| ✅ **Inmobiliarias europeas** | SOCIMI, patrimonialistas y promotoras que también alquilan, con informe ESEF. Llevan sus propias medidas: valor de los inmuebles, deuda sobre ese valor, FFO y precio frente a valor neto |
| ✅ **Grupos con partes de valor propio** | Empresas europeas que tienen una filial o una participación cotizada, o inmuebles tasados: calcula qué paga el precio por el resto del grupo |
| ✅ **Bancos y aseguradoras europeos** | Con informe ESEF: bancos que viven de prestar y aseguradoras de no vida. Se leen con sus propias medidas ([bancos](#bancos), [aseguradoras](#aseguradoras)) |
| 🟡 **Otras** | Las que no están en ninguno de los dos registros pueden entrar con los PDF de sus informes anuales, con más huecos. Bancos, aseguradoras e inmobiliarias, no |
| ❌ **Todavía no** | Fondos, sociedades de cartera, inmobiliarias de EE. UU., promotoras que no alquilan e inmobiliarias sin informe ESEF. Bancos y aseguradoras de EE. UU. o sin informe ESEF, reaseguradoras, seguros de vida y grupos mixtos |

Si la empresa no entra, se para y dice por qué.

### Bancos

Un banco no se lee como las demás empresas: la deuda es su materia prima y la caja es de quien deposita.

**Qué te da**, año a año, con las cuentas del grupo:

- La rentabilidad sobre el capital tangible (ROTE) y qué parte viene de tener poco capital.
- El margen de intereses, la eficiencia (con y sin tasas y fondos de garantía) y lo que cuestan los préstamos
  que no se cobran.
- La morosidad y cuánto de ella está provisionado.
- El capital (CET1) y lo que le sobra sobre lo exigido, con sus reglas y su fecha; la liquidez, los préstamos
  frente a los depósitos y lo que pierden hoy sus bonos.
- Lo que llega al accionista, el precio frente al valor contable tangible (siempre junto al ROTE) y el PER.

**Qué te pide:** el precio. Las cifras que no vienen en las cuentas electrónicas las lee Claude en el informe
anual y en el informe de Pilar 3 (el de capital y riesgo), cada una con su página. Si la web del banco rechaza
la descarga, Claude no busca otra vía: te puede pedir el fichero.

**Qué no hace:**

- No calcula flujo de caja libre, deuda neta, EBIT, ROCE ni ROIC: en un banco no significan nada. Tampoco
  lo compara en una tabla con otros bancos.
- Solo analiza bancos cuyos préstamos a clientes son al menos el 40 % del activo y cuyo margen de intereses
  es al menos la mitad de sus ingresos. Los que viven de las comisiones quedan fuera.
- Un banco con aseguradora dentro solo entra si los seguros son como mucho el 3 % del activo.
- Las series empiezan hacia 2020, así que no enseñan cómo aguanta una crisis de crédito.

Mientras falten los préstamos, el margen de intereses, el margen bruto o la respuesta sobre los seguros, no
da ninguna cifra.

### Aseguradoras

Solo las de no vida que miden casi todos sus contratos por el método sencillo de la norma nueva de seguros, la
NIIF 17 (el «de asignación de la prima»).

**Qué te da:**

- Si asegurar gana dinero por sí solo: el margen técnico y el ratio combinado, diciendo cómo trata cada uno el
  reaseguro y el descuento.
- Cómo han ido las estimaciones de siniestros de años anteriores.
- El dinero de los asegurados, cuánto cuesta y en qué está invertido.
- La solvencia, con y sin las medidas transitorias.
- La rentabilidad, el precio frente al valor contable, el PER y lo que llega al accionista.

**Qué te pide:** el precio. El resto lo lee Claude en el informe anual y en el informe de solvencia (SFCR),
un PDF aparte que publica la empresa. Si la web rechaza la descarga, te puede pedir el fichero.

**Qué no hace:**

- No calcula flujo de caja libre, deuda neta, EBIT, ROCE ni ROIC, ni la compara en una tabla con otras.
- No mide ningún crecimiento de primas, siniestros, beneficio o patrimonio que cruce de 2021 a 2022: la norma
  cambió. Lo publicado con la norma antigua va en una tabla aparte.
- No analiza reaseguradoras, seguros de vida, las que hacen vida y no vida, los grupos donde los seguros no
  llegan a la mitad del pasivo ni las de EE. UU. Un banco que además asegura no se trata como aseguradora.
- Un grupo que solo tiene un pequeño brazo asegurador se analiza como una empresa normal.

Sin el total del pasivo, los pasivos por seguros y cuántos van por el método sencillo, no da ninguna cifra.

### Cifras que vienen como imagen

Algunos informes pegan una tabla como foto: tú ves la cifra, pero no es texto que se pueda buscar. De momento
se leen así **dos cifras de las inmobiliarias**, y solo si el informe no las da como texto en ningún sitio: la
rentabilidad inicial neta y el valor de los inmuebles que pertenecen a socios minoritarios.

**Qué te da:** la cifra con la marca `I` y una nota al pie con su página y la suma o división de la propia
tabla que la sostiene.

**Cómo se comprueba:** dos lectores automáticos, de modelos distintos, copian la tabla viendo solo la imagen.
Tienen que coincidir y las cuentas de la tabla tienen que cuadrar. Un importe, además, necesita que otra cifra
de la misma imagen coincida con las cuentas oficiales. Un porcentaje no tiene con qué contrastarse: se acepta
y la nota lo avisa («Sin contraste con las cuentas»). Los auditores miran también la imagen.

**Qué te pide:** nada.

**Qué no hace:** no hay segundo intento; si los dos lectores difieren o la cuenta no cuadra, es un hueco. No
lee otras cifras, páginas escaneadas, gráficos ni tablas dibujadas que no sean una imagen.

## Cómo se usa

Con todo [instalado](#instalación), pídeselo a Claude Code con tus palabras:

```text
analiza Inditex
analiza Merlin Properties; ayer cerró a <precio> €
interroga esta nota
revisa el PDF de este informe
```

También puedes llamarla con `/value-analyst:value-analyst`.

Si ya habías analizado una empresa con cuentas NIIF (las europeas, por ejemplo), puede que la primera vez
pida volver a descargarla. Es una sola vez: así sabe si lleva seguros dentro, que cambia lo que se puede
comparar entre 2022 y 2023.

Durante el análisis puede preguntarte tres cosas:

- **Qué empresa es**, si el nombre vale para varias. Nunca elige por ti.
- **El precio de cierre y su fecha.** Para las acciones europeas hace falta siempre, porque la fuente gratuita
  solo cubre EE. UU. Sin precio el informe sale igual, y todo lo que depende de él dice «no lo sé».
- **Dónde guardar el resultado.** Mientras trabaja, todo está en
  `~/.local/share/valor/runs/<TICKER> <fecha>/`.

Un análisis completo es largo: lee las cuentas, investiga en la web y lanza varios agentes. Los tres últimos
informes de prueba costaron entre 36 y 39 USD cada uno.

## Cómo trabaja

```mermaid
flowchart TD
    A[Identifica la empresa] --> B[Baja doce años de cuentas oficiales]
    B --> C[Resuelve los huecos leyendo el informe anual]
    C --> D[Clasifica la empresa y calcula las métricas]
    D --> E[Investiga el negocio: informes primero, web después]
    E --> F[Escribe la nota]
    F --> G{¿Cada cifra<br/>tiene dueño?}
    G -- no --> F
    G -- sí --> H[Tres auditores a ciegas]
    H --> I[Un juez nuevo para cada respuesta]
    I --> J[Corrige la nota y dibuja el PDF]
    J --> K{¿Pasa el control<br/>de entrega?}
    K -- no --> J
    K -- sí --> L[Entrega]
```

El interrogatorio es lo que más la distingue. Tres auditores, cada uno con un modelo distinto, leen una copia
de la nota sin ver el razonamiento de quien la escribió ni las preguntas de los demás. Cada uno defiende la
tesis contraria y pregunta. Las respuestas las valora un juez que no ha participado en nada, y lo que no se
sostiene se retira o se corrige.

## Por qué fiarse, y hasta dónde

**Lo que garantiza el motor:**

- **Un hueco no es un cero.** Si falta un dato, sale «—» con su motivo.
- **Dos fuentes que se contradicen no dan cifra.** Se enseñan las dos y se dice.
- **Cada cita se busca en el documento guardado.** Si el texto no está ahí, la nota no pasa.
- **Una cifra de la web no entra nunca en una tabla.** En el texto va marcada como externa y no verificada.
- **Nada se entrega sin pasar el control final**, que repasa la nota, las tablas, el PDF y el interrogatorio.

**Cada opinión necesita pruebas.** Las fuentes van por niveles:

| Nivel | Qué es | Cuánto vale |
|---|---|---|
| A | Cuentas, reguladores, tribunales, estadística oficial | Basta por sí sola |
| B | La empresa hablando de sí misma | Sola, se escribe «según la empresa» |
| C | Prensa seria, informes del sector, trabajos académicos | Necesita otra fuente independiente, B o C |
| D | Opiniones de clientes y empleados | Es opinión, nunca un hecho, y nunca va sola |

**Los límites:**

- Las cuentas se leen como las presenta la empresa. Si la empresa miente en ellas, el informe no lo sabrá.
- Los juicios sobre el negocio los escribe un modelo. El interrogatorio reduce los errores, no los elimina.
- Los auditores tienen orden de no mirar fuera de su copia, pero es una instrucción, no una barrera técnica.
- Lee siempre el apartado 10, «Lo que no sé», antes de decidir nada.

### Las marcas que acompañan a las cifras

Las más frecuentes; cada PDF trae la leyenda de las que usa.

| Marca | Significa |
|---|---|
| ✓ | Sale de las cuentas oficiales en formato electrónico |
| P, P½, P¹ | Leída de un PDF: comprobada, comprobada en parte, o leída una sola vez |
| Q | Usa un precio o un tipo de cambio |
| J | Lleva un juicio: una partida clasificada a mano o un criterio aplicado |
| I | Leída en una imagen del informe por dos lectores automáticos; no hay texto con que comprobarla |
| R | Un informe posterior la cambió |
| — | No hay valor; el motivo está en la nota al pie |

## Instalación

Hace falta Linux o WSL, Python 3.11 o posterior y [Claude Code](https://code.claude.com/docs).

1. **El motor**, desde la carpeta del repositorio:

   ```bash
   sudo apt install libpango-1.0-0 libpangoft2-1.0-0   # para dibujar el PDF
   python3 -m venv .venv && .venv/bin/pip install -e .
   mkdir -p ~/.local/bin && ln -s "$PWD/.venv/bin/valor" ~/.local/bin/valor
   valor status
   ```

   `valor status` tiene que contestar. Si no encuentra el programa, añade `~/.local/bin` al `PATH`.

2. **Tus datos**, en `~/.config/valor/config.toml`. Es un fichero privado: no lo subas nunca.

   ```toml
   sec_user_agent = "Tu Nombre tu@correo.com"   # la SEC pide un contacto
   alpha_vantage_key = "..."                    # opcional: precios de EE. UU.
   ```

   ```bash
   chmod 600 ~/.config/valor/config.toml
   ```

3. **La skill**, como plugin de Claude Code:

   ```bash
   claude plugin marketplace add "$PWD"
   claude plugin install value-analyst@value-analyst --scope user
   ```

   Reinicia Claude Code para que la cargue.

## Usar el motor sin la skill

El motor funciona solo, desde la terminal:

    valor find AAPL                       # busca la empresa
    valor fetch AAPL --years 12           # baja sus cuentas
    valor accounts AAPL --years 10 --table
    valor metrics AAPL --years 10         # rentabilidad, caja, solidez, crecimiento
    valor graham AAPL                     # los siete criterios
    valor gaps AAPL                       # lo que falta, y por qué
    valor compare AAPL KO WMT             # varias empresas, en euros

El resto de comandos, el servidor MCP de solo lectura y los límites conocidos están en
[`docs/engine.md`](docs/engine.md).

## Dónde está cada cosa

| Carpeta | Contenido |
|---|---|
| [`plugin/skills/value-analyst/`](plugin/skills/value-analyst/SKILL.md) | La skill: los diez pasos, las guías y las plantillas del informe |
| [`plugin/agents/`](plugin/agents) | Los tres auditores, el juez y el lector de imágenes |
| `src/valor/` | El motor |
| [`docs/engine.md`](docs/engine.md) | Referencia técnica del motor (en inglés) |
| [`docs/decisions/`](docs/decisions/README.md) | Por qué se decidió cada cosa (en inglés) |
| [`docs/PENDIENTES.md`](docs/PENDIENTES.md) | Lo que falta |
| `tests/` | Las pruebas; se pasan con `.venv/bin/python -m pytest -q` tras `pip install -e '.[dev]'` |

## Licencia

El código y la documentación propios llevan licencia [MIT](LICENSE). Quedan fuera, porque son de otros:

- **Las letras** de `src/valor/data/fonts/`, cada una con su licencia al lado.
- **Las cuentas de empresas** guardadas en `tests/golden/`: son copias de documentos públicos que se usan para las
  pruebas, y sus derechos son de quien los publicó.
- **Las dependencias**, cada una con la suya. Ojo con PyMuPDF, que es AGPL: si distribuyes el programa junto con ella,
  mira antes sus condiciones.
