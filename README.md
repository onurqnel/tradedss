# swing-trade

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

Open <http://127.0.0.1:5173/>; Ctrl-C stops the web app and the API.

The page shows the evening scans under `artifacts/owner-evening/` and says so
when there are none. The database, the data fetch, the evening scan and other
ports are in [docs/development.md](docs/development.md).
