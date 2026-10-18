import { ArrowUp } from "lucide-react";
import { Fragment, useEffect, useRef, useState, type FormEvent } from "react";

import { buttonVariants } from "@/components/ui/button";
import { EncryptedText } from "@/components/ui/encrypted-text";
import { cn } from "@/lib/utils";

// The onboarding chat on the page below the landing hero, rising in `start` ms after it
// appears, once "Let's get started" is gone (the owner, 2026-10-18: `landing.tsx` mounts it with
// that text's timing). It fills that page and scrolls its conversation inside it, so the page
// and its background never move (the owner, the same day). It is scripted: the opening, the
// suggestions and every answer are the fixed text below, and a typed question finds its answer
// by keyword, or the honest unknown; no model is called, since "LLM calls" stays Deferred
// (current decisions). English like the hero, and its text holds no digit (`tests/screen.ts`).

type Id =
  "start" | "how" | "setup" | "unknown" | "limits" | "advice" | "unclear";

// The questions a visitor can pick, each answered by the answer of its id.
const suggested = {
  how: "How does it work?",
  limits: "What doesn't it do?",
  setup: "What is a setup?",
  unknown: "What does unknown mean?",
} as const;

// What the bot says, the suggestions it offers next ("evening" opens the newest evening) and
// the words of a typed question that lead to it.
const answers: Record<
  Id,
  {
    says: string[];
    next: (keyof typeof suggested | "evening")[];
    keys?: string[];
  }
> = {
  start: {
    says: ["Welcome to TradeDSS.", "What would you like to know?"],
    next: ["how", "limits", "evening"],
  },
  how: {
    says: [
      "Every evening the scan takes every stock through the setup's gates, one after another. Each gate gives a verdict, passed, failed or unknown, with its reason. The stocks that pass every gate are the evening's candidates.",
    ],
    next: ["setup", "unknown", "limits", "evening"],
    keys: ["work", "works", "scan", "gate", "gates", "verdict", "verdicts"],
  },
  setup: {
    says: [
      "A setup is a written set of rules: which gates a stock must pass, and in which order. Each version lives in its own file, and every evening names the exact version it ran, so a verdict leads back to its rules.",
    ],
    next: ["unknown", "limits", "evening"],
    keys: ["setup", "setups", "rule", "rules", "version", "versions"],
  },
  unknown: {
    says: [
      "When a gate lacks the data it needs, its verdict is unknown. The scan never fills the gap with a guessed price or a passing grade.",
    ],
    next: ["setup", "limits", "evening"],
    keys: ["unknown", "missing", "guess", "guessed"],
  },
  limits: {
    says: [
      "It places no orders and holds no broker keys. It never guesses missing data. And it gives no advice: it shows where each stock stands against the setup, and the decision stays yours.",
    ],
    next: ["how", "evening"],
    keys: ["order", "orders", "broker", "brokers", "execute", "doesn"],
  },
  advice: {
    says: [
      "TradeDSS gives no advice and promises no returns. It shows each stock's verdicts and reasons against the setup; what to buy or sell is your decision.",
    ],
    next: ["how", "limits"],
    keys: [
      "advice",
      "buy",
      "sell",
      "should",
      "recommend",
      "tip",
      "tips",
      "profit",
      "return",
      "returns",
      "money",
      "earn",
      "invest",
    ],
  },
  unclear: {
    says: [
      "I don't know that one yet, and I won't guess: unknown stays unknown. Try one of these.",
    ],
    next: ["how", "limits", "evening"],
  },
};

// ponytail: a keyword match, the first answer in this order holding a word of the question;
// the model router replaces it once "LLM calls" leaves Deferred.
const routed: Id[] = ["advice", "limits", "setup", "unknown", "how"];
function route(question: string): Id {
  const words = new Set(question.toLowerCase().match(/\p{L}+/gu));
  return (
    routed.find((id) => answers[id].keys?.some((key) => words.has(key))) ??
    "unclear"
  );
}

// The hero title's type, "Trade Decision Support System" in `landing.tsx`, for the visitor's
// words, the bot's lines, the suggestions and the question box (the owner, 2026-10-18): small,
// spaced capitals, semibold in the suggestions and the box only (the owner, the same day: the
// two sides' words not bold).
const type = "text-xs tracking-[0.2em] uppercase md:text-sm";

const chip = cn(
  buttonVariants({ variant: "ghost", size: "sm" }),
  "glass h-8 rounded-full px-3",
  type,
  "font-semibold",
);

// The bot "types": each character of a line REVEAL ms after the last, the next line PAUSE ms
// after it, and what it offers next once it is done (the owner, 2026-10-18: 15 ms was over at
// once, the paste's 50 ms, then 35 and 25 ms too slow; then every animation of the page at
// twice its speed; then the chat's typing a third quicker).
const REVEAL = 8;
const PAUSE = 100;
function typing(lines: string[]) {
  return lines.reduce((total, line) => total + line.length * REVEAL + PAUSE, 0);
}

// The bot's lines from `start` ms on, each decrypting from flickering letters into its words,
// the letters faint and the words in the colour and type of the visitor's (the owner,
// 2026-10-18: the encrypted-text effect; then as dim as the hero's closing line; then as the
// visitor's); under reduced motion they show at once.
function Says({ lines, start }: { lines: string[]; start: number }) {
  return (
    <div className={cn("flex flex-col gap-3 leading-relaxed", type)}>
      {lines.map((line, row) => {
        const at = start + typing(lines.slice(0, row));
        return (
          <p key={row} data-at={at}>
            <EncryptedText
              text={line}
              delayMs={at}
              revealDelayMs={REVEAL}
              encryptedClassName="text-muted-foreground/50"
            />
          </p>
        );
      })}
    </div>
  );
}

// One visitor question and the bot's answer; the opening has no question.
type Turn = { asked?: string; id: Id };

export function Chat({ start }: { start: number }) {
  const [turns, setTurns] = useState<Turn[]>([{ id: "start" }]);
  const [text, setText] = useState("");
  const log = useRef<HTMLDivElement>(null);
  const group = useRef<HTMLFieldSetElement>(null);
  const picked = useRef(false);
  const answer = answers[turns.at(-1)!.id];
  const opened = start + typing(answers.start.says);

  // a new answer scrolls the conversation, never the window, to its end; after a suggestion,
  // whose button is gone, the focus moves to the first new one
  useEffect(() => {
    if (turns.length === 1) return;
    log.current?.scrollTo({ top: log.current.scrollHeight });
    if (picked.current)
      group.current
        ?.querySelector<HTMLElement>("button, a")
        ?.focus({ preventScroll: true });
    picked.current = false;
  }, [turns]);

  function ask(asked: string, id: Id) {
    setTurns((previous) => [...previous, { asked, id }]);
  }

  function send(event: FormEvent) {
    event.preventDefault();
    const asked = text.trim();
    if (!asked) return;
    ask(asked, route(asked));
    setText("");
  }

  const suggestions = (
    <fieldset
      key={turns.length}
      ref={group}
      aria-label="Suggestions"
      // clear of the question box, which stands half its height above the rows' boundary
      className="m-0 flex min-w-0 animate-word-appear flex-wrap justify-center gap-2 border-0 p-0 pb-9 motion-reduce:animate-none"
      style={{
        animationDelay: `${turns.length === 1 ? opened : typing(answer.says)}ms`,
      }}
    >
      {answer.next.map((next) =>
        next === "evening" ? (
          <a key={next} href="#/evening" className={chip}>
            Open the latest evening
          </a>
        ) : (
          <button
            key={next}
            type="button"
            className={chip}
            onClick={() => {
              picked.current = true;
              ask(suggested[next], next);
            }}
          >
            {suggested[next]}
          </button>
        ),
      )}
    </fieldset>
  );

  return (
    // two rows between the page's outer guide lines from the md width up (the owner,
    // 2026-10-18): above, the conversation, its opening ending just above the upper guide line
    // and every line a little off the vertical one, then the suggestions; below, the question
    // box, a third narrower and centred on the rows' boundary. That boundary is the middle
    // guide line until the visitor's first question, then the lower one, the box sliding down
    // to that crossing
    <section
      lang="en"
      aria-label="Chat"
      className={cn(
        "absolute inset-0 grid px-4 transition-[grid-template-rows] duration-250 motion-reduce:transition-none md:inset-x-[20%] md:px-0",
        turns.length === 1
          ? "grid-rows-[minmax(0,1fr)_minmax(0,1fr)]"
          : "grid-rows-[minmax(0,4fr)_minmax(0,1fr)]",
      )}
    >
      <div className="flex min-h-0 flex-col">
        {/* it scrolls by wheel, touch or keys but shows no bar (the owner, 2026-10-18) */}
        <div
          ref={log}
          role="log"
          aria-label="Conversation"
          className="flex min-h-0 flex-1 flex-col gap-6 overflow-y-auto overscroll-contain pb-4 scrollbar-none md:pl-6"
        >
          {turns.map((turn, index) => (
            <Fragment key={index}>
              {turn.asked !== undefined && (
                <p
                  className={cn(
                    "glass ml-auto max-w-[85%] rounded-2xl px-4 py-2 wrap-anywhere",
                    type,
                  )}
                >
                  {turn.asked}
                </p>
              )}
              {index === 0 ? (
                // the page's top to its upper guide line, the opening at its foot
                <div className="flex min-h-[20svh] shrink-0 flex-col justify-end pb-3">
                  <Says lines={answers[turn.id].says} start={start} />
                </div>
              ) : (
                <Says lines={answers[turn.id].says} start={0} />
              )}
            </Fragment>
          ))}
        </div>
        {suggestions}
      </div>
      {/* half its height above the second row's top, so the guide lines cross at its centre */}
      <form
        onSubmit={send}
        className="glass mx-auto -mt-6 flex h-12 w-full animate-word-appear items-center gap-2 rounded-full pr-1.5 pl-4 focus-within:ring-2 focus-within:ring-ring/50 motion-reduce:animate-none md:w-[65%]"
        style={{ animationDelay: `${opened}ms` }}
      >
        <input
          aria-label="Your question"
          maxLength={200}
          value={text}
          onChange={(event) => setText(event.target.value)}
          className={cn(
            "min-w-0 flex-1 bg-transparent font-semibold outline-none",
            type,
          )}
        />
        <button
          type="submit"
          aria-label="Send"
          className={cn(buttonVariants({ size: "icon" }), "rounded-full")}
        >
          <ArrowUp aria-hidden="true" />
        </button>
      </form>
    </section>
  );
}
