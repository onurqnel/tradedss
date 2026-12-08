# TradeDSS

Every market close, US stocks checked rule by rule against a written swing setup. TradeDSS reports
which stocks pass each rule of a versioned setup, and why; the trade decision stays with the person.
It is decision support, not investment advice. The site is <https://tradedss.com>.

## In this repository

- **One numeric engine** under `src/swing/calculation/` serves the evening scan, replay and the
  forward measurement. It computes with `Decimal` under one fixed context and with tz-aware UTC
  times, and keeps unknown data explicit. Every number comes from code, never from a language model.
- **Setups are versioned files** in `setups/`, each with a definition hash: `leader_reclaim`
  (sector leaders of the Nasdaq-100), `momentum_breakout`, and `base_reclaim` for the demo.
- **Reproducible runs.** A run records its manifest, data versions and code revision and never
  reads data learned after its `as_of`; `swing replay` runs it again from the raw archive and
  `swing verify` compares the canonical results.
- **A hash-chained track record.** Each evening's signals and their later outcomes go into one
  append-only chain, each entry time-stamped by FreeTSA (RFC 3161); `swing track verify` checks the
  chain and the time stamps.
- **Services.** PostgreSQL through numbered SQL migrations and psycopg, a FastAPI API and a
  React/TypeScript web app. The evening job runs on Vercel, with the database, storage and sign-in
  in Supabase.

## Setup

Needs the Python, uv and Node.js (with npm) that [Toolchain](docs/development.md#toolchain) points
to.

```sh
git clone https://github.com/onurqnel/tradedss.git
cd tradedss
make install
```

## Run

```sh
make app
```

Open <http://127.0.0.1:5173/>

## Licence

Copyright © 2026 Onur Onel. All rights reserved.
