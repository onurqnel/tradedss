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

// The guide lines across the hero, a fifth of the way down and up it, and the dots pulsing where
// the vertical ones cross them (0 the left line, 1 the right; cy, delay in ms).
const across = ["20%", "80%"];
const crossings = [
  [0, "20%", 1500],
  [1, "20%", 1600],
  [0, "80%", 1700],
  [1, "80%", 1800],
] as const;
// The About page's, without the hero's lines: the lower two further down, where the question
// box sits once asked (`chat.tsx`).
const aboutCrossings = [
  ...crossings.slice(0, 2),
  [0, "90%", 1700],
  [1, "90%", 1800],
] as const;
// The box between the vertical guide lines, `--gutter` in from either side (`styles.css`): an
// SVG in it draws them on its edges, unclipped.
export const betweenGuides =
  "absolute inset-y-0 left-(--gutter) h-full w-[calc(100%-2*var(--gutter))] overflow-visible";

// A guide line, drawing itself in `delay` ms after the page opens.
export function GuideLine({
  x1,
  y1,
  x2,
  y2,
  delay,
}: {
  x1: string;
  y1: string;
  x2: string;
  y2: string;
  delay: number;
}) {
  return (
    <line
      x1={x1}
      y1={y1}
      x2={x2}
      y2={y2}
      stroke="currentColor"
      pathLength={1}
      strokeDasharray={1}
      className="animate-grid-draw stroke-border opacity-(--guide) motion-reduce:animate-none dark:stroke-current"
      style={{ animationDelay: `${delay}ms` }}
    />
  );
}
const corners = [
  "top-8 left-8",
  "top-8 right-8",
  "bottom-8 left-8",
  "bottom-8 right-8",
];
// The Dashboard link's frame, after the plus grid of Tailwind's "Radiant" template: a cross on
// each of its corners, and two lines above it and two below that end where the crosses do, the
// inner ones on its edges. All of it stays inside the frame's box (`tests/screen.ts`).
// two boxes' top and bottom borders, not four px-high boxes: on a scaled screen a px-high box
// at a fractional place spreads over two device pixels, so the four lines differed in width
const frameLines = ["inset-y-0", "inset-y-2"];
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

// a tagline's type, its size left to the page that sets it
const taglineType =
  "font-light tracking-[0.2em] text-balance text-muted-foreground uppercase";
export const tagline = cn(taglineType, "text-xs md:text-sm");

// The colour every decorative part paints with `currentColor`.
export const decoration = "text-blue-300 dark:text-blue-100";

// The main page's sizes are px of the reference page, 2048 px wide: `--u` is one such px at a
// section's size, `--fs` a text's size in them. A text keeps a tenth of its size in rem, so
// browser zoom still enlarges it, and stays between 0.75rem and one and a half times its
// reference size. From lg a section's spacing is the grid's too: Tailwind's spacing step,
// 0.25rem, becomes 4.5 such px (a section's own padding reads them at the window's width).
export const gridSection =
  "@container [--u:calc(100cqw/2048)] lg:[--spacing:calc(4.5*var(--u))]";
const fluidType =
  "text-[length:clamp(0.75rem,var(--fs)*(0.1rem/18+0.9*var(--u)),var(--fs)*1.5rem/18)]";
export const fluidTypeFromLg =
  "lg:text-[length:clamp(0.75rem,var(--fs)*(0.1rem/18+0.9*var(--u)),var(--fs)*1.5rem/18)]";
// the hero's spacing, on each of its parts but its decoration
const heroSpacing = "[--spacing:calc(4.5*var(--u))]";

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

// The guide lines unless not `lined`, the lines across first, and the dots.
function Decoration({
  lined = true,
  dots = crossings,
}: {
  lined?: boolean;
  dots?: readonly (readonly [0 | 1, string, number])[];
}) {
  return (
    <div
      aria-hidden="true"
      className={cn("pointer-events-none absolute inset-0", decoration)}
    >
      {lined && (
        <svg className="absolute inset-0 size-full">
          {across.map((y, index) => (
            <GuideLine
              key={y}
              x1="0"
              y1={y}
              x2="100%"
              y2={y}
              delay={250 + index * 250}
            />
          ))}
        </svg>
      )}
      <svg className={betweenGuides}>
        {lined &&
          ["0", "100%"].map((x, index) => (
            <GuideLine
              key={x}
              x1={x}
              y1="0"
              x2={x}
              y2="100%"
              delay={750 + index * 250}
            />
          ))}
        {dots.map(([side, cy, delay]) => (
          <circle
            key={delay}
            cx={side === 0 ? "0" : "100%"}
            cy={cy}
            r={2}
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
// hero. It shows the hero's dots but not its lines, "Ask about us" rises and sinks, and then the
// chat rises in. It fills the window, as the hero does.
export function About() {
  useRipple();
  return (
    <main lang="en" className="relative h-svh">
      <Decoration lined={false} dots={aboutCrossings} />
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
    // A window tall at every size. Its type and spacing are px of the reference, 1037 of them to
    // its height as in the reference, but never more than 1.12 times the reference's share of
    // the width between the guide lines (1228.8 of its 2048 px): the most at which the
    // headline's two lines still fit between them. That width is three fifths of the window's,
    // on a phone the window's less the two 1rem gutters (`--gutter`).
    <main
      lang="en"
      className="relative h-svh @container-size [--u:min(100cqh/1037,1.12*100cqw/2048)] max-sm:[--u:min(100cqh/1037,1.12*(100cqw-2rem)/1228.8)]"
    >
      <Decoration />

      {/* the title ends on the first guide line, a fifth of the way down; it keeps the tagline's
          size, which the About page's chat writes in */}
      <p
        className={cn(
          tagline,
          heroSpacing,
          "absolute inset-x-(--gutter) bottom-[80%] px-2 pb-3 text-center font-semibold",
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
      {/* the headline starts as far below the first guide line as in the reference */}
      <div
        className={cn(
          heroSpacing,
          "absolute inset-x-(--gutter) top-[25.7%] flex flex-col items-center px-2 text-center [@container(width<=500px)]:bottom-[20%]",
        )}
      >
        {/* each part keeps at least its share of the window's height in the reference, its
            space below included (196 and 186 of 1037 px), so on a window taller than the
            reference's shape the parts spread down the cell as there. On a window 500 px wide
            or less the parts and the closing tagline fill the cell down to the last guide line,
            the space between them shared out in the reference's rhythm: one share under the
            headline, two under the subline and the buttons, one under the tagline. */}
        <h1
          className={cn(
            fluidType,
            "flex grow-3 flex-col leading-tight font-extralight tracking-tight text-balance [--fs:67.5]",
          )}
        >
          <span className="block min-h-[calc(195.75/1037*100cqh)] grow pb-6 [@container(width<=500px)]:min-h-0">
            <Words
              start={800}
              step={75}
              words={"Every market close, stocks checked rule by rule".split(
                " ",
              )}
            />
          </span>
          <span
            className={cn(
              fluidType,
              "block min-h-[calc(185.625/1037*100cqh)] grow-2 pb-12 leading-relaxed font-thin text-muted-foreground [--fs:40.5] [@container(width<=500px)]:min-h-0",
            )}
          >
            {/* a shorter step than the headline's: each sentence has risen before the next
                part starts */}
            <Words
              start={1400}
              step={50}
              words={"A written swing setup, on US stocks.".split(" ")}
            />
            <br />
            <Words
              start={1850}
              step={50}
              words={"What passed, what stopped, and why.".split(" ")}
            />
          </span>
        </h1>
        <div
          className="flex grow-2 animate-word-appear flex-wrap content-start items-center justify-center gap-2 motion-reduce:animate-none"
          style={{ animationDelay: "2500ms" }}
        >
          <div className="relative p-2">
            <div
              aria-hidden="true"
              // on the light ground grey like the guide lines; the dark ground keeps the decoration
              className={cn(
                "pointer-events-none absolute inset-0",
                decoration,
                "text-border",
              )}
            >
              {frameLines.map((place) => (
                <span
                  key={place}
                  className={cn(
                    "absolute inset-x-0 border-y border-current/(--guide)",
                    place,
                  )}
                />
              ))}
              {frameCrosses.map((place) => (
                <svg
                  key={place}
                  viewBox="0 0 17 17"
                  className={cn(
                    "absolute size-4.25 fill-current dark:opacity-40",
                    place,
                  )}
                >
                  <path d="M8 0h1v8h8v1H9v8H8V9H0V8h8z" />
                </svg>
              ))}
            </div>
            <a
              href="#/evening"
              // on a phone the reference's px would leave both links at the type's 0.75rem floor
              className={cn(
                fluidType,
                "block px-6 py-2 leading-(--text-lg--line-height) font-light tracking-tight transition hover:bg-foreground/5 focus-visible:outline-2 focus-visible:outline-ring max-sm:text-base [--fs:20.25]",
              )}
            >
              Sign in
            </a>
          </div>
          {/* no frame, smaller and muted, so the framed link stays the one that draws the eye */}
          <a
            href="#/about"
            className={cn(
              fluidType,
              "px-4 py-2 font-light tracking-tight text-muted-foreground transition hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring max-sm:text-sm [--fs:18]",
            )}
          >
            Learn more
          </a>
        </div>
        {/* the closing tagline's rule as far below the last guide line as in the reference
            (the headline stands 58.6 % of the window's height above it) */}
        <div className="absolute inset-x-0 top-[58.6cqh] grow px-2 [@container(width<=500px)]:static">
          <div
            aria-hidden="true"
            className={cn(
              "mx-auto mb-4 h-px w-16 bg-linear-to-r from-transparent via-border to-transparent dark:via-current dark:opacity-30",
              decoration,
            )}
          />
          <p
            className={cn(
              taglineType,
              fluidType,
              "text-center leading-(--text-sm--line-height) [--fs:15.75]",
            )}
          >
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
