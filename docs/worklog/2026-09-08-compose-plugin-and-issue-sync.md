# 2026-09-08: Compose plugin, issues #7/#8, document and issue sync

## Work

- User decisions: install the `docker compose` plugin as a user-level CLI
  plugin; the Playwright scenarios become an `[MVP P1]` issue; the deferred
  calendar/tzdata work becomes an `[MVP P0]` issue depending on #1 and
  required by #4; edit the #1 body and leave one status comment on #1–#6.
- Compose, step one: `extra/docker-compose` 5.5.1-1 was not installed on Arch
  and `sudo` needed a password, so `.tools/docker-compose-linux-x86_64`
  (v5.5.0, sha256 verified against the recorded checksum) was copied to
  `~/.docker/cli-plugins/docker-compose` (mode 755). `docker compose version`
  then reported `v5.5.0` and the default `make compose-check` passed without
  the `COMPOSE` override.
- Compose, step two: the user ran `sudo pacman -S docker-compose`, which
  installed `docker-compose 5.5.1-1` (`/usr/lib/docker/cli-plugins/` and
  `/usr/bin/docker-compose`). `docker compose version` still reported `v5.5.0`
  because the Docker CLI searches `~/.docker/cli-plugins/` before the system
  directory. The user-level copy and the now-empty `~/.docker/` directories
  were removed (`~/.docker` did not exist before this session). Afterwards
  `docker compose version` reports 5.5.1 and the default `make compose-check`
  exits 0. `.tools/docker-compose-linux-x86_64` stays in place; the `COMPOSE`
  override is no longer needed on this machine.
- Issues opened, P0 first:
  [#7 — Version the session calendar and time-zone data for America/New_York sessions](https://github.com/onurqnel/swing-trade/issues/7)
  and
  [#8 — Restore Playwright browser scenarios under web/tests/](https://github.com/onurqnel/swing-trade/issues/8).
  Both follow the English template of the first six. #7 carries the measured
  blocker (no `tzdata` package, `zoneinfo.TZPATH == ('/usr/share/zoneinfo',)`,
  no `+VERSION`); #8 carries the `make web-test` measurement
  (`Error: No tests found`, exit 2).
- Issue #1 body: `make test` added next to `make check` in the skeleton
  context; the outdated "no pytest dependency, `tests/reference/` contains
  only a README" bullet replaced with the current state (`[project.scripts]`
  still absent); the in-scope pytest bullet struck through with "landed on
  `main` (c2044d8)" and #1's real work (wiring the policy functions into the
  input boundary, DB/migration tests); Definition of done now names
  `make test`. A "Scaffold state as of `main` cde09ba" comment was left on
  #1–#6; the one on #4 names #7 as a new prerequisite. Comment ids:
  `issuecomment-5590848043` (#1), `…8269` (#2), `…8530` (#3), `…9488` (#4),
  `…8849` (#5), `…9152` (#6).
- Document sweep over 16 `.md` files. `swingtrade-system-design.md`: three
  "only `make check`" statements became `make check` and `make test`;
  "no independent numeric tests yet" became "policy contract tests exist, no
  engine/replay behaviour tests"; "pytest infrastructure not implemented"
  narrowed to the `swing` commands. `docs/architecture-decisions.md`: the
  "only `make check`" line in "Not yet implemented" fixed; the
  `decimal-v1`/`utc-v1` sections left unchanged and a new section "Policy code
  state and utc-v1 text grammar (2026-09-08)" added. `devplan.md`: #1 wires
  the landed policy modules; ready-baseline table lists the modules and
  `make test`; #8 links; row 4 prerequisite `#1–#3, #7`; rows 7 and 8.
  `README.md`: intro count, status table, CI sentence in the `make test`
  paragraph, `web-test` paragraph (actually run, #8), Compose plugin note.
  `src/swing/calculation/AGENTS.md`: `numeric.py` and `timebase.py` are the
  single implementation. Statements that remain true (all "`web/tests/`
  missing" sentences, the UV/NPM overrides, the ADR nominal contract
  sentences) were kept; older worklog entries were not edited.
- Open CI runs from earlier entries: `cde09ba`
  <https://github.com/onurqnel/swing-trade/actions/runs/34268195530> `success`;
  `585c991` <https://github.com/onurqnel/swing-trade/actions/runs/34270949964>
  `success`.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `sha256sum ~/.docker/cli-plugins/docker-compose` | 0 | `c57ab918…efafcd4b`, same as `.tools/docker-compose-linux-x86_64.sha256` (before step two) |
| `docker compose version` | 0 | `v5.5.0` after step one, `5.5.1` after step two |
| `make compose-check` (default `docker compose`) | 0 | `config --quiet` passed |
| `make install` | 0 | `Checked 32 packages`; `npm ci` 36 packages |
| `make check` | 0 | Ruff lint + format, strict mypy `Success` on 21 source files, TOML/schema, web static checks |
| `make test` | 0 | `collected 111 items` → `111 passed in 0.06s` |
| `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | no whitespace errors |

## Not done

`web/tests/` scenarios were not written (#8). Calendar/tzdata implementation
was not done (#7). `types.py` input validation stays in #1. The CI run
triggered by the last worklog commit `1b8f99e` has not been recorded yet.
