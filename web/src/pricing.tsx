import { cn } from "@/lib/utils";

import { decoration, Flickering, lines, tagline, Words } from "./landing";

// The pricing section below the features: the two plans side by side in the menu's ruled grid
// (`menu.tsx`), one feature a row across both plans (a subgrid, so a wrapped line keeps the rows
// level), Pro marked by the hero's small squares on its four corners.

const plans = [
  {
    name: "Free",
    note: "No card needed",
    action: "Start free",
    // [text, included]
    features: [
      ["Evening list, a close late", true],
      ["Why-not funnel, gate by gate", true],
      ["Public forward record", true],
      ["Published setups", true],
      ["No evening email", false],
      ["No chat", false],
    ],
  },
  {
    name: "Pro",
    note: "Price to come",
    action: "Start the trial",
    features: [
      ["Evening list at every close", true],
      ["Why-not funnel, gate by gate", true],
      ["Public forward record", true],
      ["Compare and fork setups", true],
      ["Evening email", true],
      ["Chat, monthly allowance", true],
    ],
  },
] as const;

// the Free column's text starts on the column's edge and Pro's on the divider's far side, as
// the menu's tabs do; on a phone and from lg the plans sit between the outer guide lines, and
// each column's text starts as far in from the line on its left
export const pad = [
  "px-4 sm:pr-16 sm:pl-0 lg:pr-8 lg:pl-16",
  "px-4 sm:pr-0 sm:pl-16 lg:pr-8",
];
// the hero's vertical guide lines
const guides = lines.filter(([x1, , x2]) => x1 === x2);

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

export function Guides() {
  return (
    <svg
      aria-hidden="true"
      className={cn(
        "pointer-events-none absolute inset-0 -z-10 size-full",
        decoration,
      )}
    >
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
    </svg>
  );
}

export function Pricing() {
  return (
    <section
      lang="en"
      aria-label="Pricing"
      className="relative isolate flex flex-col gap-10 pb-16"
    >
      <Guides />
      <div className="px-8 text-center">
        <p className={cn(tagline, "mb-6 font-semibold")}>
          <Words
            start={0}
            step={100}
            words={[<Flickering key="Pricing" word="Pricing" />]}
          />
        </p>
        <h2 className="text-2xl leading-tight font-extralight tracking-tight text-balance md:text-4xl">
          <Words
            start={800}
            step={75}
            words={"Pro at every move.".split(" ")}
          />
        </h2>
      </div>

      <div className="relative">
        <Rule place={rule.top} delay={250} />
        <Rule place={rule.bottom} delay={1500} />
        <div className="mx-[20%] grid max-w-6xl sm:mx-auto sm:grid-cols-2 sm:px-8 lg:mx-[20%] lg:max-w-none lg:px-0">
          {plans.map((plan, index) => (
            <section
              key={plan.name}
              aria-labelledby={`plan-${plan.name}`}
              className="relative row-span-8 grid grid-rows-subgrid"
            >
              {index === 1 && (
                <>
                  <Rule place={cn(rule.top, "sm:hidden")} delay={500} />
                  <Rule place={cn(rule.left, "max-sm:hidden")} delay={500} />
                  {corners.map((place, corner) => (
                    <span
                      key={place}
                      aria-hidden="true"
                      className={cn(
                        square,
                        "hidden sm:block",
                        place,
                        decoration,
                      )}
                      style={{ animationDelay: `${2000 + corner * 100}ms` }}
                    />
                  ))}
                </>
              )}
              <div className={cn(pad[index], "py-10 sm:py-16")}>
                <h3
                  id={`plan-${plan.name}`}
                  className="text-3xl font-medium tracking-tight sm:text-[2.5rem]/12"
                >
                  <Words start={1400} step={0} words={[plan.name]} />
                </h3>
                <p className={cn(tagline, "mt-3")}>
                  <Words start={1600} step={50} words={plan.note.split(" ")} />
                </p>
              </div>
              <ul className="row-span-6 grid grid-rows-subgrid">
                {plan.features.map(([text, included], row) => (
                  <li
                    key={text}
                    className={cn(
                      pad[index],
                      "relative flex items-center gap-3 py-4 text-xs sm:gap-4 sm:text-sm",
                      !included && "text-muted-foreground/60",
                    )}
                  >
                    <Rule place={rule.top} delay={750 + row * 100} />
                    <span
                      aria-hidden="true"
                      className={cn(
                        "size-1.5 shrink-0 animate-word-appear motion-reduce:animate-none",
                        included
                          ? cn("bg-current", index === 1 && decoration)
                          : "border border-current",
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
              <a
                href="#/login"
                className="relative px-4 py-8 text-center text-base font-medium tracking-tight transition sm:text-xl hover:bg-foreground/5 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring"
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
            </section>
          ))}
        </div>
      </div>
    </section>
  );
}
