# Calculation constraints

- Add no converting constructor or conversion function between the raw and
  computed dataclasses ([Type boundary](../../../docs/current-decisions.md#type-boundary)).
- Keep calculation independent of network, database, file system, and implicit
  clock I/O; its one file read is `timebase.py` loading zones from the locked
  `tzdata` package ([Calendar and zones](../../../docs/current-decisions.md#stage-6-sessions-and-calendar)).
  Pass data, rules, and the information cutoff explicitly.
- Use only closed, ready bars and revisions that were available at the cutoff
  time. Preserve the `UNKNOWN` value for missing inputs and attach run/data/setup
  provenance to outputs.
- Keep split, total return, and raw dollar volume price bases separate. Pin
  precision, rounding, and tie-breaking in versioned calculation contracts.
