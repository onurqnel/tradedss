import { ChartNoAxesCombined } from "lucide-react";
import { MotionConfig, motion, useReducedMotion } from "motion/react";
import {
  useEffect,
  useId,
  useRef,
  useState,
  type ComponentPropsWithoutRef,
  type ComponentType,
  type ReactNode,
  type RefObject,
} from "react";

import { cn } from "@/lib/utils";

// The menu and the page's sheet, after the root layout of Tailwind Plus's "Studio" template
// (https://tailwindcss.com/plus/templates/studio, Tailwind Labs, Tailwind Plus licence). Every
// layer is motion `layout`, so text and corners never stretch in the layout animation; the
// corners' radius is a style, which motion corrects.

// The page's column, shared by the headers and the page below them (`App.tsx`).
export const column = "mx-auto max-w-6xl px-4 sm:px-8";

function XIcon(props: ComponentPropsWithoutRef<"svg">) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" {...props}>
      <path d="m5.636 4.223 14.142 14.142-1.414 1.414L4.222 5.637z" />
      <path d="M4.222 18.363 18.364 4.22l1.414 1.414L5.636 19.777z" />
    </svg>
  );
}

function MenuIcon(props: ComponentPropsWithoutRef<"svg">) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" {...props}>
      <path d="M2 6h20v2H2zM2 16h20v2H2z" />
    </svg>
  );
}

// The sheet has no colour of its own, so the strip's tint outside its two round corners is a
// band as high as their radius, right above the sheet and moving with it.
const tint = "color-mix(in oklab, var(--card) 35%, transparent)";
const corners = [
  `radial-gradient(circle at 100% 100%, transparent 40px, ${tint} 40px) left top / 40px 40px no-repeat`,
  `radial-gradient(circle at 0 100%, transparent 40px, ${tint} 40px) right top / 40px 40px no-repeat`,
].join(", ");

type LogoHover = [boolean, (hovered: boolean) => void];

// The mark fills from left to right while hovered in either header.
function Logo({ filled }: { filled: boolean }) {
  return (
    <span className="flex items-center gap-x-3 text-foreground">
      <span className="relative">
        <ChartNoAxesCombined className="size-8" />
        <ChartNoAxesCombined
          className={cn(
            "absolute inset-0 size-8 text-primary transition-[clip-path] duration-300 motion-reduce:transition-none",
            filled ? "[clip-path:inset(0)]" : "[clip-path:inset(0_100%_0_0)]",
          )}
        />
      </span>
      <span className="hidden text-xl font-semibold tracking-tight sm:block">
        TradeDSS
      </span>
    </span>
  );
}

function Header({
  panelId,
  icon: Icon,
  expanded,
  onToggle,
  toggleRef,
  logo: [logoHovered, setLogoHovered],
}: {
  panelId: string;
  icon: ComponentType<{ className?: string }>;
  expanded: boolean;
  onToggle: () => void;
  toggleRef: RefObject<HTMLButtonElement | null>;
  logo: LogoHover;
}) {
  return (
    <div className={column}>
      {/* the row reaches into the column's padding by the toggle's padding, so the toggle's
          icon ends on the column's edge while its round hit area stays inside the row, which
          `tests/screen.ts` would otherwise count as cut */}
      <div className="-mr-2.5 flex items-center justify-between">
        <a
          href="#/"
          aria-label="Home"
          onMouseEnter={() => setLogoHovered(true)}
          onMouseLeave={() => setLogoHovered(false)}
        >
          <Logo filled={logoHovered} />
        </a>
        <button
          ref={toggleRef}
          type="button"
          onClick={onToggle}
          aria-expanded={expanded}
          aria-controls={panelId}
          aria-label="Toggle navigation"
          className="group -my-2.5 rounded-full p-2.5 transition hover:bg-foreground/10"
        >
          <Icon className="size-6 fill-foreground group-hover:fill-foreground/80" />
        </button>
      </div>
    </div>
  );
}

// The lines between tabs are borders: gaps over a grey ground would show through the glass.
const tab =
  "px-4 py-10 even:border-t sm:px-0 sm:py-16 sm:odd:pr-16 sm:even:border-t-0 sm:even:border-l sm:even:pl-16";

function NavigationRow({ children }: { children: ReactNode }) {
  return (
    <div className="border-t">
      <div className="mx-auto max-w-6xl sm:px-8">
        <div className="grid grid-cols-1 sm:grid-cols-2">{children}</div>
      </div>
    </div>
  );
}

// The hover highlight reaches the window's edge on the tab's side: a box shadow far wider than
// the window, clipped above, below and on the column's side, so it neither widens the panel nor
// clips the focus ring (a screen-wide span would count as cut in `tests/screen.ts`). On its own
// address already the hash does not change, so the click scrolls to the section itself, once
// the menu has closed.
function NavigationItem({
  href,
  children,
}: {
  href: string;
  children: ReactNode;
}) {
  return (
    <a
      href={href}
      onClick={() => {
        const section = new URLSearchParams(href.split("?")[1]).get("bolum");
        if (section && window.location.hash === href)
          setTimeout(() => document.getElementById(section)?.scrollIntoView());
      }}
      className={cn(
        tab,
        "shadow-[0_0_0_100vmax_transparent] transition odd:[clip-path:inset(0_0_0_-100vmax)] even:[clip-path:inset(0_-100vmax_0_0)] hover:bg-foreground/5 hover:shadow-[0_0_0_100vmax_color-mix(in_oklab,var(--foreground)_5%,transparent)] focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring",
      )}
    >
      {children}
    </a>
  );
}

function Navigation() {
  return (
    <nav
      aria-label="Bölümler"
      className="text-[2.5rem]/12 font-medium tracking-tight text-foreground"
    >
      <NavigationRow>
        <NavigationItem href="#/evening?bolum=sonuc">Results</NavigationItem>
        <NavigationItem href="#/evening?bolum=enstrumanlar">
          Stocks
        </NavigationItem>
      </NavigationRow>
      <NavigationRow>
        <NavigationItem href="#/history">History</NavigationItem>
        <div className={tab}>Watchlist</div>
      </NavigationRow>
    </nav>
  );
}

function Sheet({ logo, children }: { logo: LogoHover; children: ReactNode }) {
  const panelId = useId();
  const [expanded, setExpanded] = useState(false);
  // only a toggle animates; a mount, a remount and a link's close are instant
  const [isTransitioning, setIsTransitioning] = useState(false);
  const openRef = useRef<HTMLButtonElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const shouldReduceMotion = useReducedMotion();

  // A link closes the menu at once: one to another view remounts it anyway, and one to this
  // view, or to one of its sections, may not change the address at all.
  useEffect(() => {
    function onClick(event: MouseEvent) {
      if (event.target instanceof Element && event.target.closest("a")) {
        setIsTransitioning(false);
        setExpanded(false);
      }
    }
    window.addEventListener("click", onClick);
    return () => window.removeEventListener("click", onClick);
  }, []);

  function toggle(focus: RefObject<HTMLButtonElement | null>) {
    setIsTransitioning(true);
    setExpanded((expanded) => !expanded);
    window.setTimeout(() => focus.current?.focus({ preventScroll: true }));
  }

  return (
    <MotionConfig
      {...(shouldReduceMotion || !isTransitioning
        ? { transition: { duration: 0 } }
        : {})}
    >
      <header>
        {/* the glass panel would show this header through it, blurred: it fades out as the
            panel opens, and back in as it closes */}
        <motion.div
          animate={{ opacity: expanded ? 0 : 1 }}
          className="absolute inset-x-0 top-2 z-40 pt-14"
          aria-hidden={expanded || undefined}
          inert={expanded || undefined}
        >
          <Header
            panelId={panelId}
            icon={MenuIcon}
            toggleRef={openRef}
            expanded={expanded}
            onToggle={() => toggle(closeRef)}
            logo={logo}
          />
        </motion.div>

        <motion.div
          layout
          id={panelId}
          style={{ height: expanded ? "auto" : "0.5rem" }}
          className="glass relative z-50 overflow-hidden pt-2"
          aria-hidden={!expanded || undefined}
          inert={!expanded || undefined}
        >
          <motion.div layout>
            <div className="pt-14 pb-16">
              <Header
                panelId={panelId}
                icon={XIcon}
                toggleRef={closeRef}
                expanded={expanded}
                onToggle={() => toggle(openRef)}
                logo={logo}
              />
            </div>
            <Navigation />
          </motion.div>
        </motion.div>
      </header>

      <motion.div
        layout
        className="-mb-10 h-10"
        style={{ background: corners }}
      />
      <motion.div
        layout
        style={{ borderTopLeftRadius: 40, borderTopRightRadius: 40 }}
        className="relative flex flex-auto overflow-hidden pt-14"
      >
        <motion.div layout className="relative flex w-full flex-col pt-9">
          {children}
        </motion.div>
      </motion.div>
    </MotionConfig>
  );
}

// `path`, the view's address without its query, remounts the menu closed on a new view; the
// logo's hover lives above it, so a remount keeps it.
export function MenuLayout({
  path,
  children,
}: {
  path: string | undefined;
  children: ReactNode;
}) {
  const [logoHovered, setLogoHovered] = useState(false);
  return (
    <div className="flex min-h-svh flex-col">
      <Sheet key={path} logo={[logoHovered, setLogoHovered]}>
        {children}
      </Sheet>
    </div>
  );
}
