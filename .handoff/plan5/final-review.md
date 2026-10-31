# Plan 5 final review (whole branch e384b71..52317e0)

Reviewer: final Opus review. Scope: cross-task consistency of CLI, engine, precedence, mapping, Ficha
`identity`, skill contract (plugin/), README and decision 0010, against the spec and the plan.
I ran no network calls and no full suite. Every repro below runs offline on the repo's own fixtures
(`tests/esef_support.py`, `tests/factories.py`) through `valor.cli.main`, with
`PYTHONPATH=/home/user/rv-final/src` and the shared venv. The scripts are in the session scratchpad:
`repro_ccy.py`, `repro_comp.py`, `repro_ticker.py`.

## Verdict: CHANGES

Two MED defects break the plan's own guarantees. F1: a figure is shown under a currency it is not
in. F2: an own year the 20-F reports is lost to a year the ESEF data has only as comparatives. The
rest are LOW. Task 21 and the parked or accepted items in the ledger are not findings.

What checks out: SourceRefused is re-raised at every catch site (cli.py:333/360/392,
esef/pipeline.py:93/171/184, esef/client.py:136, gleif.record/isins, sec/client.py:162,
pipeline.py:187). Exit code 2 is used only for `ambiguous` (cli.py:261/301/386/451). Usage errors
exit 1. `other_currency` facts carry no value and `precedence.merge` never converts. The identity
table matches SKILL.md (bare «—», only the CIK crosses). The contract codes match the CLI.

---

### F1 — MED — `--primary sec` with a 20-F in another currency: the figures are labelled with the ESEF currency
- Where: `src/valor/cli.py:213-223` (`_facts` returns the SEC series when the primary is `sec_xbrl`).
  `_analysable` (cli.py:269-294) keeps `company.currency` from the `lei:` company. That currency is
  then read by `analysis.py:167`, `metrics/market.py:49-62` (it converts the quote to it),
  `metrics/graham.py:66` (`flow_eur` of the revenue) and `compare.py:75`.
- Scenario: `fetch <LEI> --sec EJM --primary sec`, where the ESEF reports are in EUR and the 20-F in
  USD. `accounts <LEI>` and `metrics <LEI>` answer `"currency": "EUR"`, and every figure 2020-2025
  is the 20-F's USD value (`source: sec_xbrl`). Graham's minimum revenue converts USD as if it were
  EUR, and a quote is converted to EUR to sit beside USD figures. This is a real case: Diageo's 20-F
  history is mostly in GBP (so `reporting_currency`, which picks the currency with most facts,
  gives GBP), while its ESEF currency is USD.
- Evidence: `repro_ccy.py --primary sec` printed `accounts 0 EUR` and then
  `2020 600000000 sec_xbrl official` … `2025 1000000000 sec_xbrl official`, with the 20-F rows'
  unit set to USD. `metrics 0 EUR`.
- Smallest fix: in `_analysable`, when the link's primary is not the company's own source, use
  `replace(company, currency=other.currency)`. Alternatively, refuse `--primary sec` at fetch when
  the two currencies differ. Add a CLI test with a USD 20-F.

### F2 — MED — a year the ESEF data has only as comparatives beats the 20-F's own year of it
- Where: `src/valor/precedence.py:33-38`. `_reported` counts a year as the primary's when any fact of
  it has a value. A year that exists only as the comparative of the first ESEF report therefore
  counts as "primary-reported". Then at `precedence.py:86-88` every line that comparative does not
  carry keeps the primary's `no_filing_for_year` padding, and the 20-F's own figure is dropped.
  `calc.py:218-220` later reads that padding inside the series as `FILING_MISSING` ("a report is
  missing"), but the 20-F did report the year.
- Scenario: the first ESEF report is FY2023, with FY2022 as its comparative. The 20-F has FY2021 to
  FY2023 own years with `capex_ppe` = -55m. After `fetch <LEI> --sec EJM`, `capex_ppe` reads
  2021 = -55m (sec), 2022 = None `no_filing_for_year` (esef), 2023 = `not_tagged`. The summary
  still lists 2022 among `compared_years`. The real case is Unilever: ESEF starts in 2021 (decision
  0010, step 1), so 2020 is a comparative-only ESEF year. Its 20-F gives the note-level lines that
  ESEF never tags (`dep_ppe`, `lease_interest`, …), and those are lost for 2020, so the maintenance
  capex, the FCF and the EBIT without leases are unknown there without need.
- Evidence: `repro_comp.py` printed
  `capex_ppe [('2020', None, 'sec_xbrl', 'not_tagged'), ('2021', '-55000000', 'sec_xbrl', None), ('2022', None, 'esef_xbrl', 'no_filing_for_year'), ...]`
  and the summary `"cross_check_years": [2020, 2021], "compared_years": [2022, 2023, 2024, 2025]`.
- Smallest fix: count as "the primary reports" only the primary's own-report years. An own year
  marks an untagged line `not_tagged` or `note_only` and never pads it with `no_filing_for_year`;
  the ESEF `reports` keys give the same set. A comparative-only primary year that the cross-check
  reports as its own is then taken whole from the cross-check, with the comparative lines still
  compared (a disagreement stays a conflict). Pin it with a precedence test and a CLI test like the
  repro.

### F3 — LOW — `--primary sec`: `gaps` and `override` work on the source the analysis does not read
- Where: `cli.py:531-534` (`cmd_gaps` reads `_own_facts` and `store.gaps` of the `lei:` company
  only). SKILL.md step 2 ("The name the later commands take": the LEI) and step 3 (`valor gaps
  <TICKER>`, `valor override <TICKER> …`).
- Scenario: with `--primary sec`, the years shown are the 20-F's, but `gaps <LEI>` lists the ESEF
  extensions and `no_mapping` items. An override the skill applies to the LEI changes only the
  ESEF series, which is the cross-check. The 20-F's own gaps are never shown to the skill, so they
  stay unresolved. Nothing is invented, but the gap step does nothing for a primary-SEC company.
- Smallest fix: when the link's primary is the other company, add to `gaps` a pointer to the
  primary's gaps (for example `"primary_gaps": "sec:<CIK>"`), or list them under their own key. In
  SKILL.md step 3, tell the skill to resolve gaps and overrides on `sec:<CIK>` when
  `cross_check.primary` is `sec_xbrl`.

### F4 — LOW — fetching the 20-F again (`--sec`) silently drops an earlier `--primary sec`
- Where: `cli.py:428` (`primary = SEC if args.primary == "sec" else ESEF`, which ignores the stored
  link).
- Evidence (run): `fetch L --sec EJM --primary sec` gave `sec_xbrl "the option --primary"`.
  `fetch L` then gave `sec_xbrl` (kept). `fetch L --sec EJM` gave `esef_xbrl "default: the ESEF
  report of the home listing"`. Decision 0010 says "a second fetch keeps what the first was given",
  and SKILL.md says `--sec` "fetches the 20-F again", not that it resets the primary.
- Smallest fix: `primary = args.primary or (kept_link or {}).get("primary") or "esef"`, with
  `chosen_by` saying when it was kept.

### F5 — LOW — README, decision 0010 and SKILL.md claim the shared ticker answers `ambiguous`; in the real cases it silently answers the 20-F alone
- Where: README.md:153-154, docs/decisions/0010-esef-ifrs.md:70-72, plugin SKILL.md:116-119.
- The ticker is shared only when `--ticker` equals the SEC ticker. SKILL.md step 2 tells the skill
  to pass the exchange ticker (Diageo DGE, but DEO at the SEC; Unilever ULVR, but UL). After
  `fetch <LEI> --sec EJM` (no `--ticker`), `accounts EJM` answered `company_id: sec:0000888888` with
  exit 0: the 20-F company alone, not the merged company (`repro_ticker.py`). This is worse than
  the parked limit, which records a clean `ambiguous`. The skill is safe because it switches to the
  LEI, but a person who types `valor metrics DEO` gets a 20-F-only analysis with no warning.
- Smallest fix: correct the three texts ("when `--ticker` is the SEC ticker; otherwise the SEC
  ticker names the 20-F company alone"). Optionally add a note to the `sec:` company's read output
  when an ESEF company links to it.

### F6 — LOW — README says Plan 5 gave all four US-GAAP-empty lines an IFRS candidate
- Where: README.md:205: "four of them had no US GAAP candidate (plan 5 gave them IFRS ones)".
- False for two of the four: `other_finance_costs` (`mapping_ifrs.toml:70-73`, `candidates = []`)
  and `client_funds_obligations` (`mapping_ifrs.toml:115-118`, `candidates = []`).
  `tests/test_chart_closure.py` `NO_US_CANDIDATE` says the same ("no element in either standard",
  "an extension in both standards").
- Fix: "…two of them (amort_other, provisions) have IFRS candidates since plan 5; other_finance_costs
  has none in either standard and client_funds_obligations is an extension (override, plan 7)".

### F7 — LOW — the 20-F's basis events reach the analysis with the 20-F's year labels
- Where: `cli.py:286-291` merges `first_fiscal_year` of both sources by `min`, without the relabel
  by period end that `precedence._relabel` applies to the figures. The events carry `period_end`.
- Scenario: a January-to-March year end that the two sources label one year apart (the case
  `precedence.py` exists for). An IFRS 16 adoption seen only in the 20-F (as for Unilever, here with
  a March year end) lands one year off in the ESEF-labelled series. The `basis_break` flag of
  `Grid.average` and the "NIIF 16 desde FY…" note then sit on the wrong year. The same happens with
  `--primary sec` for the ESEF events. None of the three test companies triggers it (Dec, June, and
  Inditex has no 20-F).
- Fix: map each event of the non-primary source to the primary's label through its `period_end`
  (the same `_relabel` pairing) before taking the minimum.

### F8 — LOW — a mistyped ISIN in `find` needs the SEC contact and answers `config`
- Where: `cli.py:343-349`. An ISIN-shaped code that fails its check digit is not `is_isin`, so it
  falls into `_sec_ready`, which requires the contact, before `SecClient.candidates` raises
  `UnsupportedQuery`.
- Evidence (run, empty HOME, not offline, no `VALOR_SEC_USER_AGENT`): `find ES0000EJEMP4` gave
  `{"error": "config", ...}`. With `VALOR_OFFLINE=1` it gave `unsupported_query`. SKILL.md step 1
  says an ISIN needs no SEC contact and that a bad check digit is `unsupported_query`.
- Fix: in `cmd_find` (and `cmd_fetch`), raise `UnsupportedQuery` for the ISIN shape
  (`sec/client._ISIN`) before `_sec_ready`.
