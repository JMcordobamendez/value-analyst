# 0002 — filings.xbrl.org API shape and coverage

Date: 2026-10-21. Question: how does filings.xbrl.org expose ESEF/UKSEF reports, and are Inditex,
Diageo and Unilever covered? Spec open points: «filings.xbrl.org API shape and coverage for the
test companies, and the first ESEF year for each». Pluxee (the project's final test) and Sodexo
(its former parent) were probed too.

## Evidence

Probe: `python spikes/esef_probe.py` (`spikes/out/esef-2026-10-21.json`, not committed).

Observed while the plan was written (2026-10-21), all confirmed by the run:

- JSON:API. `GET /api/entities?filter=[{"name":"name","op":"ilike","val":"%…%"}]` finds an entity by
  name; `GET /api/entities/<LEI>/filings?sort=-period_end&page[size]=50` lists its filings; every
  filing has `period_end`, `fxo_id`, `published` (may be absent), `date_added`, `json_url`,
  `error_count` (also `country`, `report_url`, `warning_count`, `inconsistency_count`, `sha256`).
- LEIs: Inditex `549300TTCXZOGZM2EY83`, Diageo `213800ZVIELEA55JMJ32`, Unilever
  `549300MKFYEKVRWML317`, Pluxee `213800RQNIQT48SEEO85` («PLUXEE N.V.»), Sodexo
  `969500LCBOG12HXPYM84`.
- The xBRL-JSON (`documentInfo`, `facts`) has one entry per fact with `value` (a string), `decimals`
  and `dimensions` (`concept`, `entity`, `period`, `unit`, plus axes such as
  `ifrs-full:ComponentsOfEquityAxis`, and `language` on text facts). The period is
  `start/end` or an instant, in ISO datetime with an **exclusive end** (a year ending
  2025-01-31 is written `…/2025-02-01T00:00:00`).
- The same fact appears several times with identical values (presentation contexts).
- No fiscal-year label anywhere in the data.

Surprises found by the run (not in the plan):

1. **Unilever's API `period_end` is not the fiscal period end.** From the FY2022 report on it holds a
   date in February of the following year (2023-02-09, 2024-02-08, 2025-02-13, 2026-02-12), while the
   report itself ends on 31 December (`report_url` and the facts say 2022/2023/2024/2025-12-31). Only
   FY2021 carries 2021-12-31. The other four companies' `period_end` is the true period end.
2. **Unilever files twice per period**, a UKSEF `…-ESEF-GB-0` and an ESEF `…-ESEF-NL-0`, with equal
   facts (checked for the last two periods: same revenue, assets, `conflicting_repeats` 0). The
   probe counts them as «resubmitted» (they share `-0`) and `latest_per_period` just picks the one
   uploaded last (NL). They are twins, not resubmissions.
3. **Inditex's `-0`/`-1` are different language versions, not corrections.** The `-0` files are the
   original English-language uploads (2021–2025, no `published`, 1–2 warnings and 13–17
   inconsistencies on 2021–2023); the `-1` files are Spanish versions added on 2026-10-20 (the
   day before the run) with a `published` date and zero warnings. The `ifrs-full` facts are identical (checked for
   2025-01-31: same revenue 38 632 M and assets). `-1` winning is right, but it means the listing of
   a company can change overnight.
4. **Pluxee has only 2 filings (FY2024, FY2025); Sodexo has 3 (FY2022, FY2024, FY2025), with no
   FY2023** (nor FY2021 or earlier). The register is incomplete for older years.
5. Diageo reports in **USD** (Inditex EUR, Unilever EUR with some GBP per-share units, Pluxee and
   Sodexo EUR).

Result of the run:

| Company | Filings | Periods (first … last) | Resubmitted periods | Filings without `published` | `conflicting_repeats` |
|---|---|---|---|---|---|
| Inditex | 11 | 6: 2021-01-31 … 2026-01-31 | 5 (2021–2025; language versions, see 3) | 5 | 0 |
| Diageo | 5 | 5: 2022-06-30 … 2026-06-30 | none | 5 | 0 |
| Unilever | 10 | 5: API dates 2021-12-31, 2023-02-09, 2024-02-08, 2025-02-13, 2026-02-12 (true ends 2021-12-31 … 2025-12-31) | none really; 5 GB+NL twins (see 2) | 8 | 0 |
| Pluxee | 2 | 2: 2024-08-31, 2025-08-31 | none | 1 | 0 |
| Sodexo | 3 | 3: 2022-08-31, 2024-08-31, 2025-08-31 | none | 2 | 0 |

`error_count` was 0 on every one of the 31 filings. `conflicting_repeats` is 0 on the newest file of
each company and on the last two periods of each (Unilever GB and NL both); Inditex 2025-01-31 `-0`
and `-1` also 0.

`plain_facts` yields `ifrs-full:Revenue` (duration) and `ifrs-full:Assets` (instant) for the last
two periods of every company, with inclusive ends (e.g. Inditex 2025-02-01..2026-01-31 revenue
39 864 M EUR; Diageo 2025-07-01..2026-06-30 27 762 M USD; Unilever FY2025 (2025-01-01..2025-12-31) 50 503 M EUR (FY2024 was 52 479 M); Pluxee FY2025
1 287 M EUR; Sodexo FY2025 24 074 M EUR). Extension concepts use the company prefix (`itx`, `deo`,
`ul`, `plx`, `sodexo`); dimensional facts, dropped by `plain_facts`, are 65% of Inditex's newest file (650 facts, 225 plain), 41% of Diageo's (677/400), 43% of Unilever's (700/402), 49% of Pluxee's (474/244) and 41% of Sodexo's (525/310).

Fiscal-year labelling check (the company's own annual report: cover text of the report in `report_url`;
the inline-XBRL file is the whole annual report):

| Company | Period end | Year the company calls it |
|---|---|---|
| Inditex | 2026-01-31 | 2025 («Informe Anual de Gobierno Corporativo … ejercicio 2025») |
| Inditex | 2025-01-31 | 2024 (inferred: that report cites prior remuneration reports of «ejercicio 2023» and 2022; the cover itself names no year) |
| Diageo | 2026-06-30 | 2026 («Diageo Annual Report 2026») |
| Diageo | 2025-06-30 | 2025 («Diageo Annual Report 2025») |
| Unilever | 2025-12-31 | 2025 («Annual Report and Accounts 2025») |
| Unilever | 2024-12-31 | 2024 («Annual Report and Accounts 2024») |
| Pluxee | 2025-08-31 | 2025 («Fiscal 2025 Annual Report») |
| Pluxee | 2024-08-31 | 2024 («Fiscal 2024 Annual Report») |

## Decision

- Listing and download path: LEI -> `/api/entities/<LEI>/filings` -> `json_url`. **Accepted for the
  three companies** (Inditex 6, Diageo 5, Unilever 5 periods, `plain_facts` yields Revenue and
  Assets for the last two). **Fails the «five periods» bar for Pluxee (2) and Sodexo (3, with a
  hole at FY2023).** Fallback for Pluxee: the ESEF path gives FY2024 and FY2025 only (each carries
  one prior year as comparative, so FY2023 comes free); older history, if the engine needs it, has
  to come from another source (Sodexo's ESEF files cover the pre-spin-off group, a different
  perimeter, so they do not substitute).
- Which filing wins per period: the highest `-N` number, then the latest `date_added`
  (`latest_per_period`). Checked: no filing has `error_count > 0`, so no re-submission is worse than
  the one it replaces; the rule stands. Two caveats, neither changing the rule: the `-1` of Inditex
  is a language twin, and Unilever's GB/NL are jurisdiction twins; in both the `ifrs-full` facts are numerically equal, though often not textually ("8000000" vs "8000000.0"), so compare as `Decimal`. The extension concepts are not: Inditex's 44 `itx:` concepts in `-0` (English) and `-1` (Spanish) share no names, so never match extension concepts across twins.
- **The period key must not be the API `period_end` blindly** (Unilever, surprise 1). Plan 5 takes
  the true period end from the facts: **the latest end date among duration contexts of 300 days or
  more** (`fiscal_period_end` in the probe). The 300-day floor drops the 1-day dividend contexts that
  Unilever ends on the API date (2025-02-13, 2026-02-12). Verified live on all 31 filings of the five
  companies against the fiscal date in each `report_url` file name (for Unilever the folder date is the filing date): **31/31**. A filing with no duration of 300 days or more makes `fiscal_period_end` raise (`max` of an empty list); none of the 31 does, and Plan 5 must report it as missing instead. The API `period_end` is used only to
  order and to find the file. For Unilever `latest_per_period(rows)` is still unique per API date, so
  it works, but the dates it returns are not the fiscal ends.
  Rejected: «the 300-day context with the most plain facts» matches only 27/31, because the
  comparative year can be better populated: Diageo FY2022 gives 2020-06-30 (109 vs 106 facts),
  Unilever FY2024 GB and NL give 2023-12-31 (86 vs 85), Unilever FY2021 GB gives 2020-12-31. «The
  longest context» is also ambiguous (a 366-day leap year beats 365).
- Repeated identical facts collapse; **repeated facts with different values are a conflict**
  (`conflicting_repeats` was 0 for all five companies).
- Period ends are converted to inclusive (exclusive end minus one day), as `plain_facts` does.
- Fiscal-year label: year of the **true** period end, minus one when it falls in January, February or
  March (Inditex 2025-01-31 -> 2024; Diageo 2025-06-30 -> 2025; Unilever 2025-12-31 -> 2025;
  Pluxee 2025-08-31 -> 2025). The table agrees for every row (the Inditex 2025-01-31 row is
  inferred from text, not read from a cover). Applied to Unilever's API `period_end` it would give
  the right year only by luck (Feb dates minus one), so use the true end.
- First ESEF year per company, as the register lists it (earlier years may be absent from the
  register rather than non-existent): Inditex period ending 2021-01-31 (FY2020); Diageo 2022-06-30
  (FY2022); Unilever 2021-12-31 (FY2021); Pluxee 2024-08-31 (FY2024; spun off Feb 2024, so no
  earlier report exists); Sodexo 2022-08-31 (FY2022, then a gap to 2024).

## Consequences for later plans

- Plan 5 implements the ESEF adapter on `plain_facts`/`latest_per_period` and the label rule above,
  with the period end read from the facts, not from `period_end`.
- Plan 5 compares `ifrs-full` duplicates across `-0`/`-1` as `Decimal`: they are numerically equal but can differ textually ("1.20" vs "1.2").
- Plan 5 must treat a null fact value as missing: `plain_facts` does `str(fact["value"])`, which turns null into the string "None", and `Decimal("None")` then raises in `summarise`.
- Plan 5 must treat a missing `published` date as normal (about two thirds of the filings lack it).
- Plan 5 must tolerate several filings for one period (language and jurisdiction twins) and assume
  they agree, checking it (`conflicting_repeats`, and revenue/assets equality across twins).
- The Pluxee final test will have two fiscal years from ESEF (FY2024, FY2025) plus the comparative
  year inside FY2024's file; the engine cannot require five years for it.
- Currency varies (Diageo USD): units come from the fact, never assumed EUR.
