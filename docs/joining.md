# Trial of the last joining (2026-12-27)

`claude/all-trial` is a trial and does not enter main. It starts at `claude/images-whole` (82e8aea, whole suite
green) and brings in, in this order:

| Branch | Tip joined | Merge commit |
|---|---|---|
| `claude/banks-whole` | 321961e, then 453a128 | 599250b, 3dbe434 |
| `claude/insurers`, through `claude/kinds-both` | 67f739b (holds insurers 80c7ac6) | 50a0982 |
| `claude/rental-income` | c747be2 | 08c5af3 |
| `claude/kinds-both` | 4ab0b6a, its resolutions | 9cf5abe |

## 1. Clashes git does not mark

Each would have gone in silently. Look at these first.

| Clash | Resolution |
|---|---|
| Store: the pictures and the banks each made step 14 of the schema, so a store of the pictures at 14 failed on «duplicate column: image» and had no `document_mark`. | Marks' step goes first, pictures' after; `_migrate` sees a store with `image_refusal` and no `document_mark` and gives it the marks' step (`tests/test_joined.py` opens a store of each branch). |
| Insurers read a record's qualifiers as the last column of the row (`row[-1]`); banks put `group_page` after it, so qualifiers were lost (5 tests of insurers) or a record with a group passage crashed (2 of banks). | `_write` is given the qualifiers by name. |
| The insert of a figure of a picture had no `group_page`. | The row carries an empty one, and the insert names both columns. |
| A figure of a picture skipped the banks' gate of a parent-only document. | Refused (`printed_measure_no_group_passage`) when the record has a perimeter. |
| A figure of a picture did not say the marks of its document. | It says them, as a figure of the text does. |
| `--unquantified`, `--group-quote`, `--group-page` beside `--readings` were dropped in silence. | `usage` error. |
| Insurers' fetch keeps one basis per year; a test of the cuts used a stand-in insurer that needs a balance of an IFRS 4 year. | The test of `claude/kinds-both` (a general company with an insurer inside). |
| Banks cut both sides of the year of a change of perimeter; a test of insurers asked for growth in the year after. | The banks' rule; the test as `claude/kinds-both` has it. |
| `book_per_share` was twice in the words of `reasons.py`. | One. |

## 2. Clashes git marks

| File | Resolution |
|---|---|
| `contract.toml` | Union of the error codes and modules. |
| `cli.py` | Both branches of `printed-measure` (picture and text, with the banks' options); `_check_bank` and `_check_insurer` both registered. |
| `printed.py` | `image`, `marks` and `group_page` all kept; `_qualified` takes `absent=` and the banks' document gate stays. |
| `store.py` | See above. |
| `analysis.py`, `breaks.py` | `grid_inputs` is the one place that gives a `Grid` the reports, the conditions and the insurance tags; the IFRS 17 lists are the union. |
| `kinds.py` | The fields of the three blocks: `insurance`, `bank_tags`, `capital_names`, `debt_lines_hidden`, `valued_on_equity`, `rents_are_revenue`. |
| `reasons.py`, `test_reasons.py` | Both sets of words. |
| `esef/pipeline.py`, `latest.py` | Union of the imports; `latest.py` keeps the newer call. |
| `test_kinds.py`, `test_kind_cli.py`, `test_skill_contract.py`, `test_store.py`, `test_parts_record.py` | Union. |
| `tests/golden/report_baseline.json` | Merged by key (no key changed by both), with the order of the parts of `claude/banks-whole`. |
| `tools/mutations.toml` | Merged row by row, three ways; stale rows re-pointed in place. |

`--kind bank` and `--kind insurer` stay closed (`kinds.NOT_READY`). The schema's version is still written in
one place: the length of `MIGRATIONS`.

## 3. Rows of `tools/mutations.toml`

6723 rows by `tomllib`, by counting `[[mutation]]` and by adding up the rows of each task. None stale. No
row is doubled beyond what one branch already holds.

Rows of `claude/kinds-both` and `claude/insurers` that are not here (65 and 89) are in no other branch nor in
main, and none applies to the joined code: they were removed in main before. Where two branches had re-pointed
one row two ways at the same place, one is kept.

Mutations run on the joined tree: see section 6.

## 4. The whole suite

Run in four parts on 9cf5abe: **17284 passed, 173 skipped, 1 failed**.

- `test_basis_reading_perimeter.py::test_a_report_says_the_merger_under_each_table_it_cuts`: **not a clash of
  the joining**. It fails on `claude/banks-whole` 453a128 alone and passes on 321961e. Task 8 of the banks
  («a bank is priced on its equity») leaves the market table with no line of the merger and the balance sheet
  in two parts; the test still expects `accounts_bs` and `market`. Left red: it is for the banks to decide.
- The 173 skipped include the tests of `tests/golden/pdf`, whose extracts are not in the repository.

## 5. Are the reports of today identical by bytes?

**Yes**, for the frozen companies. `tools/report_baseline.py --dump` on `origin/main` and on the joined tree:

- with main's tool on both: every file the same;
- with the joined tool (it also records figures from the text and dumps `latest`) on both: 951 files, no
  difference.

The delivered PDFs were not compared.

## 6. Mutations

Run for the rows of the joining (`join`) and for the tasks with a row re-pointed by hand (`fin-11`, `cuts`,
`re-4`, `p5-11`, `ins-3`, `sotp-5`). The other rows were not run.

One survives: `cuts`, «a line with no figure is said to change standard» (`calc.py`). It survives on
`claude/banks-whole` 453a128 and on `claude/kinds-both` 4ab0b6a alone too, so it is not from the joining.

## 7. Branches that have moved since

Not joined. A dry run (`git merge-tree`) of each alone against this tree marks these files:

| Branch | Tip | Files with conflicts |
|---|---|---|
| `claude/banks-whole` | b837e84 (+40) | PENDIENTES.md, contract.toml, financial_concepts.toml, kinds.py, pdf/importer.py, report.py, test_printed.py, mutations.toml |
| `claude/insurers` | 78a8158 (+14) | analysis.py, breaks.py, esef/pipeline.py, kinds.py, test_chart_closure.py, test_cuts.py, test_insurer_check.py, test_insurer_underwriting.py, mutations.toml |
| `claude/rental-income` | 1a78c99 (+11) | PENDIENTES.md, contract.toml, financial_concepts.toml, pdf/importer.py, report.py, mutations.toml |

The clashes git does not mark in those commits are not known.

`main` is now 8962038: the rents of a property company (`claude/rental-income`, 1a78c99) and the small Colonial
fixes. To take at the next merge. What was agreed for the pictures is already here: `add_image_measure` calls
`printed._check_not_a_row(pdf, definition, definition_page, [part])`, with the signature main has.
