import { Fragment, useEffect, useRef, useState, type ReactNode } from "react";

import { cn } from "@/lib/utils";

// The landing hero at the app's address, after reuno-ui's "Hero Section" on 21st.dev
// (https://21st.dev/@reuno-ui/components/hero-section, licence not stated), pasted by the owner
// and rebuilt in Tailwind over the app's Aurora (2026-10-18): the paste's olive gradient, grid
// pattern and palette gave way to the app's background and tokens, its StackPilot copy to the
// owner's English text; its timing and effects stay but the glow that followed the pointer, which
// the owner removed the same day. The words rise out of a blur one by one, guide lines draw in,
// dots pulse and drift and a click leaves a dot that pulses once; under reduced motion nothing
// moves, the words show at once and a click leaves no dot. The hero is English, so its capitals
// are English ("DECISION", not the Turkish page's "DECİSİON"), and its text holds no digit
// (`tests/screen.ts`).

// The guide lines (x1, y1, x2, y2), drawn in half a second apart from 0.5 s, and the dots
// pulsing where they cross (cx, cy, r, delay in ms).
const lines = [
  ["0", "20%", "100%", "20%"],
  ["0", "80%", "100%", "80%"],
  ["20%", "0", "20%", "100%"],
  ["80%", "0", "80%", "100%"],
  ["50%", "0", "50%", "100%"],
  ["0", "50%", "100%", "50%"],
] as const;
const crossings = [
  ["20%", "20%", 2, 3000],
  ["80%", "20%", 2, 3200],
  ["20%", "80%", 2, 3400],
  ["80%", "80%", 2, 3600],
  ["50%", "50%", 1.5, 4000],
] as const;
const corners = [
  "top-8 left-8",
  "top-8 right-8",
  "bottom-8 left-8",
  "bottom-8 right-8",
];
// the drifting dots (top, left), from 5 s, half a second apart
const drifting = [
  ["25%", "15%"],
  ["60%", "85%"],
  ["40%", "10%"],
  ["75%", "90%"],
] as const;

const tagline =
  "text-xs font-light tracking-[0.2em] text-balance text-muted-foreground uppercase md:text-sm";

// The decoration's colour, a light bluish white in place of the app's green (the owner,
// 2026-10-18): the guide lines and their dots, the corner marks, the drifting dots, the closing
// line's rule and dots and a click's dot, each painting with `currentColor`.
const decoration = "text-blue-300 dark:text-blue-100";

// Words that rise in one by one: the first `start` ms after the page opens, each next `step`
// ms later.
function Words({
  words,
  start,
  step,
}: {
  words: ReactNode[];
  start: number;
  step: number;
}) {
  return words.map((word, index) => (
    <Fragment key={index}>
      {index > 0 && " "}
      <span
        className="inline-block animate-word-appear transition-[text-shadow] duration-300 hover:[text-shadow:0_0_20px_color-mix(in_oklab,var(--color-primary)_50%,transparent)] motion-reduce:animate-none"
        style={{ animationDelay: `${start + index * step}ms` }}
      >
        {word}
      </span>
    </Fragment>
  ));
}

// The guide lines, their dots, the corner marks and the drifting dots, behind a page's text and
// out of the pointer's way; a page below the hero holds them, `paused`, until it comes into
// view.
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
            style={{ animationDelay: `${500 + index * 500}ms` }}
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
          style={{ animationDelay: `${4000 + index * 200}ms` }}
        />
      ))}
      {drifting.map(([top, left], index) => (
        <span
          key={index}
          className="absolute size-1 animate-float rounded-full bg-current opacity-40 motion-reduce:animate-none"
          style={{ top, left, animationDelay: `${5000 + index * 500}ms` }}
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

// Below the hero an empty page, after the Cinematic Footer the owner pasted from 21st.dev
// (2026-10-18; no URL, author or licence given), rebuilt with none of its items, which the
// owner removed, and after a white page the owner tried and dropped: it has nothing of its
// own, so the page's fixed Aurora shows through it as behind the hero, and the hero's lines
// and dots draw in once it is half in view (the owner, the same day).
function PageBelow() {
  const [ref, seen] = useSeen<HTMLDivElement>();
  return (
    <div ref={ref} aria-hidden="true" className="relative h-svh">
      <Decoration paused={!seen} />
    </div>
  );
}

export function Landing() {
  // A click leaves a dot on the page that pulses once and removes itself, none under reduced
  // motion.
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
          {/* the title, in bold, ends right on the first guide line, a fifth of the way down */}
          <p
            className={cn(
              tagline,
              "absolute inset-x-0 top-1/5 -translate-y-full px-8 pb-3 font-semibold",
            )}
          >
            <Words
              start={0}
              step={200}
              words={"Trade Decision Support System".split(" ")}
            />
          </p>
          <h1 className="my-auto max-w-5xl text-3xl leading-tight font-extralight tracking-tight text-balance md:text-5xl lg:text-6xl">
            <span className="mb-4 block md:mb-6">
              <Words
                start={1600}
                step={150}
                words={"Every evening, every stock through the setup's gates.".split(
                  " ",
                )}
              />
            </span>
            <span className="block text-2xl leading-relaxed font-thin text-muted-foreground md:text-3xl lg:text-4xl">
              <Words
                start={2800}
                step={150}
                words={"Gates gives verdicts and reasons.".split(" ")}
              />
              {/* "Unknown stays unknown." on a line of its own (the owner, 2026-10-18) */}
              <br />
              <Words
                start={3700}
                step={150}
                words={"Unknown stays unknown.".split(" ")}
              />
            </span>
          </h1>
          <div>
            {/* a short rule fading out at both ends */}
            <div
              aria-hidden="true"
              className={cn(
                "mx-auto mb-4 h-px w-16 bg-linear-to-r from-transparent via-current to-transparent opacity-30",
                decoration,
              )}
            />
            <p className={tagline}>
              <Words
                start={4400}
                step={100}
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
              style={{ animationDelay: "6000ms" }}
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
