# ESEF and PDF-only companies: client funds and the share count

What the spec says, in general. Nothing here is about one company: a company's own facts come from its
filings, with their citations.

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
- The engine does not separate cash tied to the float but unrestricted. When the company publishes how much of
  its cash is tied to the float, the note quotes that split beside the net cash.
- A company with only a PDF report has no concept to map: its printed label gets a label override, which
  takes effect with `valor pdf-recheck`, as `references/pdf.md` says.

## The share count

When `valor metrics` shows `market.shares` missing with the reason `cover_share_count_not_available`, the
shares outstanding are the shares issued minus the treasury shares, from the most recent official count:
the latest annual report, read through the PDF path (`valor pdf-fetch`, `valor pdf-locate`,
`valor pdf-rasterise`), cross-checked against the weighted average shares of the same year.

- Record it with one command, the page's own words in each quotation (each of at least three words, not
  only numbers):
  `valor share-count ACME --pdf /path/to/annual-report.pdf --page 4 --ordinary 120000000 --treasury 1500000 --as-of 2025-12-31 --quote "Ordinary shares issued and fully paid 120,000,000" --quote "Treasury shares held by the company 1,500,000" --reason "share capital note, at the close of the year" --url "https://example.com/annual-report.pdf" --published 2026-01-31`
  When the PDF came from the web, always pass its address (`--url`, the address it was downloaded from) and the
  date it was published (`--published`): the engine then stores the report with them and its text (the
  sources table shows the address, the date and «oficial»); without them no document is stored: the count
  keeps the path of the PDF it was given, and that file must stay where it is until the interrogation is over.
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
