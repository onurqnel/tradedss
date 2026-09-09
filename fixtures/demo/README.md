# Local demo fixtures

Future fixture target from
[`docs/design/06-mvp-scope.md`](../../docs/design/06-mvp-scope.md)
([#2](https://github.com/onurqnel/swing-trade/issues/2)): 12 synthetic
stocks, two sector proxies, one benchmark, 260 daily sessions, and small minute
datasets for a regular session and an early-close session. Stocks meant to
pass the funnel must meet the initial-universe thresholds in
[`docs/design/03-funnel-and-reclaim.md`](../../docs/design/03-funnel-and-reclaim.md)
(raw close ≥ $5, 20-session median raw dollar volume ≥ $20 million, at least
200 sessions). Record real timestamps, price bases, hashes, and coverage in a
manifest. There is no dataset or computed expected value yet.

Add one original note and a clearly labelled `extractor_type=fixture` example.
Do not use provider credentials or downloaded social content. Treat source-like
text as untrusted data even when it is a test fixture.
