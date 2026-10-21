# 0001 — Free quote sources

Date: 2026-10-21 (first run only; the second-day run is pending, see "Open"). Question: which two
free sources give a checked share price per market, and under which terms of use? Spec open
point: «Two free quote sources and their terms».

## Evidence

Probe: `python spikes/quotes_probe.py`, run on two different days
(`spikes/out/quotes-<date>.json`). Only `quotes-2026-10-21.json` exists so far.

Observed while the plan was written (2026-10-21, no keys):

| Source | Markets | Currency in payload | Timestamp | Notes |
|---|---|---|---|---|
| Yahoo chart (`query1.finance.yahoo.com/v8/finance/chart/<symbol>`) | US, ES, DE, NL, FR, UK | yes (`GBp` for London: pence) | yes | unofficial; answered with a plain browser User-Agent |
| Nasdaq (`api.nasdaq.com/api/quote/<t>/info`) | US only | **null** (assumed USD) | text, ET | outside market hours `primaryData` is the pre-market trade: the probe uses `secondaryData` (the close). Without that rule Yahoo and Nasdaq differed by 0.65 % for a reason that is not a data error |
| Stooq | – | – | – | answers a JavaScript challenge: unusable |
| Alpha Vantage `GLOBAL_QUOTE` | needs a key (demo key works for `IBM` only) | **not given** | date only | free tier: 25 requests/day (support page, 2026-10-21) |
| Twelve Data `/price` | needs a key | **not given** | **not given** | free "Basic" tier: 8 credits/min, 800/day, "internal ... testing, evaluation, or development purposes only ... cannot be displayed to users ... or used in production systems" |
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
| Yahoo | https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html | «access or collect data, or attempt to access or collect data, from our Services using any automated means, devices, programs, algorithms or methodologies, including but not limited to robots, spiders, scrapers, data mining tools, or data gathering or extraction tools, for any purpose without our express, prior permission.» | **Excluded**: expressly forbids automated access for any purpose without permission |
| Nasdaq | https://www.nasdaq.com/legal | «Not access or use the Service, or any process, whether automated or manual, to capture data or content from the Service ...»; the licence is «solely for your personal, non-commercial use» | **Excluded**: forbids automated capture of data |
| Twelve Data (free Basic) | https://twelvedata.com/terms and /pricing | «Data may be used internally for testing, evaluation, or development purposes only. The data cannot be displayed to users, shared externally, or used in production systems.» | **Excluded** as a production source on the free tier (usable only to test the adapter) |
| Alpha Vantage (free key) | https://www.alphavantage.co/terms_of_service/ | «... for personal, non-commercial use ...»; support page: «free stock API service ... 25 API requests per day» | **Allowed** for personal use (an official, keyed API) |

## Decision

Rule applied (it is the rule the engine will use in Plan 2): two sources agree when their prices,
after pence-to-pounds, are within 1 % and their currencies do not contradict; one source alone,
or disagreement, gives `quote: null` with `reason = single_source` / `disagree`. A third source that
disagrees with an agreeing pair does not veto it (the spec asks for two independent sources to
agree) but is listed as `dissent`, and the Ficha says so.

- Sources adopted per market: **none yet in production.** Technically Yahoo + Nasdaq agree for US
  and Yahoo answers all six markets, but both sets of terms forbid automated access, and the brief
  excludes such sources even when they work. Alpha Vantage with a free key is the only source whose
  terms allow personal automated use; Twelve Data's free tier is test-only. Yahoo and Nasdaq remain
  usable for the spike's measurements only.
- Markets that stay without a checked quote, and why: **all of them** until a second
  permitted source exists. With Alpha Vantage alone every market is `single_source`. US, ES, DE, NL,
  FR and UK all need two permitted sources; nothing keyless qualifies (Stooq is blocked, ECB is FX
  only).
- Keys Josemi must obtain: Alpha Vantage free key (`VALOR_ALPHAVANTAGE_KEY`, 25 requests/day;
  covers few symbols per day, so quotes must be cached). A second permitted source is still
  unidentified: candidates to check are a paid Twelve Data tier, or accepting `quote: null`.
  Josemi decides.

## Open

- The second live run on a different day is not done (the spike ran on 2026-10-21 only); the
  evidence file for it must be added by re-running `python spikes/quotes_probe.py` on another day.
- Alpha Vantage was not probed live (no key); whether it supports `.MC`/`.DE`/`.AS`/`.PA`/`.L` symbols
  and what it says about currency is untested. Twelve Data likewise.
- The terms pages were read through `curl` and text search; Yahoo's via WebFetch. Nasdaq's
  legal page was found by following the site link (the `policy/terms-of-use` URL is a 404).

## Consequences for later plans

- Plan 2: the quote module implements exactly the rule above; the adapters are the parsers of
  `spikes/quotes_probe.py`, moved into `src/valor/` with their tests. Plan 2 is not written until
  Josemi either provides the keys/second source or accepts `quote: null` for these markets.
- The Ficha shows for each quote: price, currency, exchange, sources, date.
