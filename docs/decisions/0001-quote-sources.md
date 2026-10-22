# 0001 — Free quote sources

Date: 2026-10-21 (first run only; the second-day run is pending, see "Open"). Question: which two
free sources give a checked share price per market, and under which terms of use? Spec open
point: «Two free quote sources and their terms».

## Evidence

Probe: `python spikes/quotes_probe.py`, run on two different days
(`spikes/out/quotes-<date>.json`, gitignored). Only the first run exists so far; a copy of its output
(no key was set; it holds prices only) is committed as `docs/decisions/0001-quotes-2026-10-21.json`.

Observed while the plan was written (2026-10-21, no keys):

| Source | Markets | Currency in payload | Timestamp | Notes |
|---|---|---|---|---|
| Yahoo chart (`query1.finance.yahoo.com/v8/finance/chart/<symbol>`) | US, ES, DE, NL, FR, UK (one symbol per market, one day: AAPL, KO, ITX.MC, SAP.DE, ASML.AS, MC.PA, ULVR.L; not coverage evidence) | yes (`GBp` for London: pence) | yes | unofficial; answered with a plain browser User-Agent |
| Nasdaq (`api.nasdaq.com/api/quote/<t>/info`) | US only | **null** (assumed USD) | text, ET | outside market hours `primaryData` is the pre-market trade: the probe uses `secondaryData` (the close). Without that rule Yahoo and Nasdaq differed by 0.65 % for a reason that is not a data error |
| Stooq | – | – | – | answers a JavaScript challenge: unusable |
| Alpha Vantage `GLOBAL_QUOTE` | needs a key (demo key works for `IBM` only) | **not given** | date only | free tier: 25 requests/day (support page, 2026-10-21) |
| Twelve Data `/price` | needs a key; symbol plus `mic_code` (XMAD, XPAR, XAMS, XETR, XLON) | **not given** | **not given** | free "Basic" tier (from /pricing): 8 credits/min, 800/day. `/quote` would add currency and exchange, to be checked with a key |
| ECB `EXR` | FX only | – | – | works without a key; belongs to Plan 2 |

Result of the executor's runs (no keys were set, so only Yahoo and Nasdaq were probed):

| Market | Sources that answered (run 1 / run 2) | Decision (`agreed` / `single_source` / `disagree`) |
|---|---|---|
| US | AAPL, KO: yahoo + nasdaq (2026-10-21) / pending | `agreed` both (339.5 vs 339.50; 93.49 vs 93.49) |
| ES | ITX.MC: yahoo only / pending | `single_source` |
| DE | SAP.DE: yahoo only / pending | `single_source` |
| NL | ASML.AS: yahoo only / pending | `single_source` |
| FR | MC.PA: yahoo only / pending | `single_source` |
| UK | ULVR.L: yahoo only (4852.0 GBp) / pending | `single_source` |

Terms of use, read on 2026-10-21:

| Source | Terms URL | Sentence quoted | Verdict |
|---|---|---|---|
| Yahoo (page footer «Last updated: 4 August 2026», read 2026-10-21) | https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html | «access or collect data, or attempt to access or collect data, from our Services using any automated means, devices, programs, algorithms or methodologies, including but not limited to robots, spiders, scrapers, data mining tools, or data gathering or extraction tools, for any purpose without our express, prior permission.» | **Excluded**: expressly forbids automated access for any purpose without permission |
| Nasdaq (version dated 2026-05-11) | https://www.nasdaq.com/legal | «Not access or use the Service, or any process, whether automated or manual, to capture data or content from the Service ...»; the licence is «solely for your personal, non-commercial use» | **Excluded**: forbids automated capture of data |
| Twelve Data (free Basic; terms dated 2026-01-01) | https://twelvedata.com/pricing (the sentence is on the pricing page, not in /terms) | «Data may be used internally for testing, evaluation, or development purposes only. The data cannot be displayed to users, shared externally, or used in production systems.» | **Excluded** as a production source on the free tier (usable only to test the adapter) |
| Alpha Vantage (free key; terms PDF last modified 2026-08-27, effective for each user on clicking «Get Free API Key») | https://www.alphavantage.co/terms_of_service/ | «... for personal, non-commercial use ...». «Commercial use» is defined as any of: use «beyond investment analysis, research, testing, monitoring, and any other activities that are private and individual in nature»; use «as or on behalf of a corporation, firm, partnership, trust or any other association»; «use or provide information accessed through the Alpha Vantage Platform as part of any type of commercial activity that allows individuals or entities other than User to access information directly or indirectly»; being «employed or ... [having] an active affiliation with a financial planning advisor, insurance company, investment advisor, investment bank, money manager, registered representative, securities broker-dealer» or an owner, partner or associate of one. Support page: «free stock API service ... 25 API requests per day» | **Allowed only for personal, unpublished use by someone with none of those affiliations.** If the Ficha or its quotes are ever shown to others, or Josemi has such an affiliation, the free key does not cover it |

## Decision

Rule applied (it is the rule the engine will use in Plan 2): two sources agree when their prices,
after pence-to-pounds, are within 1 % and their currencies do not contradict; one source alone,
or disagreement, gives `quote: null` with `reason = single_source` / `disagree`. A third source that
disagrees with an agreeing pair does not veto it (the spec asks for two independent sources to
agree) but is listed as `dissent`, and the Ficha says so.

- Sources adopted per market: **none yet in production.** Technically Yahoo + Nasdaq agree for US
  and Yahoo answered for one symbol in each of the six markets on one day (not coverage evidence), but both sets of terms forbid automated access, and the brief
  excludes such sources even when they work. Alpha Vantage with a free key is the only source whose
  terms allow personal automated use; Twelve Data's free tier is test-only. Yahoo and Nasdaq remain
  usable for the spike's measurements only.
- Markets that stay without a checked quote, and why: **all of them** until a second
  permitted source exists. Alpha Vantage alone could give at most a `single_source` quote, and only for
  US, UK (`.LON`) and DE (`.DEX`), subject to a live keyed check that was not done. For ES, FR and NL
  Alpha Vantage documents no symbol, so there is **no permitted source at all** there (`quote: null`).
  A checked quote needs two permitted sources; nothing keyless qualifies (Stooq is blocked, ECB is FX
  only).
- Keys Josemi must obtain: Alpha Vantage free key (`VALOR_ALPHAVANTAGE_KEY`, 25 requests/day;
  covers few symbols per day, so quotes must be cached). A second permitted source is still
  unidentified: candidates to check are a paid Twelve Data tier, or accepting `quote: null`.
  Josemi decides.

## Open

- The second live run on a different day is not done (the spike ran on 2026-10-21 only); the
  evidence file for it must be added by re-running `python spikes/quotes_probe.py` on another day.
- Alpha Vantage was not probed live (no key); what it says about currency is untested (London quotes
  are in pence on Yahoo; Alpha Vantage's unit is unknown). Twelve Data likewise.
- Symbol mapping used by the probe (`SUFFIXES` in `spikes/quotes_probe.py`). Alpha Vantage's
  documentation (checked 2026-10-21) gives `.LON` (London), `.DEX` (XETRA), `.TRT`, `.TRV`, `.BSE`, `.SHH`,
  `.SHZ`; it documents **no suffix for Madrid, Paris or Amsterdam**, so for ES, FR and NL Alpha Vantage
  is not probed (recorded as «no documented symbol mapping»), not guessed. Twelve Data takes the bare
  symbol plus an ISO 10383 `mic_code` (XMAD, XPAR, XAMS, XETR, XLON); a suffix outside that table
  (e.g. `.SW`) has no mapping and is not queried; those MICs are standard, but the
  Twelve Data coverage of each was not verified.
- The terms pages were read through `curl` and text search; Yahoo's via WebFetch. Nasdaq's
  legal page was found by following the site link (the `policy/terms-of-use` URL is a 404).

## Consequences for later plans

- Plan 2: the quote module implements exactly the rule above; the adapters are the parsers of
  `spikes/quotes_probe.py`, moved into `src/valor/` with their tests. Plan 2 is not written until
  Josemi either provides the keys/second source or accepts `quote: null` for these markets.
- The Ficha shows for each quote: price, currency, exchange, sources, date.

## Implementation in Plan 2 (2026-10-21)

- One source only (Alpha Vantage), by Josemi's decision: its close is stored unchecked
  (`single_source`, no price) and becomes the quote only when he types the close he read, for the
  same day and currency, on an independent source (Google Finance, his broker) and it agrees within
  1 % (`confirm_by_hand`). The figure is never echoed back to be copied.
- The price is the close of the last completed session from `TIME_SERIES_DAILY` (no `outputsize` is sent: compact is the documented default),
  not `GLOBAL_QUOTE.price` (which can be intraday); `GLOBAL_QUOTE.previous close` is only the fallback
  if the free key is refused the daily series. Whether the free plan serves the daily series is still
  open: the first real `valor quote` settles it.
- `decide` compares the first two sources that answered; a third is ignored (no `dissent` list yet): it
  arrives with a second adapter in Plan 5.
- `valor quote` sends no `outputsize` on `TIME_SERIES_DAILY` (compact is the documented default). On
  2026-10-22 the public `demo` key refused the request with `outputsize=compact` spelled out, answering
  with the "The **demo** API key is for demo purposes only…" text, and served the same compact series
  without it; so production, the documentation example and the golden fixture are one request. This says
  nothing about the free tier: whether a real free key is served the daily series is still settled only by
  the first live `valor quote` with Josemi's key (if refused as a premium endpoint, the `GLOBAL_QUOTE`
  fallback runs).
- On that fallback the date is inferred (the weekday before the latest trading day): the stored row has
  `date_inferred: true`, and a hand confirmation against it records the fact in `detail.confirmation`
  (`date_inferred`, and `checked_against` says so); it is never presented as a plain same-date comparison.
