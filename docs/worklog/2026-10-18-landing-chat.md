# 2026-10-18: The landing's second page becomes a scripted onboarding chat

## Work

- **Owner rounds.** A brainstorm turned the page below the hero into an onboarding chat, staged
  v0 scripted, v1 a model only routing free text to fixed answers, v2 generated answers. v0 was
  built over about fifteen quick asks across three sessions (3004a9e6, f952f39c, 7a194f46), all
  uncommitted, and none wrote the records. This session (swing-trade-45) wrote them when the owner
  asked to commit everything.
- **`web/src/chat.tsx`.** The chat rises in at `startedGone`, once "Let's get started" is gone.
  The opening, four suggested questions, "Open the latest evening" and each answer are fixed
  English text without a digit. A typed question is routed by keyword or gets the honest unknown;
  the `ponytail:` comment on `route` marks this. No model is called while "LLM calls" stays
  Deferred.
- **Layout.** The page is one screen tall and its conversation scrolls inside it with no bar, so
  the page and its guide lines never move. The rows split 1:1 and move to 4:1 after the first
  question. The question box is 65 % of the column wide, centred where the guide lines cross. An
  empty glass footer stands at the page's foot.
- **`web/src/components/ui/encrypted-text.tsx`.** This is the 21st.dev Encrypted Text paste,
  rebuilt rather than copied, with no package added. It adds a `delayMs` start and uses no digit.
  The real text is read out once in `sr-only` and the flicker is hidden. Under reduced motion the
  text shows at once.
- **Asks along the way.** A bot bubble was tried and removed, and so was the input's
  placeholder. Every landing animation now runs at twice its speed, so `startedGone` is 3100,
  not the 6200 of [the "Let's get started" entry](2026-10-18-lets-get-started.md). Typing is
  8 ms a letter with 100 ms between lines. The bot's lines went from light, to dim semibold, to
  the visitor's colour. At 19:26 the owner asked that "neither the chatbot nor the user message
  be bold", so only the suggestions and the question box are semibold.
- **Left red.** The last session made that change in `chat.tsx` but not in
  `landing.spec.ts:502`, which still expected semibold bot lines and failed on both projects
  (swing-trade-59's `make web-test`). This session changed the test to expect the title's type
  at weight 400 for both sides' words, and the title's own for the suggestions and the box.
- **Records.** Added the chat paragraph and the halved timings to the
  [current decisions](../current-decisions.md#web-app), and the chat and its five scenarios to
  `docs/development.md`.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `npm --prefix web test -- landing.spec.ts -g "writes in the hero title"` (the changed test) | 0 | 2 passed |
| the same with `font-semibold` put back into `chat.tsx`'s `type` (mutant), then restored (`cmp` 0) | 1 | 2 failed: expected `400 \| …`, received `600 \| …` |
| `make UV=.tools/bootstrap/bin/uv lint` / `typecheck` / `config-check` (before the records) | 0 / 0 / 0 | clean |
| `make UV=.tools/bootstrap/bin/uv LOAD_ENV=: test` (before the records; no Python change since) | 0 | 1300 passed, 115 skipped |
| `uv lock --check --offline` | 0 | lock current |

The gate on the final tree is in the commit's [worklog row](../worklog.md).

## Not done

- **The answers' highlighting**: open. The words now finish in the visitor's colour.
- **v1, the model router, and the four brainstorm questions** (sign-up, router or generated
  answers, logging free text, when "LLM calls" leaves Deferred): these wait for the owner's
  decision and an issue.
