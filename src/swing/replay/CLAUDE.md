# Replay constraints

- Reuse the `swing.calculation` package; do not implement a second numeric
  engine here.
- A replay of the original run uses the recorded data revisions, setup,
  dependency lock, code revision, and the stored verified extraction output. Do
  not call the LLM again.
- Keep the original replay, the historical experiment with a new rule, and the
  research based on newly downloaded historical data separate. Do not present
  the latter two as the original live run.
- Check receipt/readiness times alongside event times against the `as_of`
  value.
- Compare canonical results without new UUIDs or execution timestamps.
- Do not send live notifications, connect to a broker, or repair source history
  during replay. If stored evidence is missing, report it explicitly.
