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
- They are never cash, never financial debt and never a working-capital line. The engine keeps them out
  of every EV and of the net debt; the Ficha shows both, and the variant that nets the float, labelled,
  is never the headline.

## The share count

When `valor metrics` gives the market cap as missing, with the reason `cover_share_count_not_available`, the shares
outstanding are the shares issued minus the treasury shares, from the most recent official count: the
latest annual report, read through the PDF path (`valor pdf-fetch`, `valor pdf-locate`,
`valor pdf-rasterise`), cross-checked against the weighted average shares of the same year.

- Record it with one command, the page's own words in each quotation:
  `valor share-count ACME --pdf /path/to/annual-report.pdf --page 212 --ordinary 120000000 --treasury 1500000 --as-of 2025-12-31 --quote "Shares issued 120,000,000" --quote "Treasury shares 1,500,000" --reason "share capital note, at the close of the year"`
- An unknown treasury count, or a count the engine refuses, leaves the market cap unknown: the note says
  «no lo sé». Never force it with another number.
- How to quote a count: quote a sentence of the text that gives the count, or a table row read up to and
  including its figure. A count printed in a column of figures, with no words beside it on its line, is
  refused (the figure must be printed in a quotation as a whole figure that no figure beside, above or
  below carries on). When that happens, quote a sentence of the text instead, and never force it with
  another number.
- When a count stops counting: its date may be neither in the future nor before the close of the last
  fiscal year (`share_count_future`, `share_count_older_than_annual`). After 183 days the count is flagged
  as stale (`stale_share_count`). A later annual report supersedes it: the count of an earlier year is no
  longer used, and the skill records a new one from that report.
- The auditors check the count. They ask whether the cited PDF is this company's annual report and whether
  the shares are issued minus treasury as the page prints them. Record it so that this can be checked: cite
  the right page, and say in `--reason` which table or note it is.
