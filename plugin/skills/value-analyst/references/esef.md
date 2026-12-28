# ESEF and PDF-only companies: client funds and the share count

What the spec says, in general. Nothing here is about one company: a company's own facts come from its
filings, with their citations.

## A company stored before

A company stored before the mapping 2026.13 is not read by `valor report-tables`, nor by any other report
command: it answers `stale_data`, and its message says what to run. With an ESEF report stored, run
`valor fetch` on it once more (and `valor pdf-recheck` where it has PDF years). A company known only by its PDF
reports is never fetched: run `valor pdf-recheck` on it.

## Client funds

Restricted cash and client funds (prepaid vouchers, payroll funds, payment balances held for clients) are
never cash or highly liquid investments, and the matching liabilities are never financial debt.

- Map the obligation to clients to `client_funds_obligations` and the restricted cash or investments that
  back it to `client_funds_assets`, by override. Quote in `--reason` the extension's own label and
  definition, from `valor gaps` (`unmapped_extensions`, each with its label and definition):
  `valor override ACME acme:ClientFundsPayable client_funds_obligations --from 2023-12-31 --to 2025-12-31 --reason "label: Client funds payable; definition: amounts owed to clients for prepaid balances"`
- They are never cash and never financial debt. The engine keeps them out of every EV and of the net
  debt; the balance sheet shows both lines, and the variant that nets the float is computed apart (the
  solidity part of `valor metrics`) and is never the headline.
- On its own, the engine does not separate cash tied to the float but unrestricted. When the company states how
  much of its cash is its own, record it (the section «Own cash» below); when it only says how much is tied
  to the float, the note quotes that split beside the net cash.
- A company with only a PDF report has no concept to map: its printed label gets a label override, which
  takes effect with `valor pdf-recheck`, as `references/pdf.md` says.
- The paragraph on leverage and EV quotes, when the report gives them, the income from the clients' money,
  the gross borrowing cost and the income from its own cash, each quoted verbatim in «...» with its citation,
  never recomputed, added or divided.

## Own cash

A company that holds client funds sometimes states, in a published annual report, how much of its cash is
its own and how much it holds for its clients. The engine subtracts all the cash and liquid lines from the
debt («toda la caja»); with own cash recorded, the tables show both bases, and the first page and the prose
of the summary use own cash. In detail: once one is recorded, the net-debt table shows both for the recorded
year, and the enterprise value and the yields show both only when the recorded year is the latest, each with
its basis in its label. The first page changes only for the latest year's figure.

- Record it from the annual report only: one figure, that of the latest fiscal year (an earlier year only
  when the note argues from it), with one command. The page's own words go in each quotation (one to three, each of at least three words, not only
  numbers) and the digits are typed without marks of thousands:
  `valor own-cash ACME --fiscal-year 2025 --amount 310 --scale millions --pdf /path/to/annual-report.pdf --page 4 --quote "Own cash excluding cash held for clients 310" --reason "note on cash and cash equivalents: the company states its own cash apart from the cash held for its clients" --url "https://example.com/annual-report.pdf" --published 2026-01-31`
  When the PDF came from the web, always pass `--url` and `--published`, as for a share count.
  If the PDF states no date of publication, give `--url` without `--published`, never a guessed date:
  the text is stored all the same.
- `--amount` is in the scale you give (310 with `--scale millions` is 310 million): digits and at most one
  decimal point, without marks of thousands. A page that prints «31,400» is typed 31400, because a figure that
  reads two ways is refused (the same figure as a part of a printed measure is `31400@42`). A figure the page
  splits with a plain space cannot be quoted as it stands: quote a sentence of the text that writes it whole.
  The engine refuses a quotation that is not on the page (`own_cash_quote_not_on_page`) and an amount that no
  quotation prints (`own_cash_amount_not_quoted`).
- How to quote it is as for a share count: a sentence of the text, or a table row read up to and including
  its figure; never a column of figures whose labels are on other lines.
- It is your judgement, not an engine figure: the tables mark it with a J and the note says so wherever it
  uses it. Every own cash is a mandatory question of the interrogation.
- To take one back: `valor own-cash ACME remove 3` (the id the recording printed). It needs no fetch
  of the data; the next `valor report-tables` no longer uses it.
- The auditors check it. They ask whether the cited PDF is this company's annual report and whether the
  page prints that amount as the company's own cash, apart from what it holds for its clients. Cite the
  right page, and when you run `valor own-cash`, say in its `--reason` which table or note it is.
- When the annual report does not state it, record nothing and invent nothing: say so in «Lo que no sé»
  and warn in the summary that the single basis overstates the cash.

## The share count

When `valor metrics` shows `market.shares` missing with the reason `cover_share_count_not_available`, the
shares outstanding are the shares issued minus the treasury shares, from the most recent official count:
the latest annual report, read through the PDF path (`valor pdf-fetch`, `valor pdf-locate`,
`valor pdf-rasterise`), cross-checked against the weighted average shares of the same year.

A property company tags neither that average nor a basic EPS as a rule, and its count is then checked against
the `diluted_shares` of the year: record `diluted_shares` with `valor printed-measure` first, and `valor
share-count` after it (`references/printed-measures.md`).

- Record it with one command, the page's own words in each quotation (each of at least three words, not
  only numbers):
  `valor share-count ACME --pdf /path/to/annual-report.pdf --page 4 --ordinary 120000000 --treasury 1500000 --as-of 2025-12-31 --quote "Ordinary shares issued and fully paid 120,000,000" --quote "Treasury shares held by the company 1,500,000" --reason "share capital note, at the close of the year" --url "https://example.com/annual-report.pdf" --published 2026-01-31`
  Treasury shares printed on another page than the issued ones: add `--treasury-page <N>` to that command and
  quote each figure from its own page.
  When the PDF came from the web, always pass its address (`--url`, the address it was downloaded from) and the
  date it was published (`--published`): the engine then stores the report with them and its text (the
  sources table shows the address, the date and «oficial»); without them no document is stored: the count
  keeps the path of the PDF it was given, and that file must stay where it is until the interrogation is over.
- A report that states its shares in thousands or millions: type `--ordinary` and `--treasury` as it prints
  them, without separators of thousands, and add `--scale thousands` or `--scale millions` (`units` when you
  give none). A page that says «in thousands» and prints «3,021,543» takes `--ordinary 3021543 --scale
  thousands`, never `3021543000`. With a scale a figure may have a decimal point (`141.3`). The engine never
  guesses the scale: read it on the page. When the report states the treasury shares in another (the shares
  in millions, the treasury shares in units), give it with `--treasury-scale`; without it they take that of
  `--scale`. A refusal may say which scale would agree with the accounts; check it
  on the page before you give it. The record keeps the scale and the printed figures, and the count of the
  cover of a filing of the same date, when there is one, must agree within the rounding of the scale
  (`share_count_cover_mismatch`).
- An unknown treasury count, or a count the engine refuses, leaves the market cap unknown: the note says
  «no lo sé».
- How to quote a count: quote a sentence of the text that gives the count, or a table row read up to and
  including its figure; never read a count off a column of figures whose labels are on other lines. The
  engine refuses a figure that a figure beside, above or below it could carry on into another number
  (a column of figures often has such neighbours). When that happens, quote a sentence of the text
  instead, and never force it with another number.
- When a count stops counting: its date may be neither in the future nor before the close of the last
  fiscal year (`share_count_future`, `share_count_older_than_annual`). More than 183 days between the date
  of the count and the date of the price flags it as stale (`stale_share_count`), and a stale count no
  longer lifts the guard on the per-share figures. A later annual report supersedes it: the shares of
  the market block then say `official_count_older_than_annual`, the old count is no longer used, and the skill removes it
  with `valor share-count remove <id>` and records a new one from that report.
- The auditors check the count. They ask whether the cited PDF is this company's annual report and whether
  the shares are issued minus treasury as the page prints them. Record it so that this can be checked: cite
  the right page, and say in `--reason` which table or note it is.
