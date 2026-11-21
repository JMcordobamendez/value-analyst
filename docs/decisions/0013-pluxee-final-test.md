# 0013 — Pluxee, the final test

Date: 2026-11-21 (Plan 7, Task 9 and its fix rounds 1 and 2). This file starts with «Before the run»: what the
frozen ESEF reports of Pluxee showed before the real, paid session, so that the session is not the first time
the engine sees Pluxee. The sections after the run belong to the later tasks.

## Before the run

Pluxee's public ESEF reports (fiscal years 2024 to 2026, year end 31 August) were frozen under
`tests/golden/esef/PLUXEE/` and the engine was run on them offline (`tests/test_pluxee_golden.py`, plus the
generic `tests/test_esef_golden.py`). Three things came out of it.

### Finding 1: the extension labels were lost (an engine bug since Plan 5)

`test_pluxee_unmapped_short_term_debt_is_a_gap_not_a_silent_zero` failed: the gap of
`plx:CurrentBorrowingsAndFinancialDebts` (137 million euros at 2026-08-31, which is the «Short-term financial
liabilities» row of the balance sheet, p. 109 of the 2026 report) had `label: None`.

- **Cause.** In the package's label linkbase one `xlink:label` can carry several resources (here the standard
  label and the documentation of the same concept), and one arc points to all of them. `read_package` kept a
  dictionary `xlink:label -> resource` and so only the last resource of each label.
- **Real scope.** Not only Pluxee. Measured on the 29 frozen packages with `tools/measure_label_loss.py` (the
  command: `PYTHONPATH=src python tools/measure_label_loss.py`; it runs the offline fetch of each golden
  company twice, with `read_package` of `a6c3559` and with the current one):
  - the extension gaps that had no label with the old reader: Diageo 57 of 57, Pluxee 19 of 19, Unilever 46 of
    46 and Inditex 0 of 22, 122 concepts in all (by concept, not by gap row: the stored rows are concept x
    period x document);
  - gain: 154 concepts are labelled by the current reader in some package the fetch reads and by the old reader
    in none (Diageo 66, Pluxee 26, Unilever 62, Inditex 0). Inditex counts 0 because its one affected member,
    `itx:ReservasDeInversionesContabilizadasSegunElMetodoDeLaParticipacionMember`, lost its label in 4 of the 6
    packages the fetch reads (the report closing 2023-01-31 and the three after it) but kept it in the 2021 and
    2022 ones, so the old reader did label it somewhere (checked with the tool: per package, old 46 -> 46,
    46 -> 46, 23 -> 24, 22 -> 23, 22 -> 23, 22 -> 23 labels). The first review counted 156: a concept counted once
    it lost its label in any of the 29 files, which adds that member and its English twin
    (`...ReservesOfCompaniesAccountedForUsingTheEquityMethodMember`), which only the EN files, not read by the
    fetch, carry. None of these figures (154, 156, and the 155 the second review got by counting only the packages the fetch reads) is stored: only gaps keep evidence, and no Inditex
    gap lost its label;
  - in the packages the fetch reads, 4 of Inditex's 6 had fewer labels under the old reader (7 of its 11 files in
    the first review, which counts the EN twins too), and always a member, never a gap concept;
  - the old figure of «609 labels» was the sum of labels added over 29 package reads (twins and files frozen
    twice counted again), not a count of labels, and is withdrawn.
  The evidence of a gap (label, definition, anchors) is only shown beside the gap and never applied by the
  engine, so no figure was wrong; the skill simply showed less than it should. Since Plan 5 (`package.py` is
  of 2026-10-31) and until `35830d9`. Old against new over the 29 packages: 0 labels changed, 0 removed, 0
  definitions and 0 anchors different.
- **Fix** (`35830d9`, tightened in fix round 2). Every resource per `xlink:label` and every locator per
  `xlink:label` is kept (XLink allows several of each); the standard label feeds the label and the
  documentation the definition. Round 2 added: a repeated locator counts once (no repeated anchor); the
  definition is chosen by the same language rank as the label (English first, then the first that appears);
  and a cap `MAX_RELATIONSHIPS` (1,000,000) on the locator-to-target pairs the arcs expand to in the whole
  package, counted before each arc is walked. The fan-out is a product, so a hostile or broken linkbase of a
  few hundred KB cost tens of seconds and hundreds of MB; past the cap the package is refused whole
  (`package_too_large`, as the other limits). The 29 real packages reach at most 185 pairs. Round 3: the
  locator dedup is an insertion-ordered set per label (a list membership test was quadratic in the locators of
  one label), and the tests pin the cap over the definition arcs, before any pair is walked, and over several
  files and links together.
- **Tests.** `tests/test_esef_package.py` (a label and a documentation sharing one `xlink:label` in both
  orders; a locator label shared by two concepts, for labels and for anchors; a repeated locator; English
  documentation whatever the order; the cap, over the reviewer's two quadratic shapes, refused at once), and
  `tests/test_esef_golden.py`, which now requires a label on every extension gap of the four companies when
  the package was read.
- **Mutations** (task `p7-9`, the rows of `tools/mutations.toml`, all KILLED by assertion): last resource
  wins; last locator wins; the cap removed from the label arcs, and from the definition arcs; the pairs counted
  per arc instead of in the whole package; the cap checked after the label arc is walked, and after the
  definition arc is walked; the locator dedup by a list membership test (linear time, pinned by a bound of 5 s
  against 35 s for the quadratic one).

### Finding 2: `acquisitions` 2024 is stored positive, and it is right

Adding Pluxee to the generic sign test (`tests/test_pdf_sign_convention.py`) flagged `acquisitions` 2024 stored
as +62,000,000, against a list that says a payment is negative. The ESEF reports (FY2024 and FY2025) tag it
`CashFlowsUsedInObtainingControlOfSubsidiariesOrOtherBusinessesClassifiedAsInvestingActivities` as
-62,000,000, which is an inflow.

- **Ruling (the controller, 2026-11-21): the engine is right.** Pluxee's 2024 annual report
  (sha256 `8ae06b28041c8e00c97156c8d0ab14b9c402507f6e877ca5fe2bd0c927f5792e`), consolidated cash flow statement,
  pdf page 94 (printed page 92), prints «Business combinations (net of cash acquired)(2) 4.1 62 —». Footnote 2:
  «Including 65 million euros corresponding to cash and cash equivalents held by Ben (Santander's Employee
  Benefits activity in Brazil), acquired on June 2024». The net 62 is an inflow because the cash acquired
  exceeded the price paid.
- **What was done.** One exact exception in the sign test, `("PLUXEE", "acquisitions", 2024, "62000000.0")`,
  with that citation in its comment. It is not a skip: it must be present in the violations, or the test fails
  saying the exception is dead; no other line, year or company is excused.
- **Parked: `src/valor/pdf/identities.py` (the sign check at line 471).** The PDF reading refuses a stored
  value whose sign is not the one the list expects, so for a genuine positive net acquisition it refuses a right
  figure from the PDF. That is conservative: it refuses a right figure and never lets a wrong one through. Left
  as it is; a company that really reports a net inflow would need a rule there.

### The 2023 and 2024 float figures

`test_pluxee_client_funds_stay_out_of_cash_net_debt_and_the_ev` asserts `client_float` of 2023 and 2024
(-2,607 and -2,755 million). The 2026 extract does not contain those years, so the implementer could not check
them by hand. The review did, from the 2024 extract of Plan 6 (pdf page 93, printed 91): restricted cash 973
(2024) and 936 (2023), value in circulation 3,728 (2024) and 3,543 (2023). So 973 - 3,728 = -2,755 and
936 - 3,543 = -2,607, and both hold (`client_float` is the funds less the obligations).

### What was checked by hand against the 2026 report

Eight rows of `tests/golden/esef/SOURCES.md` (revenue, attributable profit, total assets and operating cash flow
of 2025 and 2026, pdf pages 108 to 110), all equal to the engine; also cash 1,306, restricted cash 922, value in
circulation 3,906, and, on page 345, 141,331,634 ordinary shares issued less 3,691,345 treasury shares
= 137,640,289, and 141,331,634 + 63,040,363 special voting shares = 204,371,997 (the ESEF `shares_issued`, which
therefore is not the ordinary shares).
