import { Fragment, useEffect, useRef, useState, type ReactNode } from "react";

import { cn } from "@/lib/utils";

import { Chat } from "./chat";

// The landing hero, after reuno-ui's "Hero Section" on 21st.dev
// (https://21st.dev/@reuno-ui/components/hero-section, licence not stated). It is English, so
// its capitals are English ("DECISION", not "DECİSİON"), and its text holds no digit
// (`tests/screen.ts`).

// The guide lines (x1, y1, x2, y2) and the dots pulsing where they cross (cx, cy, r, delay in ms).
const lines = [
  ["0", "20%", "100%", "20%"],
  ["0", "80%", "100%", "80%"],
  ["20%", "0", "20%", "100%"],
  ["80%", "0", "80%", "100%"],
  ["50%", "0", "50%", "100%"],
  ["0", "50%", "100%", "50%"],
] as const;
const crossings = [
  ["20%", "20%", 2, 1500],
  ["80%", "20%", 2, 1600],
  ["20%", "80%", 2, 1700],
  ["80%", "80%", 2, 1800],
  ["50%", "50%", 1.5, 2000],
] as const;
const corners = [
  "top-8 left-8",
  "top-8 right-8",
  "bottom-8 left-8",
  "bottom-8 right-8",
];
// the drifting dots (top, left)
const drifting = [
  ["25%", "15%"],
  ["60%", "85%"],
  ["40%", "10%"],
  ["75%", "90%"],
] as const;

const tagline =
  "text-xs font-light tracking-[0.2em] text-balance text-muted-foreground uppercase md:text-sm";

// The colour every decorative part paints with `currentColor`.
const decoration = "text-blue-300 dark:text-blue-100";

// A word's rise, `word-appear`'s length in `styles.css`.
const rise = 400;

// Words that rise in one by one: the first `start` ms after the page opens, each next `step`
// ms later. With `hold` they sink back the same way, last word first, `hold` ms after the last
// has risen.
function Words({
  words,
  start,
  step,
  hold,
}: {
  words: ReactNode[];
  start: number;
  step: number;
  hold?: number;
}) {
  const sink = start + (words.length - 1) * step + rise + (hold ?? 0);
  return words.map((word, index) => (
    <Fragment key={index}>
      {index > 0 && " "}
      <span
        className={cn(
          "inline-block transition-[text-shadow] duration-300 hover:[text-shadow:0_0_20px_color-mix(in_oklab,var(--color-primary)_50%,transparent)] motion-reduce:animate-none",
          hold === undefined
            ? "animate-word-appear"
            : "animate-word-appear-sink",
        )}
        style={{
          animationDelay:
            hold === undefined
              ? `${start + index * step}ms`
              : `${start + index * step}ms, ${sink + (words.length - 1 - index) * step}ms`,
        }}
      >
        {word}
      </span>
    </Fragment>
  ));
}

// "Let's get started" rises, holds and sinks back; `startedGone` (the text's `data-gone`) is
// when it is all gone, in ms after its page comes into view, for the chat to rise in from.
const started = {
  words: "Let's get started".split(" "),
  start: 500,
  step: 75,
  hold: 1500,
};
const startedGone =
  started.start +
  2 * (started.words.length - 1) * started.step +
  2 * rise +
  started.hold;

// The page below the hero holds its decoration `paused` until it comes into view.
function Decoration({ paused = false }: { paused?: boolean }) {
  return (
    <div
      aria-hidden="true"
      className={cn(
        "pointer-events-none absolute inset-0",
        decoration,
        paused && "[&_*]:[animation-play-state:paused]",
      )}
    >
      <svg className="absolute inset-0 size-full">
        {lines.map(([x1, y1, x2, y2], index) => (
          <line
            key={index}
            x1={x1}
            y1={y1}
            x2={x2}
            y2={y2}
            stroke="currentColor"
            pathLength={1}
            strokeDasharray={1}
            className="animate-grid-draw opacity-15 motion-reduce:animate-none"
            style={{ animationDelay: `${250 + index * 250}ms` }}
          />
        ))}
        {crossings.map(([cx, cy, r, delay]) => (
          <circle
            key={delay}
            cx={cx}
            cy={cy}
            r={r}
            className="origin-center transform-fill animate-pulse-glow fill-current opacity-20 motion-reduce:animate-none"
            style={{ animationDelay: `${delay}ms` }}
          />
        ))}
      </svg>
      {corners.map((place, index) => (
        <span
          key={place}
          className={cn(
            "absolute size-2 animate-word-appear bg-current/30 motion-reduce:animate-none",
            place,
          )}
          style={{ animationDelay: `${2000 + index * 100}ms` }}
        />
      ))}
      {drifting.map(([top, left], index) => (
        <span
          key={index}
          className="absolute size-1 animate-float rounded-full bg-current opacity-40 motion-reduce:animate-none"
          style={{ top, left, animationDelay: `${2500 + index * 250}ms` }}
        />
      ))}
    </div>
  );
}

// Whether an element has been half in view yet.
function useSeen<T extends Element>() {
  const ref = useRef<T>(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry?.isIntersecting) {
          setSeen(true);
          observer.disconnect();
        }
      },
      { threshold: 0.5 },
    );
    if (ref.current) observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  return [ref, seen] as const;
}

// The empty page below the hero, after 21st.dev's "Cinematic Footer" (no URL, author or licence
// given), with none of its items: no background of its own, so the fixed Aurora shows through
// as behind the hero. Half in view, it draws in the hero's lines and dots, "Let's get started"
// rises and sinks, and then the chat rises in.
function PageBelow() {
  const [ref, seen] = useSeen<HTMLDivElement>();
  return (
    <div ref={ref} className="relative h-svh">
      <Decoration paused={!seen} />
      <div
        aria-hidden="true"
        className="glass absolute inset-x-0 bottom-0 h-[10svh]"
      />
      {seen && (
        <>
          <p
            aria-hidden="true"
            data-gone={startedGone}
            className="absolute inset-x-0 top-1/2 -translate-y-full px-8 pb-6 text-center text-2xl leading-tight font-extralight tracking-tight motion-reduce:hidden md:text-4xl lg:text-5xl"
          >
            <Words {...started} />
          </p>
          <Chat start={startedGone} />
        </>
      )}
    </div>
  );
}

export function Landing() {
  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
      const dot = document.createElement("span");
      dot.className = cn(
        "pointer-events-none fixed size-1 -translate-1/2 rounded-full bg-current/60 animate-ripple",
        decoration,
      );
      dot.style.left = `${event.clientX}px`;
      dot.style.top = `${event.clientY}px`;
      dot.addEventListener("animationend", () => dot.remove());
      document.body.append(dot);
    };
    document.addEventListener("click", onClick);
    return () => document.removeEventListener("click", onClick);
  }, []);

  return (
    <>
      <main lang="en" className="relative min-h-svh">
        <Decoration />

        <div className="relative flex min-h-svh flex-col items-center px-8 pt-24 pb-12 text-center md:px-16 md:pb-20">
          {/* the title ends on the first guide line, a fifth of the way down */}
          <p
            className={cn(
              tagline,
              "absolute inset-x-0 top-1/5 -translate-y-full px-8 pb-3 font-semibold",
            )}
          >
            <Words
              start={0}
              step={100}
              words={"Trade Decision Support System".split(" ")}
            />
          </p>
          <h1 className="my-auto max-w-5xl text-3xl leading-tight font-extralight tracking-tight text-balance md:text-5xl lg:text-6xl">
            <span className="mb-4 block md:mb-6">
              <Words
                start={800}
                step={75}
                words={"Every evening, every stock through the setup's gates.".split(
                  " ",
                )}
              />
            </span>
            <span className="block text-2xl leading-relaxed font-thin text-muted-foreground md:text-3xl lg:text-4xl">
              <Words
                start={1400}
                step={75}
                words={"Gates gives verdicts and reasons.".split(" ")}
              />
              <br />
              <Words
                start={1850}
                step={75}
                words={"Unknown stays unknown.".split(" ")}
              />
            </span>
          </h1>
          <div>
            <div
              aria-hidden="true"
              className={cn(
                "mx-auto mb-4 h-px w-16 bg-linear-to-r from-transparent via-current to-transparent opacity-30",
                decoration,
              )}
            />
            <p className={tagline}>
              <Words
                start={2200}
                step={50}
                words={"No orders · no broker keys · no guessed data · decision support, not advice.".split(
                  " ",
                )}
              />
            </p>
            <div
              aria-hidden="true"
              className={cn(
                "mt-6 flex animate-word-appear justify-center gap-4 motion-reduce:animate-none",
                decoration,
              )}
              style={{ animationDelay: "3000ms" }}
            >
              <span className="size-1 rounded-full bg-current opacity-40" />
              <span className="size-1 rounded-full bg-current opacity-60" />
              <span className="size-1 rounded-full bg-current opacity-40" />
            </div>
          </div>
        </div>
      </main>
      <PageBelow />
    </>
  );
}
