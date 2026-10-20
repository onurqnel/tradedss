import { useInView } from "motion/react";
import { Fragment, useRef } from "react";

import { cn } from "@/lib/utils";

import { decoration, Flickering, tagline, Words } from "./landing";
import { Guides, rule, Rule } from "./pricing";

// The features below the hero, after Ruixen UI's "Bento Cards" on 21st.dev (pasted without a URL
// or licence), with none of its text: its cards are cells of one grid between the hero's guide
// lines, ruled by the pricing grid's lines (`pricing.tsx`), each rule across the window as the
// hero's lines run, and where the original puts a plus on each card's corners, the Get started
// frame's cross (`landing.tsx`) marks where two lines meet. Each part draws in once half in view.

// The rows of the grid from lg: its columns are the gutters outside the guide lines and three
// between them. A wide cell starts its row and ends on the grid line `wide` names, its text set
// larger. `meets` lists where a divider meets the rule above the row there, in % of the width;
// the guide lines meet every rule at 20 and 80. Below lg the cells stack between the guide lines.
const rows: {
  meets: number[];
  cells: { title: string; text: string; wide?: string }[];
}[] = [
  {
    meets: [60],
    cells: [
      {
        title: "Every market close",
        text: "TradeDSS runs US stocks through the rules of the setup you choose.",
        wide: "lg:col-end-4",
      },
      {
        title: "Rule by rule",
        text: "It shows which stocks formed the setup and, for every stock left out, which rule stopped it and why.",
      },
    ],
  },
  {
    meets: [40, 60],
    cells: [
      {
        title: "On the record",
        text: "Every result can be reproduced, and every setup has a timestamped record that cannot be changed.",
      },
      {
        title: "The library",
        text: "Access proven setups and compare them on the same engine, with the same data.",
      },
      {
        title: "Your setup",
        text: "Publish and sell your own setup, or compare it with the others.",
      },
    ],
  },
  {
    meets: [40, 60],
    cells: [
      {
        title: "Not advice",
        text: "It places no orders and makes up no data: decision support, not investment advice.",
        wide: "lg:col-end-5",
      },
    ],
  },
];

// Until the element is half in view, every animation inside it stands paused at its start.
function useReveal<T extends Element>() {
  const ref = useRef<T>(null);
  const seen = useInView(ref, { once: true, amount: 0.5 });
  return [ref, !seen && "[&_*]:[animation-play-state:paused]"] as const;
}

// A rule across the window, a cross centred wherever a line meets it.
function RowRule({
  meets = [],
  className,
}: {
  meets?: number[];
  className?: string;
}) {
  const [ref, paused] = useReveal<HTMLDivElement>();
  return (
    <div
      ref={ref}
      aria-hidden="true"
      className={cn("relative col-span-full h-px", paused, className)}
    >
      <Rule place={rule.top} delay={0} />
      {[20, ...meets, 80].map((x) => (
        <svg
          key={x}
          viewBox="0 0 17 17"
          className={cn(
            "absolute -top-2 -ml-2 size-4.25 animate-word-appear fill-current/40 motion-reduce:animate-none",
            decoration,
            meets.includes(x) && "max-lg:hidden",
          )}
          style={{ left: `${x}%`, animationDelay: "500ms" }}
        >
          <path d="M8 0h1v8h8v1H9v8H8V9H0V8h8z" />
        </svg>
      ))}
    </div>
  );
}

// A cell after its row's first takes the next column from lg, a divider on its left edge.
function Cell({
  title,
  text,
  wide,
  divided,
}: {
  title: string;
  text: string;
  wide?: string | undefined;
  divided: boolean;
}) {
  const [ref, paused] = useReveal<HTMLDivElement>();
  return (
    <div
      ref={ref}
      className={cn(
        "relative col-start-2 px-4 py-10 sm:px-8 sm:py-12",
        divided && "lg:col-start-auto",
        wide,
        paused,
      )}
    >
      {divided && <Rule place={cn(rule.left, "max-lg:hidden")} delay={0} />}
      <h3 className={cn(tagline, "font-semibold")}>
        <Words start={250} step={75} words={title.split(" ")} />
      </h3>
      <p
        className={cn(
          "mt-4 tracking-tight",
          wide
            ? "text-xl leading-snug font-extralight md:text-2xl lg:text-3xl"
            : "text-sm leading-relaxed font-light",
        )}
      >
        <Words start={500} step={25} words={text.split(" ")} />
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
      className={cn("relative isolate pt-24 pb-32", paused)}
    >
      <Guides />
      <h2
        ref={heading}
        id="features"
        className={cn(tagline, "px-8 pb-16 text-center font-semibold")}
      >
        <Words
          start={0}
          step={100}
          words={[<Flickering key="Features" word="Features" />]}
        />
      </h2>
      <div className="grid grid-cols-[20%_1fr_20%] lg:grid-cols-[20%_repeat(3,1fr)_20%]">
        {rows.map(({ meets, cells }, row) => (
          <Fragment key={row}>
            <RowRule meets={meets} />
            {cells.map((cell, index) => (
              <Fragment key={cell.title}>
                {index > 0 && <RowRule className="lg:hidden" />}
                <Cell {...cell} divided={index > 0} />
              </Fragment>
            ))}
          </Fragment>
        ))}
        <RowRule />
      </div>
    </section>
  );
}
