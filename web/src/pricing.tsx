import { cn } from "@/lib/utils";

import {
  betweenGuides,
  decoration,
  Flickering,
  fluidTypeFromLg,
  gridSection,
  GuideLine,
  tagline,
  Words,
} from "./landing";

// The pricing section below the features: from lg the two plans side by side in the menu's
// ruled grid (`menu.tsx`), one feature a row across both plans (a subgrid, so a wrapped line
// keeps the rows level), Pro marked by the hero's small squares on its four corners; below lg
// one plan above the other between the guide lines.

const plans = [
  {
    name: "Free",
    note: "No card needed",
    action: "Start free",
    href: "#/login",
    // [text, included]; "to come" waits for sign-up to open
    features: [
      ["Evening result at every close", true],
      ["Why-not funnel, gate by gate", true],
      ["Public forward record", true],
      ["Published setups", true],
      ["Evening email, to come", false],
      ["Your watchlist, to come", false],
    ],
  },
  {
    // not on sale yet: no `href`, so its action is a line of text
    name: "Pro",
    note: "Price to come",
    action: "Not open yet",
    features: [
      ["Evening result at every close", true],
      ["Why-not funnel, gate by gate", true],
      ["Watchlist and evening email", true],
      ["Alerts on your watchlist", true],
      ["Your watchlist's history", true],
      ["Chat, monthly allowance", true],
    ],
  },
] as const;

// a plan's action, the last row of its column
const action =
  "relative px-4 py-8 text-center text-base font-medium tracking-tight max-sm:col-span-full sm:text-xl [--fs:22.5]";

// a column's text in this grid and the Account page's: from lg each column's starts as far in
// from the line on its left as the other's
export const inset = "px-4 sm:px-8 lg:pl-16";

// The small square that marks where two lines meet, on every section of the landing.
export const square =
  "absolute size-0.5 animate-word-appear bg-current/30 motion-reduce:animate-none";

// the left ones centred on the crossings of the lines, the right ones ending on the card's
// edge, inside its box (`tests/screen.ts`)
const corners = [
  "top-0 left-0 -translate-1/2",
  "top-0 right-0 -translate-y-1/2",
  "bottom-0 left-0 -translate-x-1/2 translate-y-1/2",
  "bottom-0 right-0 translate-y-1/2",
];

// The grid's lines draw themselves in as the hero's guide lines do: the top first, then the
// divider, the rows downwards and the bottom last.
export const rule = {
  top: "inset-x-0 top-0 h-px origin-left animate-draw-x",
  bottom: "inset-x-0 bottom-0 h-px origin-left animate-draw-x",
  left: "inset-y-0 left-0 w-px origin-top animate-draw-y",
};

export function Rule({ place, delay }: { place: string; delay: number }) {
  return (
    <span
      aria-hidden="true"
      className={cn("absolute bg-border motion-reduce:animate-none", place)}
      style={{ animationDelay: `${delay}ms` }}
    />
  );
}

// the hero's vertical guide lines, down the section
export function Guides() {
  return (
    <svg
      aria-hidden="true"
      className={cn("pointer-events-none -z-10", betweenGuides, decoration)}
    >
      {["0", "100%"].map((x, index) => (
        <GuideLine
          key={x}
          x1={x}
          y1="0"
          x2={x}
          y2="100%"
          delay={250 + index * 250}
        />
      ))}
    </svg>
  );
}

export function Pricing() {
  return (
    <section
      lang="en"
      aria-label="Pricing"
      className={cn("relative isolate flex flex-col gap-10 pb-16", gridSection)}
    >
      <Guides />
      <div className="mx-(--gutter) px-4 text-center">
        <p
          className={cn(
            tagline,
            fluidTypeFromLg,
            "mb-6 font-semibold [--fs:15.75]",
          )}
        >
          <Words
            start={0}
            step={100}
            words={[<Flickering key="Pricing" word="Pricing" />]}
          />
        </p>
        <h2
          className={cn(
            fluidTypeFromLg,
            "text-2xl leading-tight font-extralight tracking-tight text-balance md:text-4xl [--fs:40.5]",
          )}
        >
          <Words
            start={800}
            step={75}
            words={"Free at every close.".split(" ")}
          />
        </h2>
      </div>

      <div className="relative">
        <Rule place={rule.top} delay={250} />
        <Rule place={rule.bottom} delay={1500} />
        <div className="mx-(--gutter) grid lg:grid-cols-2">
          {plans.map((plan, index) => (
            <section
              key={plan.name}
              aria-labelledby={`plan-${plan.name}`}
              // on a phone a block in the middle of the cell, at least 2rem in from either side:
              // the heading over the bullets and the features beside them, each row's in the
              // columns all rows share (a subgrid), so the widest feature sets the block's width
              className="relative row-span-8 grid grid-rows-subgrid max-sm:grid-cols-[minmax(1.25rem,1fr)_auto_auto_minmax(1.25rem,1fr)] max-sm:gap-x-3"
            >
              {index === 1 && (
                <>
                  <Rule place={cn(rule.top, "lg:hidden")} delay={500} />
                  <Rule place={cn(rule.left, "max-lg:hidden")} delay={500} />
                  {corners.map((place, corner) => (
                    <span
                      key={place}
                      aria-hidden="true"
                      className={cn(
                        square,
                        "hidden lg:block",
                        place,
                        decoration,
                      )}
                      style={{ animationDelay: `${2000 + corner * 100}ms` }}
                    />
                  ))}
                </>
              )}
              <div
                className={cn(
                  inset,
                  "py-10 max-sm:col-[2/4] max-sm:px-0 sm:py-16",
                )}
              >
                <h3
                  id={`plan-${plan.name}`}
                  className={cn(
                    fluidTypeFromLg,
                    "text-3xl font-medium tracking-tight sm:text-[2.5rem]/12 [--fs:45]",
                  )}
                >
                  <Words start={1400} step={0} words={[plan.name]} />
                </h3>
                <p
                  className={cn(tagline, fluidTypeFromLg, "mt-3 [--fs:15.75]")}
                >
                  <Words start={1600} step={50} words={plan.note.split(" ")} />
                </p>
              </div>
              <ul className="row-span-6 grid grid-rows-subgrid max-sm:col-span-full max-sm:grid-cols-subgrid">
                {plan.features.map(([text, included], row) => (
                  <li
                    key={text}
                    className={cn(
                      inset,
                      fluidTypeFromLg,
                      "relative flex items-center gap-3 py-4 text-xs max-sm:col-span-full max-sm:grid max-sm:grid-cols-subgrid max-sm:px-0 sm:gap-4 sm:text-sm [--fs:15.75]",
                      !included && "text-muted-foreground/60",
                    )}
                  >
                    <Rule place={rule.top} delay={750 + row * 100} />
                    <span
                      aria-hidden="true"
                      className={cn(
                        "size-1.5 shrink-0 animate-word-appear motion-reduce:animate-none max-sm:col-start-2",
                        decoration,
                        included ? "bg-current" : "border border-current",
                      )}
                      style={{ animationDelay: `${1700 + row * 100}ms` }}
                    />
                    {/* one flex item, so the words keep their spaces */}
                    <span>
                      <Words
                        start={1700 + row * 100}
                        step={30}
                        words={text.split(" ")}
                      />
                    </span>
                  </li>
                ))}
              </ul>
              {"href" in plan ? (
                <a
                  href={plan.href}
                  className={cn(
                    fluidTypeFromLg,
                    action,
                    "transition hover:bg-foreground/5 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring",
                  )}
                >
                  <Rule
                    place={rule.top}
                    delay={750 + plan.features.length * 100}
                  />
                  <Words
                    start={1700 + plan.features.length * 100}
                    step={75}
                    words={[
                      ...plan.action
                        .split(" ")
                        .map((word) => <Flickering key={word} word={word} />),
                      "→",
                    ]}
                  />
                </a>
              ) : (
                <p
                  className={cn(
                    fluidTypeFromLg,
                    action,
                    "text-muted-foreground",
                  )}
                >
                  <Rule
                    place={rule.top}
                    delay={750 + plan.features.length * 100}
                  />
                  <Words
                    start={1700 + plan.features.length * 100}
                    step={75}
                    words={plan.action.split(" ")}
                  />
                </p>
              )}
            </section>
          ))}
        </div>
      </div>
    </section>
  );
}
