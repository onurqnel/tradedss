# uv from PATH, else the bootstrap copy of docs/development.md; UV=… on the command line still wins.
UV ?= $(if $(shell command -v uv 2>/dev/null),uv,.tools/bootstrap/bin/uv)
NPM ?= npm
COMPOSE ?= docker compose
API_PORT ?= 8001
WEB_PORT ?= 5173
export UV_CACHE_DIR ?= $(CURDIR)/.cache/uv
export npm_config_cache ?= $(CURDIR)/.cache/npm

# Local database settings: the ignored .env, when it exists, is sourced by the shell of the
# `test`, `db-upgrade`, `demo` and `evening` recipes only (`LOAD_ENV` below), never by make
# itself, so no other target sees POSTGRES_* and `compose-check` validates the checked-in example.
# The file is a POSIX shell fragment (quote a value with spaces or `$`; a line the shell cannot
# run stops the recipe, so a malformed file is loud, never a silent skip); every name in it is
# exported into those four recipes, and a value in .env wins over one exported in the calling
# shell.
# Python reads the process environment and never a file.
LOAD_ENV = if [ -f .env ]; then set -ae; . ./.env; set +ae; fi

.PHONY: install python-install web-install check test db-upgrade demo evening evenings report-preview lint typecheck config-check compose-check dev app api-dev web-dev web-check web-build web-test

install: python-install web-install

python-install:
	$(UV) sync --frozen

web-install:
	$(NPM) --prefix web ci --no-audit --no-fund

check: lint typecheck config-check web-check

# Runtime reference tests, deliberately separate from the static `check` gate.
# pytest exits 5 when it collects nothing, so an empty test tree fails this target.
test:
	$(LOAD_ENV); $(UV) run --frozen --offline pytest

# Applies pending numbered migrations from migrations/ to the database named by POSTGRES_*.
# Nothing else runs migrations: not an import, not Compose, not the API.
db-upgrade:
	$(LOAD_ENV); $(UV) run --frozen --offline swing db upgrade

# The demo of issue #5 with the literal command of its first acceptance criterion: .env is
# sourced in this recipe's shell like test and db-upgrade, and the raw archive root is passed
# explicitly so `swing replay --raw-dir` can name the same one. Replay and verify need no
# database and run as plain `uv run --frozen --offline swing ...` commands.
demo:
	$(LOAD_ENV); $(UV) run --frozen --offline swing demo --manifest fixtures/demo/manifest.json --output artifacts/demo --raw-dir "$${SWING_RAW_DIR:-.local/raw}"

# The evening scan (#56): the demo of `leader_reclaim` on a fetch, its set written to
# owner-evening/<fetch instant>, the root the API lists; a fetch's directory is named by its
# dataset_version, the fetch instant. EVENING names the fetch's manifest.json, by default the
# newest under FETCH_ROOT. A re-run on the same fetch replaces its set; the database keeps every
# run. `evenings` makes every fetch's evening again, oldest first, after a format change (owner
# decision H5): it goes on past a failed one and fails at the end, make then exiting 2.
FETCH_ROOT ?= .local/alpaca
FETCHES = $(sort $(wildcard $(FETCH_ROOT)/*/manifest.json))
EVENING ?= $(lastword $(FETCHES))
NO_FETCH = no fetch under $(FETCH_ROOT): run the fetch first, or set FETCH_ROOT
evening:
	$(if $(EVENING),,$(error $(NO_FETCH)))
	$(LOAD_ENV); $(UV) run --frozen --offline swing demo --setup setups/leader_reclaim_v1.json --manifest $(EVENING) --output "$${SWING_ARTIFACT_DIR:-artifacts}/owner-evening/$(notdir $(patsubst %/,%,$(dir $(EVENING))))" --raw-dir "$${SWING_RAW_DIR:-.local/raw}"

evenings:
	$(if $(FETCHES),,$(error $(NO_FETCH)))
	@failed=0; for evening in $(FETCHES); do $(MAKE) evening EVENING=$$evening || failed=1; done; exit $$failed

# Serves one complete generated artifact set on 127.0.0.1 only, else the placeholder, which
# proves nothing. Never the repository root or .env: see src/swing/reporting/preview.py.
REPORT_DIR ?= artifacts/demo
REPORT_PORT ?= 8000
report-preview:
	$(UV) run --frozen --offline python -m swing.reporting.preview --directory $(REPORT_DIR) --port $(REPORT_PORT)

lint:
	$(UV) run --frozen --offline ruff check .
	$(UV) run --frozen --offline ruff format --check .

typecheck:
	$(UV) run --frozen --offline mypy

config-check:
	$(UV) run --frozen --offline python scripts/check_scaffold.py

# Validation only: this value is deliberately not a usable application secret.
# The checked-in example is used so local credentials are not printed or required.
compose-check:
	POSTGRES_PASSWORD=scaffold-validation-only $(COMPOSE) --env-file .env.example config --quiet

# Serve only the placeholder directory, never the repository root or .env files.
dev:
	$(UV) run --frozen --offline python -m http.server 8000 --bind 127.0.0.1 --directory src/swing/reporting/static

api-dev:
	$(UV) run --frozen --offline uvicorn swing.api.app:create_app --factory --host 127.0.0.1 --port $(API_PORT) --reload --reload-dir src/swing/api

web-dev:
	SWING_API_PROXY_TARGET=http://127.0.0.1:$(API_PORT) $(NPM) --prefix web run dev -- --port $(WEB_PORT)

# Both dev servers in one terminal, side by side under `-j2`; Ctrl-C stops both.
app:
	$(MAKE) -j2 api-dev web-dev

web-check:
	$(NPM) --prefix web run check

web-build:
	$(NPM) --prefix web run build

web-test:
	$(NPM) --prefix web test
