import { cn } from "@/lib/utils";

import { Flickering, tagline, Words } from "./landing";
import { Guides } from "./pricing";

// The terms page, its text to come: the heading alone between the hero's guide lines.
export function Terms() {
  return (
    <main
      lang="en"
      className="relative isolate flex min-h-svh flex-col justify-center px-8 pt-32 pb-16 text-center"
    >
      <Guides />
      <h1 className={cn(tagline, "font-semibold")}>
        <Words
          start={0}
          step={100}
          words={[<Flickering key="Terms" word="Terms" />]}
        />
      </h1>
    </main>
  );
}
