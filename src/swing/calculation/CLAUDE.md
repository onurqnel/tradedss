# Calculation constraints

- Keep raw and computed dataclasses nominally separate. Do not add coercion,
  converting constructors, `Any`, or casts to cross this boundary.
- Keep calculation independent of network, database, file system, and implicit
  clock I/O; its one file read is `timebase.py` loading zones from the locked
  `tzdata` package (ADR, issue #7). Pass data, rules, and the information cutoff
  explicitly.
- Use only closed, ready bars and revisions that were available at the cutoff
  time. Preserve the `UNKNOWN` value for missing inputs and attach run/data/setup
  provenance to outputs.
- Keep split, total return, and raw dollar volume price bases separate. Pin
  precision, rounding, and tie-breaking in versioned calculation contracts.
- `numeric.py` (`decimal-v1`) and `timebase.py` (`utc-v1`) are the single
  implementation of these contracts; do not write a second Decimal context or
  time parser, call these instead.
