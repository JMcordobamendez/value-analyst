# Qualitative research

The filings alone are not enough for moats, competition and management: research the web too, and
generously. The qualitative part is not to be skimped on. What the engine checks (rule 7 of
`valor check-note`) is what the tiers of your sources allow; what the sources actually say is what the
interrogation attacks. Both must hold.

## 1. Read the filings first

This plan analyses US filers (SEC). European ESEF filers come in the paragraph below. The sources of a
US filer are the 10-K (Items 1, 1A, 7 and the segment note), the auditor's report, the proxy statement
(DEF 14A) for pay, ownership and related parties, and Form 4 for insider trades.

For a company outside the US (ESEF/UKSEF) the stored ESEF report is the annual financial report itself:
the management report, the consolidated statements with their notes and the auditor's report. Cite it by
its filing id and the heading: `«...» [cita: <filing id>, Note 2 - Accounting policies]`. Beside it read
the corporate governance and remuneration reports (often separate documents at the national officially
appointed mechanism: CNMV, AMF, the FCA's National Storage Mechanism, AFM, Consob, the
Unternehmensregister), the notifications of managers' transactions (Market Abuse Regulation, article 19:
CNMV «operaciones de directivos», AMF BDIF, FCA RNS) and of major holdings, all tier A from the mechanism (B on the company's own site), once stored with
`valor snapshot`. A 20-F at the SEC, when the company files one, is a filing too.

Business description (Item 1), risk factors (Item 1A), management's discussion (Item 7), the segment note, the
auditor's report, the proxy statement DEF 14A (pay, ownership, related parties) and the competitors' own 10-Ks
(often the best evidence about a rival's position). `valor fetch` stores the company's own annual filings, and
the run lists them in `documents`; cite them by accession and section: `«...» [cita: 0000320193-23-000106,
Item 1A]`. The run lists neither the proxy statement, nor Forms 4, nor any filing of a competitor, even after
its own `valor fetch`: `valor check-note` refuses a citation of them by accession. Store each with `valor
snapshot <its address> --run "<run file>" --tier A --published <date filed>` and cite the id that answers; if
it is refused, say that the filing could not be read where it matters (a rival's, in section 8). For capital
allocation read the cash-flow lines of `valor accounts <TICKER> --years 10 --table` (acquisitions, buybacks,
dividends paid, share issuance, stock-based compensation): those figures go in the note as
`{{valor:line.<id>:<FY>}}`, never typed.

## 2. Then the web

Earnings-call transcripts and investor presentations (among them the company's own current guidance, for
«Último periodo»); regulators and competition authorities (FTC,
DOJ, European Commission, patent offices); industry bodies and official statistics; reputable press and
trade press; customer and supplier evidence (price changes, contract wins and losses, switching,
churn); management track record (past roles, earlier promises against results, insider transactions
from official registers: SEC Forms 3, 4 and 5); litigation.

Every page or document you quote is stored first:

    valor snapshot <url> --run "<run file>" --tier A|B|C|D --published YYYY-MM-DD

`--published` only when the page states its date. If `snapshot` answers `snapshot_not_storable`
(paywall, page built by scripts, scan) or `snapshot_refused`, the source cannot be quoted: link it as
context, without a figure. `snapshot_excluded` is an AI-generated summary: find the page it summarises.
Never quote from memory and never paraphrase a quotation.

## 3. The tiers

| Tier | What | How it counts |
|---|---|---|
| A | official: filings, regulators, courts, official registers and statistics | stands alone |
| B | the company, not audited: transcripts, presentations, press releases | the company speaking; alone, «según la empresa» |
| C | independent: reputable press, trade press, industry reports, academic work | with a second independent B/C source |
| D | voice of customers and employees: reviews, app stores, forums, Glassdoor-type sites | opinion, never fact, never alone |
| excluded | AI summaries, content farms, anything stating facts without an author or a date | never a source |

A stored filing is tier A by itself; a snapshot has the tier you give it. Tier A vouches for the facts of a
filing (its accounts, contracts, risks, litigation, pay), not for the company's praise of itself. «We are the
leader», «our brand is strong», a strategy or a letter to shareholders are the company speaking wherever they
are printed: a judgement that rests only on them carries «según la empresa», and a moat source is not
`presente` on them alone: it also needs a fact that shows it (prices held, customers kept, returns above the
competitors' over the years) or an outside source. Independence is by
registrable domain: www.reuters.com and news.reuters.com are one source, so two pages of one site never make
"two independent sources". A web source without a stated date (no `--published`) counts for nothing in the
rule below: it is weak, and so is any judgement that rests on it. A source older than three years that
supports a current claim is flagged.

Excluded, never stored and never quoted: AI-generated summaries and answers (assistants, "AI mode"
pages, AI encyclopaedias), content farms, and anything that states facts with no author or date that
can be established. `valor snapshot` refuses them (`snapshot_excluded`); look for the page the summary
rests on.

## 4. The evidence rule, as a marker

Every judgement of the note carries its marker, at the end of the sentence or paragraph that states it:

    [juicio: <key>=<value>; fuentes: <id>, <id>; <qualifier>]

The keys and their values (`valor.judgements.KEYS`):

- `foso.intangibles`, `foso.costes_de_cambio`, `foso.efecto_red`, `foso.ventaja_en_costes`,
  `foso.escala_eficiente`: `presente`, `ausente`, `no_lo_se`;
- `foso`: `ninguno`, `estrecho`, `amplio`, `no_lo_se`; `foso.confianza`: `alta`, `media`, `baja`;
- `lynch`: `slow_grower`, `stalwart`, `fast_grower`, `cyclical`, `turnaround`, `asset_play`, `no_lo_se`
  (justified from the figures: a `{{valor:...}}` in the same paragraph);
- `fisher.p01` to `fisher.p15`: `si`, `no`, `no_lo_se` (`si` or `no` only with a quoted passage in the
  same paragraph, with its `[cita: …]` or in a `[dato: …]`; an engine figure is not a passage; with none,
  `no_lo_se`);
- `direccion.historial`, `direccion.dichos_y_hechos`, `direccion.vision`, `direccion.alineamiento`,
  `direccion.capital`, `virtud.sabiduria`, `virtud.justicia`, `virtud.valor`, `virtud.templanza`:
  `favorable`, `desfavorable`, `mixta`, `no_lo_se`;
- `propiedad`: `fundador`, `familiar`, `estado`, `financiero`, `dispersa`, `no_lo_se`;
- `promesa`: `cumplida`, `incumplida`, `parcial`, `pendiente` (one per promise; its result, an engine
  figure, in the same paragraph);
- `voz.clientes`, `voz.empleados`: `favorable`, `desfavorable`, `mixta`, `no_lo_se`, with `muestra=N`.
- `inmuebles.valoracion`, `inmuebles.deuda`, `inmuebles.reparto` (a property owner) and `promotora.ciclo`,
  `promotora.suelo`, `promotora.caja` (a developer; a company that does both takes the six): `favorable`,
  `desfavorable`, `mixta`, `no_lo_se`.
- A bank: `banca.provisiones` (`prudentes`, `justas`, `insuficientes`, `no_lo_se`) and `banca.depositos`
  (`estables`, `mixtos`, `volatiles`, `no_lo_se`).
- `partes.valoracion` (a run with parts only): `favorable`, `desfavorable`, `mixta`, `no_lo_se`. It judges how
  far the outside values can be relied on: who gave each one (a market price, an independent appraiser, the
  company itself), when, and what the closing lines of the table leave out. Never whether the price paid for the
  rest of the group is high or low. `favorable`: they can be relied on; `desfavorable`: they cannot; `mixta`:
  some can and some cannot. The PDF prints it as «Fiabilidad de los valores de las partes: alta, baja o
  desigual». When every value is declared by the company,
  `favorable` also carries «según la empresa». With parts,
  `limite.financiera_cautiva` is compulsory too and agrees with the answer given to `valor group-part`.
- `banca.provisiones` (`prudentes`, `justas`, `insuficientes`, `no_lo_se`) and `banca.depositos` (`estables`,
  `mixtos`, `volatiles`, `no_lo_se`): the two of a bank's note and of no other.
- `seguros.reservas` (an insurer): `prudentes`, `justas`, `insuficientes`, `no_lo_se`. In the note, «reservas
  prudentes» goes with this judgement and its sources, with a figure that shows it, or as a doubt.
- `limite.financiera_cautiva`: `material`, `no_material`, `no_lo_se` (a captive finance arm that distorts
  leverage and EV; read in the segment note of the annual report, an A source).

The rule, in one line: **A alone; or two independent dated sources of tier B or C, one of them C; D
never alone** (D supports or contradicts, for instance whether customers see the product as better or
would switch). Not enough evidence means `no_lo_se` or «evidencia débil».

A judgement that states something (a moat source `presente`, a moat, a Fisher point answered, an assessment of
the management or of the owner) needs **an A source, or two independent B/C sources one of them C**; a Fisher
point answered also quotes a passage in its own paragraph, with its `[cita: …]` or in a `[dato: …]`
(check-note refuses it otherwise); each point answered is its own paragraph, and those left at `no_lo_se` go together in one, with
all their markers. Otherwise write `no_lo_se`, or keep the judgement with the qualifier «evidencia débil»; one
that rests only on the company (B) carries «según la empresa». A D source can support or contradict but never
stands alone. A source older than three years that supports a current claim carries «fuente antigua» (the
table «Fuentes» shows the age of each). When in doubt, `no_lo_se`: with it, `fuentes:` may list the sources
that were looked at or be left empty (`[juicio: foso=no_lo_se; fuentes: ]`).

## 5. Management and ownership (mandatory)

For the CEO, the CFO, the chair and any controlling shareholder:

- **track record** (`direccion.historial`): career, earlier companies and how they fared, tenure, how
  they reached the post;
- **what they said against what they did** (`direccion.dichos_y_hechos`, and one `promesa` per
  promise): interviews, podcasts, conference talks, shareholder letters and calls over several years; does what
  they said in year N show up in the figures of N+2 to N+5?
- **long-term vision and commitment** (`direccion.vision`): horizon of their goals, capital allocation
  consistent with it, willingness to take short-term pain, time given to the company (other boards, side ventures);
- **skin in the game and pay** (`direccion.alineamiento`): shares held (proxy statement, which carries the pay report; Forms 4),
  insider purchases and sales, pay against results and peers, how incentives are measured;
- **owner type** (`propiedad`): founder-led, family-controlled (which generation, how the family governs, history of conflicts or
  succession), state, financial investor or dispersed;
  related-party transactions and dual-class shares;
- **the Stoic virtues** (`virtud.*`), each a judgement with evidence or `no_lo_se`: wisdom (sound
  judgement, admits and learns from mistakes), justice (fair to shareholders, employees, customers and
  suppliers; no self-dealing), courage (unpopular long-term decisions, bad news told plainly),
  temperance (moderate pay and perks, no empire-building or vanity projects);
- **red flags, searched explicitly**: sanctions, fraud or governance scandals, litigation, aggressive
  accounting at earlier companies, abrupt departures.

A video or audio interview is quoted only from a stored transcript (published or captions); without
one it is context, not evidence.

## 6. The voice of customers and employees (tier D)

Read a broad sample: many reviews, spread over time, on two sites at least. Report the pattern (what is
praised, what is criticised, how it changes over time), judge whether the criticisms are reasonable (a
real flaw of the product or service, or noise: delivery mishaps, one-off anger, off-topic), and watch
for fake or brigaded reviews (bursts, identical wording). The marker states the sample:
`[juicio: voz.clientes=mixta; fuentes: <two D ids or more>; muestra=120]` (and `voz.empleados` the
same way, one marker per paragraph of the pattern); the engine asks for 30
reviews at least (`valor.judgements.MIN_SAMPLE`). Cite a few stored examples. A `voz.*` marker always states its sample and its two sites, even with `no_lo_se`
(`valor check-note` answers `voice_sample`, `voice_one_site`): without such a sample write no marker and quote no review; say there
is not enough of a sample. A D source quoted outside such a paragraph is opinion stated as fact
(`opinion_as_fact`).

## 7. Numbers from the web

Market share, industry size, prices: never in a table, never as an engine reference. In prose,
`[externa, no verificada: <URL>]`, with the URL stored as a snapshot (so it has a tier). Write that the
figure is not verified.
