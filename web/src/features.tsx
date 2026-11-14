import { ArrowRight } from "lucide-react";
import { useInView } from "motion/react";
import { Fragment, useRef } from "react";

import { cn } from "@/lib/utils";

import {
  decoration,
  Flickering,
  fluidTypeFromLg,
  gridSection,
  tagline,
  Words,
} from "./landing";
import { Guides, rule, Rule, square } from "./pricing";

// The features below the hero, after Ruixen UI's "Bento Cards" on 21st.dev (pasted without a URL
// or licence), with none of its text: its cards are cells of one grid between the hero's guide
// lines, ruled by the pricing grid's lines (`pricing.tsx`), the first and the last rule across
// the window as the hero's lines run and the ones between from guide line to guide line, and
// where the original puts a plus on each card's corners, the pricing grid's small square marks
// where two lines meet. Each part draws in once half in view.

// The rows of the grid from lg: its columns are the gutters outside the guide lines and three
// between them. A wide cell spans the columns `wide` names, its text set larger. `meets` lists
// where a divider meets the rule above the row there, in % of the width, the guide lines at 20
// and 80 from lg; they meet every rule. Below lg the cells stack between the guide lines. A
// cell with `href` links there, all of it.
const rows: {
  meets: number[];
  cells: { title?: string; text: string; wide?: string; href?: string }[];
}[] = [
  {
    meets: [40],
    cells: [
      {
        title: "Every market close",
        text: "TradeDSS runs US stocks through the rules of the setup you follow.",
      },
      {
        title: "The setup",
        text: "A setup is a complete method, written out rule by rule. Every evening names the exact version it ran.",
        wide: "lg:col-span-2",
      },
    ],
  },
  {
    meets: [40, 60],
    cells: [
      {
        title: "When nothing passes",
        text: "Some evenings no stock forms the setup. The scan shows the market's state and what stopped each stock.",
      },
      {
        title: "Rule by rule",
        text: "It shows which stocks formed the setup and, for every stock left out, which rule stopped it and why.",
      },
      {
        title: "On the record",
        text: "Every setup has a timestamped record that cannot be changed, and every result can be reproduced.",
      },
    ],
  },
  {
    meets: [40, 60],
    cells: [
      {
        title: "More than a screener",
        text: "A screener gives you filters. TradeDSS gives you setups: complete methods, run every close, each with a record you can check.",
        wide: "lg:col-span-2",
      },
      {
        title: "Learn More",
        text: "Questions? Ask on the About page",
        href: "#/about",
      },
    ],
  },
];
// where the last row's divider meets the closing rule
const closing = [60];

// Until the element is half in view (`amount`), every animation inside it stands paused at its
// start.
function useReveal<T extends Element>(amount: "some" | number = 0.5) {
  const ref = useRef<T>(null);
  const seen = useInView(ref, { once: true, amount });
  return [ref, !seen && "[&_*]:[animation-play-state:paused]"] as const;
}

// A rule across the window, or between the guide lines when `inner`, a square centred wherever
// a line meets it.
function RowRule({
  meets = [],
  inner = false,
  className,
}: {
  meets?: number[];
  inner?: boolean;
  className?: string;
}) {
  // a px high, so any of it in view is half of it: a window that stops with the rule on its
  // edge, as one scrolled down to the cell above it can, still draws it in
  const [ref, paused] = useReveal<HTMLDivElement>("some");
  return (
    <div
      ref={ref}
      aria-hidden="true"
      className={cn("relative col-span-full h-px", paused, className)}
    >
      <Rule place={cn(rule.top, inner && "inset-x-(--gutter)")} delay={0} />
      {[
        "var(--gutter)",
        ...meets.map((x) => `${x}%`),
        "calc(100% - var(--gutter))",
      ].map((left, index) => (
        <span
          key={left}
          className={cn(
            square,
            "top-0 -translate-1/2",
            decoration,
            index > 0 && index <= meets.length && "max-lg:hidden",
          )}
          style={{ left, animationDelay: "500ms" }}
        />
      ))}
    </div>
  );
}

// A cell after its row's first takes the next column from lg, a divider on its left edge.
function Cell({
  title,
  text,
  wide,
  href,
  divided,
}: {
  title?: string | undefined;
  text: string;
  wide?: string | undefined;
  href?: string | undefined;
  divided: boolean;
}) {
  const [ref, paused] = useReveal<HTMLDivElement>();
  const words = (
    <Words
      start={500}
      step={25}
      words={[
        ...text.split(" "),
        ...(href
          ? [
              <ArrowRight
                key="arrow"
                aria-hidden="true"
                className="size-[1.25em] align-middle"
              />,
            ]
          : []),
      ]}
    />
  );
  return (
    <div
      ref={ref}
      className={cn(
        "relative col-start-2 px-4 py-10 transition hover:bg-foreground/5 motion-reduce:transition-none sm:px-8 sm:py-12",
        // a span resets the start, so the start is set again from lg
        divided ? "lg:col-start-auto" : "lg:col-start-2",
        wide,
        !title && "flex flex-col justify-center",
        paused,
      )}
    >
      {divided && <Rule place={cn(rule.left, "max-lg:hidden")} delay={0} />}
      {title && (
        <h3
          className={cn(
            tagline,
            fluidTypeFromLg,
            "mb-4 font-semibold [--fs:15.75]",
          )}
        >
          <Words start={250} step={75} words={title.split(" ")} />
        </h3>
      )}
      <p
        className={cn(
          "tracking-tight",
          fluidTypeFromLg,
          wide
            ? "text-lg leading-snug font-extralight [--fs:22.5]"
            : "text-sm leading-relaxed font-light [--fs:15.75]",
        )}
      >
        {href ? (
          // the link's box covers the cell, so a click anywhere in it follows the link
          <a
            href={href}
            className="after:absolute after:inset-0 focus-visible:outline-2 focus-visible:outline-ring"
          >
            {words}
          </a>
        ) : (
          words
        )}
      </p>
    </div>
  );
}

// On a phone the section is more than twice the window's height, so it is never half in view:
// its heading starts the guide lines instead.
export function Features() {
  const [heading, paused] = useReveal<HTMLHeadingElement>();
  return (
    <section
      lang="en"
      aria-labelledby="features"
      className={cn(
        "relative isolate pt-8 pb-32 sm:pt-24",
        gridSection,
        paused,
      )}
    >
      <Guides />
      <h2
        ref={heading}
        id="features"
        className={cn(
          tagline,
          fluidTypeFromLg,
          "px-8 pb-16 text-center font-semibold [--fs:15.75]",
        )}
      >
        <Words
          start={0}
          step={100}
          words={[<Flickering key="Features" word="Features" />]}
        />
      </h2>
      <div className="grid grid-cols-[var(--gutter)_1fr_var(--gutter)] lg:grid-cols-[var(--gutter)_repeat(3,1fr)_var(--gutter)]">
        {rows.map(({ meets, cells }, row) => (
          <Fragment key={row}>
            <RowRule meets={meets} inner={row > 0} />
            {cells.map((cell, index) => (
              <Fragment key={cell.text}>
                {index > 0 && <RowRule inner className="lg:hidden" />}
                <Cell {...cell} divided={index > 0} />
              </Fragment>
            ))}
          </Fragment>
        ))}
        <RowRule meets={closing} />
      </div>
    </section>
  );
}
