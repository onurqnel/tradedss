# swing-trade

## Setup

Needs Python 3.14, uv 0.12.10 and Node.js 20.19+ or 22.12+ with npm.

```sh
git clone https://github.com/onurqnel/swing-trade.git
cd swing-trade
make install
```

## Run

```sh
make app
```

Open <http://127.0.0.1:5173/> (the API is on <http://127.0.0.1:8001>). Ctrl-C
stops both. If a port is taken: `make API_PORT=8002 WEB_PORT=5174 app`.

The page shows the evening scans under `artifacts/owner-evening/` and says so
when there are none. The database, the data fetch and the evening scan are in
[docs/development.md](docs/development.md).
