# swing-trade

A nightly scanner for US swing trades. After the close it walks a universe of
liquid stocks through six fixed stages, hands back a ranked watchlist of at most
twenty names, and freezes an exact trigger price for each one. During the next
session it watches those triggers and tells you when one was actually taken.
Today it runs on demand over a synthetic dataset or the owner's evening fetch of
real daily data, with no live feed, schedule or notification; what works is
under [Where it stands](#where-it-stands).

It places no orders, connects to no broker and decides no trade. It produces
evidence with its sources attached; the person reads it and decides.

## A day with it

**After the close.** The scan runs on closed daily bars only and publishes a
*candidate snapshot*: the ranked watchlist, each row carrying the pivot it has
to clear, the level that invalidates it, and an expiry at the end of the next
session. An empty watchlist is a normal answer, not an error.

**The next session.** The scanner watches closed 30-minute bars of exactly those
frozen setups. The signal is not the first breakout: the stock has to clear the
pivot, fall back below it, and then *reclaim* it. Each setup produces at most
one event. An open bar, a missing bar, an unresolved stock split or a reached
expiry produce an explicit non-signal with a reason code, never a guessed
trigger, and missing data is reported as unknown rather than as zero.

**Afterwards.** Every row says where its numbers came from: which data revision,
which rule version, which code commit, which run. Re-run that day from the
archived inputs and you get the same answer byte for byte, or an explicit
"cannot reproduce" — today's data is never quietly substituted for that day's.

## The funnel

| Stage | Question | The test |
|---|---|---|
| Universe | Worth looking at? | close ≥ $5, 20-session median dollar volume ≥ $20m, ≥ 200 sessions of history |
| 1. Sector | Which sectors lead, with breadth? | top three sectors by 20-session return over the benchmark; ≥ 55% of members above their SMA50 |
| 2. Leader | Who leads inside them? | top 20% by 60-session return over the sector, and close > SMA50 > SMA200 |
| 3. Consolidation | Resting in a tight base? | 20-session range ≤ 12% of price, ATR5/ATR20 ≤ 0.75, volume5/volume20 ≤ 0.8 |
| 4. Accumulation | More buying than selling? | up-day dollar volume ≥ 55% of up-and-down-day dollar volume over 20 sessions |
| 5. Setup | Freeze tomorrow's trigger | close within 3% of the base high; pivot = 20-session high, invalidation = 20-session low, band = 0.1 × ATR20 |
| 6. Reclaim | Was it taken? | on closed 30-minute bars: above → lost → reclaimed = one event |

Stage 1 measures relative strength and breadth, not money flow, and stage 4 is a
price-and-volume proxy, not proof of institutional buying; the reports are held
to the same wording. The exact definitions — price bases, rounding, where the
inequalities are strict — are in
[`docs/design/03-funnel-and-reclaim.md`](docs/design/03-funnel-and-reclaim.md).

## The numbers live in a file

Every threshold above comes from a versioned, hashed rule file —
[`setups/base_reclaim_v1.json`](setups/base_reclaim_v1.json), whose format is
described in [`setups/README.md`](setups/README.md) — never from code and never
from a prompt. Change one number and the hash changes, which makes it a new setup
version, which keeps every past run explainable by the rules it actually ran
under.

That file is an **unreviewed hypothesis** (`status: hypothesis`,
`approved_by: null`). The thresholds are a starting point for calibration, not
verified trading rules, and nothing here is investment advice.

## Where it stands

Working today:

- the nightly scan — universe, stages 1–5, ranking, and a frozen setup per
  surviving row;
- the next session's reclaim on closed 30-minute bars, with one event per setup
  under a stable idempotency key; a session's data counts as complete at its
  calendar close plus a 60-second completion wait: from then on data learned
  later changes nothing, and every outcome but UNKNOWN is final;
- sessions from a versioned NYSE calendar (`calendars/nyse-v1.json`, 2025-08-15
  to 2028-12-31) with New York time read from the locked `tzdata` package; every
  run records both versions, and a replay whose recorded calendar or tzdata
  release is unavailable is `non_reproducible`;
- `swing demo`: load the synthetic dataset into PostgreSQL with the raw bytes
  kept under their own hash, run the scan and the reclaim, store the run with
  its evaluations and events, and write a static HTML and JSON report in which
  every row names its data, rule, code and run;
- `swing replay` and `swing verify`: re-run a recorded run from the archive,
  without the database, and compare the two results path by path — reporting
  `reproduced`, `diverged`, `unverified`, `incompatible` or `non_reproducible`
  rather than a claimed success;
- a reference test suite whose expected values are computed by hand rather than
  by the code under test, run in CI on every push and pull request; CI has no
  database, so the PostgreSQL tests, the demo, replay and verify walkthrough
  among them, are skipped there
  ([what a passing run does not prove](docs/development.md#what-a-passing-run-does-not-prove)).

Not built yet: the phases
[after the core MVP](docs/design/06-mvp-scope.md#after-the-core-mvp); deferred
and out-of-scope work is listed under
[Deferred](docs/current-decisions.md#deferred) in the current decisions.

No module calls an LLM. The one provider call is the owner's own evening fetch,
`scripts/fetch_alpaca.py`: Alpaca's daily bars, splits and dividends and Cboe's
VIX file, written as a dataset the scan loads unchanged
([Fetching real data](docs/development.md#fetching-real-data)). Every other
dataset is synthetic, generated by `scripts/generate_demo_fixtures.py` and
`scripts/generate_leader_reclaim_fixtures.py`, and the web app shows a health
check and no market data.

## Try it locally

```sh
make install
make check
make test
```

PostgreSQL in Compose, the demo walkthrough (`make demo`, `swing replay`,
`swing verify`, `make report-preview`) and the API and web app are in
[docs/development.md](docs/development.md).

## Layout

Target flow: Python computes → PostgreSQL stores → FastAPI serves →
React displays.

```
src/swing/calculation/      the engine: contracts, features, funnel, reclaim, results
src/swing/ingestion/        file input adapters and the owner-run fetch; outside text is data
src/swing/replay/           re-run a recorded run and compare the two documents
src/swing/reporting/        JSON and HTML reports, artifact sets, the loopback preview
src/swing/runs.py           the demo, replay and verify commands: orchestration only
src/swing/infrastructure/   PostgreSQL, migrations, run storage, the raw archive,
                            setup and calendar loading, provenance
src/swing/api/, web/        display only: a health check today, stored results once wired
setups/, calendars/         the versioned rule file and session calendar
schemas/                    the JSON schemas of the manifest, claim, setup and calendar
fixtures/demo/              the synthetic dataset with its manifest
migrations/, tests/         SQL migrations; reference tests with hand-computed values
docs/                       design set, current decisions, worklog
```

## Reading further

- [docs/design/](docs/design/README.md) — what the system is meant to be
- [docs/current-decisions.md](docs/current-decisions.md) — the record of the
  decisions in force, by area; the frozen ADR, the older worklog entries and the
  reviews are in [the archive](https://github.com/onurqnel/swing-trade/tree/docs-archive-2026-10/docs)
  (tag `docs-archive-2026-10`)
- [docs/worklog.md](docs/worklog.md) — what was actually run, one entry per
  session
- [CLAUDE.md](CLAUDE.md) — the working rules for contributors and agents
