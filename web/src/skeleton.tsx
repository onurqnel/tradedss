import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

import { column } from "./menu";
import { inset } from "./pricing";

// The pages' shapes while a production build waits for the API's first answer: blocks without a
// word or number, the words for a screen reader alone.

function Block({ className }: { className: string }) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "block max-w-full animate-pulse rounded-md bg-foreground/10 motion-reduce:animate-none",
        className,
      )}
    />
  );
}

// The evening view's: the Log out control and the candidates table; the rules card's blocks are
// out while the evening pipeline is (`App.tsx`).
export function DashboardSkeleton() {
  return (
    <output
      aria-busy="true"
      className={`${column} flex w-full flex-col gap-6 pt-6 pb-8 sm:pb-10`}
    >
      <span className="sr-only">Loading your evenings</span>
      <Block className="h-9 w-24 self-end" />
      {/* <Card>
        <CardContent className="flex flex-col gap-4">
          <Block className="h-4 w-48" />
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {[0, 1, 2, 3, 4, 5].map((step) => (
              <Block key={step} className="h-24" />
            ))}
          </div>
        </CardContent>
      </Card> */}
      <Card>
        <CardContent className="flex flex-col gap-3">
          <Block className="h-5 w-32" />
          {[0, 1, 2, 3, 4].map((row) => (
            <Block key={row} className="h-8" />
          ))}
        </CardContent>
      </Card>
    </output>
  );
}

// The Login page's: its heading over the ruled grid, the form's title left of the divider and
// its fields right of it (`login.tsx`).
export function SignInSkeleton() {
  return (
    <output
      aria-busy="true"
      className="-mt-23 flex min-h-svh flex-col justify-center gap-10 pt-32 pb-16"
    >
      <span className="sr-only">Loading sign-in</span>
      <div className="mx-(--gutter) flex flex-col items-center gap-6 px-4">
        <Block className="h-4 w-24" />
        <Block className="h-8 w-full max-w-md" />
      </div>
      <div className="border-y">
        <div className="mx-(--gutter) grid lg:grid-cols-2">
          <div className={cn(inset, "flex flex-col gap-3 py-10 sm:py-16")}>
            <Block className="h-10 w-40" />
            <Block className="h-4 w-32" />
            <Block className="mt-10 h-6 w-48" />
          </div>
          <div className="max-lg:border-t lg:border-l">
            {[0, 1].map((field) => (
              <div
                key={field}
                className={cn(inset, "flex flex-col gap-3 border-b py-6")}
              >
                <Block className="h-4 w-20" />
                <Block className="h-6 w-full" />
              </div>
            ))}
            <div className={cn(inset, "py-8")}>
              <Block className="h-7 w-28" />
            </div>
          </div>
        </div>
      </div>
    </output>
  );
}
