# Calculation constraints

- Implement this engine in Python. Live evaluation and replay use this package.
- Numeric results come from deterministic code running on verified market data.
  LLM raw claims do not replace computed features or market bars.
- Keep raw and computed dataclasses nominally separate. Do not add coercion,
  converting constructors, `Any`, or casts to cross this boundary.
- Keep calculation independent of network, database, file system, and implicit
  clock I/O. Pass data, rules, and the information cutoff explicitly.
- Use only closed, ready bars and revisions that were available at the cutoff
  time. Preserve the `UNKNOWN` value for missing inputs and attach run/data/setup
  provenance to outputs.
- Keep split, total return, and raw dollar volume price bases separate. Pin
  precision, rounding, and tie-breaking in versioned calculation contracts.
- `numeric.py` (`decimal-v1`) and `timebase.py` (`utc-v1`) are the single
  implementation of these contracts; do not write a second Decimal context or
  time parser, call these instead.
- Store future rules in versioned setup files, not in prompts or in this file.
