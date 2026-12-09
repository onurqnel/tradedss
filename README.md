# TradeDSS

Every market close, US stocks checked rule by rule against a written swing setup. TradeDSS reports
which stocks pass each rule of a versioned setup, and why; the trade decision stays with the person.
It is decision support, not investment advice. The site is <https://tradedss.com>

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
