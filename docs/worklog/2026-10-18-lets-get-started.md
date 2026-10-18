# 2026-10-18: "Let's get started" rises and sinks on the page below the hero

## Work

- **Owner rounds.** "Let's get started" on the page below, animated like "Every evening, every
  stock through the setup's gates.", then removed by the same animation two seconds later; asked
  during the work: on the guide line as the hero's title is, a hold of 3.5 s, not 2, the first word
  0.5 s later; then the sink 0.5 s earlier (hold 3 s) and the text a little higher.
- **Peer.** swing-trade-79 was rewriting the landing as a chat in this checkout
  (`web/tests/landing.spec.ts` changed after this session started). The owner chose: add it now
  and tell the peer the chat must rise in when the text is gone, all in sync.
  `SendMessage`s gave it the timing contract and each later change; `landing.spec.ts` was left to it.
- **`web/src/landing.tsx`.** `Words` takes an optional `hold`: each word rises as before, then
  sinks back last word first, `hold` ms after the last has risen. `PageBelow` mounts the text
  when `useSeen` fires (start 1000, step 150, hold 3000), 24 px above the middle line
  (`top-1/2 -translate-y-full pb-6`), hidden under reduced motion. `startedGone` (6200, on the
  text as `data-gone`) is when all of it is gone, for the chat to start from.
- **`web/src/styles.css`.** `--animate-word-appear-sink`: `word-appear` forwards with `both`,
  then backwards with `forwards` only, so the second leaves the word hidden before the first runs.
- **Measured** (Chromium via the web's Playwright, a scratch Vite on 15199, the page scrolled
  into view): the words' opacity was 0 at 0.9 s, rising at 1.1 s, 1 from 2.2 s to 4.9 s,
  0.78/0.55/0.16 at 5.9 s (last word first), 0 at 6.5 s; delays `1s, 5.4s` … `1.3s, 5.1s`;
  `display: none` under reduced motion. Screenshots showed the text just above the middle line.
- **Background.** On the owner's "the whole background stays as it is": a growing conversation
  made the page taller (document height 1600 → 1888 after three questions, scrollY 0 → 1088), so
  the guide lines, percentages of the page, moved. The fix (page one screen tall, the conversation
  scrolling inside the chat) is in `chat.tsx`, so it went to swing-trade-79.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `node probe.mjs` (scratch, the timings above) | 0 | as measured |
| `make web-check` (before the peer's `chat.tsx`) | 0 | tsc, oxlint, Prettier clean |
| `make web-check` (final tree) | 2 | oxlint `prefer-tag-over-role` on the peer's `chat.tsx:210`; passed to it |
| `make web-build` (before the 3 s hold and the raised text) | 0 | built |
| `npm --prefix web test -- evenings.spec.ts font.spec.ts rules.spec.ts` (before the move onto the line, the 3.5 s hold and the 1 s start) | 0 | 52 passed |
| `git diff --check` | 0 | no output |

## Not done

- **A test for the text**: `landing.spec.ts` is mid-rewrite by swing-trade-79; the timing was
  measured in a browser instead, and the peer was asked to check the chat's delay against
  `data-gone`.
- **`make web-test` in full**: the peer's in-progress `landing.spec.ts` targets a chat that does
  not exist yet.
- **`make check`, `make test`, `uv lock --check --offline`**: no Python or lock change; not run.
- **Commit and push**: on the owner's ask.
