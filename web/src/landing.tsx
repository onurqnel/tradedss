import { useReducedMotion } from "motion/react";
import {
  Fragment,
  useEffect,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";

import { EncryptedText } from "@/components/ui/encrypted-text";
import { cn } from "@/lib/utils";

import { Chat } from "./chat";

// The landing hero, after reuno-ui's "Hero Section" on 21st.dev
// (https://21st.dev/@reuno-ui/components/hero-section, licence not stated), and the About page.
// Both are English, so their capitals are English ("DECISION", not "DECİSİON"), and their text
// holds no digit (`tests/screen.ts`).

// The guide lines (x1, y1, x2, y2) and the dots pulsing where they cross (cx, cy, r, delay in ms).
export const lines = [
  ["0", "20%", "100%", "20%"],
  ["0", "80%", "100%", "80%"],
  ["20%", "0", "20%", "100%"],
  ["80%", "0", "80%", "100%"],
] as const;
const crossings = [
  ["20%", "20%", 2, 1500],
  ["80%", "20%", 2, 1600],
  ["20%", "80%", 2, 1700],
  ["80%", "80%", 2, 1800],
] as const;
// The About page's: the upper line open between the vertical ones, over the chat's opening, and
// the lower one further down, where the question box sits once asked (`chat.tsx`).
const aboutLines = [
  ["0", "20%", "20%", "20%"],
  ["0", "90%", "100%", "90%"],
  ...lines.slice(2),
  ["80%", "20%", "100%", "20%"],
] as const;
const aboutCrossings = [
  ...crossings.slice(0, 2),
  ["20%", "90%", 2, 1700],
  ["80%", "90%", 2, 1800],
] as const;
const corners = [
  "top-8 left-8",
  "top-8 right-8",
  "bottom-8 left-8",
  "bottom-8 right-8",
];
// The Dashboard link's frame, after the plus grid of Tailwind's "Radiant" template: a cross on
// each of its corners, and two lines above it and two below that end where the crosses do, the
// inner ones on its edges. All of it stays inside the frame's box (`tests/screen.ts`).
const frameLines = ["top-0", "top-2", "bottom-2", "bottom-0"];
const frameCrosses = [
  "top-0 left-0",
  "top-0 right-0",
  "bottom-0 left-0",
  "bottom-0 right-0",
];
// the drifting dots (top, left)
const drifting = [
  ["25%", "15%"],
  ["60%", "85%"],
  ["40%", "10%"],
  ["75%", "90%"],
] as const;

export const tagline =
  "text-xs font-light tracking-[0.2em] text-balance text-muted-foreground uppercase md:text-sm";

// The colour every decorative part paints with `currentColor`.
export const decoration = "text-blue-300 dark:text-blue-100";

// A word's rise, `word-appear`'s length in `styles.css`.
const rise = 400;

// Words that rise in one by one: the first `start` ms after the page opens, each next `step`
// ms later. With `hold` they sink back the same way, last word first, `hold` ms after the last
// has risen.
export function Words({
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
          "inline-block transition-[text-shadow] duration-300 hover:[text-shadow:0_0_16px_color-mix(in_oklab,var(--color-blue-400)_75%,transparent)] motion-reduce:animate-none",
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

// One clock for every flickering word, so all the words on the page scramble on the same tick,
// in one render, whenever each was mounted.
let flicker = 0;
const flickerers = new Set<() => void>();
let flickerTimer: ReturnType<typeof setInterval> | undefined;
function subscribeFlicker(listener: () => void) {
  flickerers.add(listener);
  flickerTimer ??= setInterval(() => {
    flicker += 1;
    for (const flickerer of flickerers) flickerer();
  }, 7000);
  return () => {
    flickerers.delete(listener);
    if (flickerers.size > 0) return;
    clearInterval(flickerTimer);
    flickerTimer = undefined;
  };
}
const stayStill = () => () => {};

// A word that scrambles now and then and decrypts back. Plain text until the first tick after
// it mounts, so the opening's words stay as they are.
export function Flickering({ word }: { word: string }) {
  const still = useReducedMotion();
  const round = useSyncExternalStore(
    still ? stayStill : subscribeFlicker,
    () => flicker,
  );
  const [mounted] = useState(round);
  return round === mounted ? (
    word
  ) : (
    <EncryptedText
      key={round}
      text={word}
      revealDelayMs={80}
      encryptedClassName={decoration}
    />
  );
}

// "Ask about us" rises, holds and sinks back; `startedGone` (the text's `data-gone`) is
// when it is all gone, in ms after the About page opens, for the chat to rise in from.
const started = {
  words: "Ask about us".split(" "),
  start: 500,
  step: 75,
  hold: 1500,
};
const startedGone =
  started.start +
  2 * (started.words.length - 1) * started.step +
  2 * rise +
  started.hold;

function Decoration({
  guides = lines,
  dots = crossings,
}: {
  guides?: readonly (readonly [string, string, string, string])[];
  dots?: readonly (readonly [string, string, number, number])[];
}) {
  return (
    <div
      aria-hidden="true"
      className={cn("pointer-events-none absolute inset-0", decoration)}
    >
      <svg className="absolute inset-0 size-full">
        {guides.map(([x1, y1, x2, y2], index) => (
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
        {dots.map(([cx, cy, r, delay]) => (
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

// A click leaves a fading dot where it landed.
function useRipple() {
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
}

// The About page, after 21st.dev's "Cinematic Footer" (no URL, author or licence given), with
// none of its items: no background of its own, so the fixed Aurora shows through as behind the
// hero. It draws in the hero's lines and dots, "Ask about us" rises and sinks, and then the
// chat rises in. It fills the window, as the hero does.
export function About() {
  useRipple();
  return (
    <main lang="en" className="relative h-svh">
      <Decoration guides={aboutLines} dots={aboutCrossings} />
      <p
        aria-hidden="true"
        data-gone={startedGone}
        className="absolute inset-x-0 top-1/2 -translate-y-full px-8 pb-6 text-center text-2xl leading-tight font-extralight tracking-tight motion-reduce:hidden md:text-4xl lg:text-5xl"
      >
        <Words {...started} />
      </p>
      <Chat start={startedGone} />
    </main>
  );
}

export function Landing() {
  useRipple();
  return (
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
            words={"Trade Decision Support System".split(" ").map((word) => (
              <Flickering key={word} word={word} />
            ))}
          />
        </p>
        <h1 className="mt-auto max-w-5xl text-2xl leading-tight font-extralight tracking-tight text-balance md:text-5xl lg:text-6xl">
          <span className="mb-4 block md:mb-6">
            <Words
              start={800}
              step={75}
              words={"Every market close, stocks checked against your rules".split(
                " ",
              )}
            />
          </span>
          <span className="block text-xl leading-relaxed font-thin text-muted-foreground md:text-3xl lg:text-4xl">
            <Words
              start={1400}
              step={75}
              words={"Access and compare proven setups.".split(" ")}
            />
            <br />
            <Words
              start={1850}
              step={75}
              words={"Publish and monetize yours.".split(" ")}
            />
          </span>
        </h1>
        <div
          className="mt-8 mb-auto flex animate-word-appear flex-wrap items-center justify-center gap-2 motion-reduce:animate-none md:mt-12"
          style={{ animationDelay: "2500ms" }}
        >
          <div className="relative p-2">
            <div
              aria-hidden="true"
              className={cn("pointer-events-none absolute inset-0", decoration)}
            >
              {frameLines.map((place) => (
                <span
                  key={place}
                  className={cn("absolute inset-x-0 h-px bg-current/15", place)}
                />
              ))}
              {frameCrosses.map((place) => (
                <svg
                  key={place}
                  viewBox="0 0 17 17"
                  className={cn(
                    "absolute size-4.25 fill-current opacity-40",
                    place,
                  )}
                >
                  <path d="M8 0h1v8h8v1H9v8H8V9H0V8h8z" />
                </svg>
              ))}
            </div>
            <a
              href="#/evening"
              className="block px-6 py-2 text-sm font-light tracking-tight transition hover:bg-foreground/5 focus-visible:outline-2 focus-visible:outline-ring md:text-lg"
            >
              Get started
            </a>
          </div>
          {/* no frame, smaller and muted, so Get started stays the one that draws the eye */}
          <a
            href="#/about"
            className="px-4 py-2 text-xs font-light tracking-tight text-muted-foreground transition hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring md:text-base"
          >
            Learn more
          </a>
        </div>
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
              words={"No orders · no guessed data · decision support, not advice."
                .split(" ")
                .map((word, index) => (
                  <Flickering key={index} word={word} />
                ))}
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
  );
}
