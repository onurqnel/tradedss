UV ?= uv
NPM ?= npm
COMPOSE ?= docker compose
API_PORT ?= 8001
WEB_PORT ?= 5173
export UV_CACHE_DIR ?= $(CURDIR)/.cache/uv
export npm_config_cache ?= $(CURDIR)/.cache/npm

# Local database settings for `make test` and `make db-upgrade`: the ignored .env, when it
# exists, is read by make and only these five names are exported into the recipes. Python
# reads the process environment and never a file. Keep the values free of $, # and quotes;
# exporting them in the shell instead (`set -a; . ./.env; set +a`) is equivalent.
-include .env
export POSTGRES_HOST POSTGRES_PORT POSTGRES_DB POSTGRES_USER POSTGRES_PASSWORD

.PHONY: install python-install web-install check test db-upgrade lint typecheck config-check compose-check dev api-dev web-dev web-check web-build web-test

install: python-install web-install

python-install:
	$(UV) sync --frozen

web-install:
	$(NPM) --prefix web ci --no-audit --no-fund

check: lint typecheck config-check web-check

# Runtime reference tests, deliberately separate from the static `check` gate.
# pytest exits 5 when it collects nothing, so an empty test tree fails this target.
test:
	$(UV) run --frozen --offline pytest

# Applies pending numbered migrations from migrations/ to the database named by POSTGRES_*.
# Nothing else runs migrations: not an import, not Compose, not the API.
db-upgrade:
	$(UV) run --frozen --offline swing db upgrade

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

web-check:
	$(NPM) --prefix web run check

web-build:
	$(NPM) --prefix web run build

web-test:
	$(NPM) --prefix web test
