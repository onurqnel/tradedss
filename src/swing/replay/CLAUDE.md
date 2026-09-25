# Replay constraints

- A replay of the original run uses the recorded data revisions and setup and
  the stored verified extraction output. Do not call the LLM again. It runs on
  the current checkout: its code revision and dependency lock are compared with
  the recorded ones and the match is reported beside the result, never inside
  it.
- Keep the original replay, the historical experiment with a new rule, and the
  research based on newly downloaded historical data separate. Do not present
  the latter two as the original live run.
- Check receipt/readiness times alongside event times against the `as_of`
  value.
- Compare canonical results without new UUIDs or execution timestamps.
- Do not send live notifications or repair source history during replay. If
  stored evidence is missing, report it explicitly.
