import { useId, useState } from "react";

import { cn } from "@/lib/utils";

import {
  decoration,
  Flickering,
  fluidTypeFromLg,
  gridSection,
  tagline,
  Words,
} from "./landing";
import { useCheckedForm } from "./login";
import { Guides, rule, Rule, square } from "./pricing";

// The contact form below the pricing: the features' grid (`features.tsx`), one field a row
// between the hero's guide lines, the first rule across the window and the others from one guide
// line to the other, with the pricing grid's small square wherever a line meets one, from lg a
// divider between the labels and the fields; the guide lines end on the last rule. The rules
// frame the field in use: the two beside it light up and their squares turn a quarter. Messages
// are not open yet: a valid submit says so, and nothing typed is sent or kept.

const fields = [
  {
    name: "name",
    label: "Name",
    type: "text",
    autoComplete: "name",
    missing: "Enter your name.",
  },
  {
    name: "email",
    label: "Email",
    type: "email",
    autoComplete: "email",
    missing: "Enter your email address.",
  },
  { name: "message", label: "Message", missing: "Write your message." },
] as const;

const notice = "Messages are not open yet. Nothing was sent.";

// When rule `index` draws in, in ms after the section mounts: the top one first, as the
// pricing grid's, then the rest downwards.
const drawn = (index: number) => (index === 0 ? 250 : 750 + index * 100);

// A rule between the guide lines, the first across the window, lit beside the field in use; its
// squares on the guide lines and, from lg, on the divider at 40% of the window.
function Line({
  index,
  divided,
  lit,
}: {
  index: number;
  divided: boolean;
  lit: boolean;
}) {
  return (
    <div
      aria-hidden="true"
      className={cn("relative col-span-full h-px", decoration)}
    >
      <Rule
        place={cn(
          rule.top,
          index > 0 && "inset-x-(--gutter)",
          "transition-colors duration-500 motion-reduce:transition-none",
          lit && "bg-current/50",
        )}
        delay={drawn(index)}
      />
      {[
        "var(--gutter)",
        ...(divided ? ["40%"] : []),
        "calc(100% - var(--gutter))",
      ].map((left) => (
        <span
          key={left}
          className={cn(
            square,
            "top-0 -translate-1/2 transition-[rotate,background-color] duration-500 motion-reduce:transition-none",
            lit && "rotate-90 bg-current",
            left === "40%" && "max-lg:hidden",
          )}
          style={{ left, animationDelay: `${drawn(index) + 500}ms` }}
        />
      ))}
    </div>
  );
}

// Moving from one field to the next, the blur and the focus land in one task, so the shared
// rule never paints unlit in between.
type Focus = { onFocus: () => void; onBlur: () => void };

// A field's row: its label, and right of the divider from lg, what is wrong once a submit has
// found it wanting, and its box. The message box grows with its text, the rules below with it.
function Field({
  field,
  row,
  error,
  inUse,
  focus,
}: {
  field: (typeof fields)[number];
  row: number;
  error: string | undefined;
  inUse: boolean;
  focus: Focus;
}) {
  const id = useId();
  const box = {
    ...focus,
    id,
    name: field.name,
    required: true,
    "data-missing": field.missing,
    "aria-invalid": error !== undefined,
    "aria-describedby": error === undefined ? undefined : `${id}-error`,
    className: cn(
      fluidTypeFromLg,
      "block w-full animate-word-appear px-8 pt-3 pb-6 text-base font-light outline-none motion-reduce:animate-none sm:text-lg lg:py-8 [--fs:20.25]",
    ),
    style: { animationDelay: `${1350 + row * 100}ms` },
  };
  return (
    <div className="relative col-start-2 grid transition hover:bg-foreground/5 focus-within:outline-2 motion-reduce:transition-none focus-within:-outline-offset-2 focus-within:outline-ring lg:col-end-4 lg:grid-cols-subgrid">
      <label
        htmlFor={id}
        className={cn(
          tagline,
          fluidTypeFromLg,
          "px-8 pt-6 lg:py-8 lg:leading-7 [--fs:15.75]",
        )}
      >
        <Words start={1300 + row * 100} step={0} words={[field.label]} />
      </label>
      <div className="relative">
        <Rule
          place={cn(
            rule.left,
            "transition-colors duration-500 max-lg:hidden motion-reduce:transition-none",
            inUse && cn("bg-current/50", decoration),
          )}
          delay={500}
        />
        {error !== undefined && (
          <p
            id={`${id}-error`}
            className={cn(
              fluidTypeFromLg,
              "flex items-center gap-3 px-8 pt-3 text-xs sm:text-sm lg:pt-8 [--fs:15.75]",
            )}
          >
            <span
              aria-hidden="true"
              className={cn("size-1.5 shrink-0 bg-current", decoration)}
            />
            {error}
          </p>
        )}
        {field.name === "message" ? (
          <textarea
            {...box}
            className={cn(
              box.className,
              "max-h-[12lh] min-h-[5lh] resize-none field-sizing-content",
            )}
          />
        ) : (
          <input
            {...box}
            type={field.type}
            autoComplete={field.autoComplete}
            placeholder={
              field.type === "email" ? "name@example.com" : undefined
            }
          />
        )}
      </div>
    </div>
  );
}

export function Contact() {
  const heading = useId();
  const { errors, sent, form } = useCheckedForm();
  // the row whose field has the focus, the send row last
  const [inUse, setInUse] = useState<number | null>(null);
  const send = fields.length;
  const lit = (index: number) => inUse === index || inUse === index - 1;
  const focus = (row: number) => ({
    onFocus: () => setInUse(row),
    onBlur: () => setInUse(null),
  });
  return (
    <section
      lang="en"
      aria-label="Contact"
      // the space below is a margin, outside the guide lines' box
      className={cn(
        "relative isolate mb-32 flex flex-col gap-10 pt-16",
        gridSection,
      )}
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
            words={[<Flickering key="Contact" word="Contact" />]}
          />
        </p>
        <h2
          id={heading}
          className={cn(
            fluidTypeFromLg,
            "text-2xl leading-tight font-extralight tracking-tight text-balance md:text-4xl [--fs:40.5]",
          )}
        >
          <Words
            start={800}
            step={75}
            words={"Question before the close?".split(" ")}
          />
        </h2>
      </div>

      <form
        {...form}
        aria-labelledby={heading}
        className="grid grid-cols-[var(--gutter)_1fr_var(--gutter)] lg:grid-cols-[var(--gutter)_1fr_2fr_var(--gutter)]"
      >
        {fields.flatMap((field, row) => [
          <Line key={row} index={row} divided lit={lit(row)} />,
          <Field
            key={field.name}
            field={field}
            row={row}
            error={errors[field.name]}
            inUse={inUse === row}
            focus={focus(row)}
          />,
        ])}
        <Line index={send} divided lit={lit(send)} />
        <div className="col-start-2 lg:col-end-4">
          <button
            {...focus(send)}
            type="submit"
            className={cn(
              fluidTypeFromLg,
              "relative w-full cursor-pointer p-8 text-center text-base font-medium tracking-tight transition hover:bg-foreground/5 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring sm:text-xl [--fs:22.5]",
            )}
          >
            <Words
              start={1300 + send * 100}
              step={75}
              words={[<Flickering key="Send" word="Send" />, "→"]}
            />
          </button>
          {/* a status region, always in the page, so a screen reader announces the notice when
              it appears */}
          <output
            className={cn(
              tagline,
              fluidTypeFromLg,
              "block px-8 text-center [--fs:15.75]",
              sent && "pb-8",
            )}
          >
            {sent && <Words start={0} step={50} words={notice.split(" ")} />}
          </output>
        </div>
        <Line index={send + 1} divided={false} lit={lit(send + 1)} />
      </form>
    </section>
  );
}
