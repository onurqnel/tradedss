# Database migrations

Use PostgreSQL 17 and an explicit psycopg migration runner with numbered,
reviewed SQL files such as `0001_core.sql`. The runner and the first migration
belong to the first MVP implementation issue; an empty migration is not
presented as applied.

Start with instruments, sessions, raw objects, immutable bar revisions, setup
versions, dataset/run manifests, and result/event provenance. Add the other
tables from the data model (section 2 of `swingtrade-system-design.md`) only when the
related MVP work requires them.

Record applied version/checksum pairs, reject a previously applied migration if
it changes, and use transactions where supported. Avoid running migrations
automatically at import time or database startup. `compose.yaml` does not
create any application tables.

The FastAPI service in the presentation skeleton does not yet connect to
PostgreSQL or run migrations. A successful `/api/health` response does not show
that this directory or the database is ready. Local setup commands are in the
[main README](../README.md).
