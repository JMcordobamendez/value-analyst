# Items carried from Plan 2 into Plan 3 (controller list)

Source ledger: .superpowers/archive/2026-10-21-value-analyst-plan2-metrics/progress.md
(final review: final-review.md, final-rereview.md in the same folder).

1. Derived-figure note into annual metrics (Grid.v pointer, final re-review m3). No number changes;
   annual metric cells built from engine-derived inputs must carry the same derived note/marker that
   interim tables already carry (spec 541-542).
2. LTM basis check for derived lines (final review m1).
3. A dedicated reason when a filing is missing in the middle of a window (today it shows
   "insufficient_history", honest but confusing) (final review m4).
4. Unify the debt/interest guard that is triplicated (final review m6); the three copies agree today.
5. tools/mutate.py records the failure kind (killed by assertion vs error/timeout) (final review m7).
6. Rendering: fcf_yield_ltm and interest coverage must appear in the rendered tables.
7. httpx logger caution: make sure httpx/httpcore logging can never print request URLs carrying the
   Alpha Vantage key (apikey query parameter) or headers carrying the SEC User-Agent.

Fold each into the task that owns the code, or one small cleanup task; do not let them dominate.
