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
// (https://tailwindcss.com/plus/templates/studio, Tailwind Labs, Tailwind Plus licence; the
// owner's download, 2026-10-18), on every view, the landing hero's too: a strip over a sheet
// with round top corners, a header floating on the sheet, and a toggle that pulls the sheet
// down to show a panel of links behind it, in motion's layout animation (every layer
// `layout`, so text and corners never stretch; the corners' radius a style motion corrects).
// The strip and the panel are the landing footer's glass in place of Studio's black, so the
// panel's header, standing where the floating one was, keeps its colours (the owner, the same
// day). A link closes
// the menu at once, any view's address remounting it closed (`key`), and under reduced motion
// nothing moves. Studio's "Contact us" pill, offices, social links and grid pattern are left
// out, and its hover highlight bleeding to the window's edges is a clipped box shadow in place
// of a screen-wide span, which `tests/screen.ts` would count as cut content.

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

// The strip's glass tint behind the sheet's round corners, where Studio's page is black. The
// page here has no colour of its own, so the Aurora shows through the sheet; a band as high as
// the corners' radius, right above the sheet and moving with it, paints only what lies outside
// the two corners.
const tint = "color-mix(in oklab, var(--card) 35%, transparent)";
const corners = [
  `radial-gradient(circle at 100% 100%, transparent 40px, ${tint} 40px) left top / 40px 40px no-repeat`,
  `radial-gradient(circle at 0 100%, transparent 40px, ${tint} 40px) right top / 40px 40px no-repeat`,
].join(", ");

type LogoHover = [boolean, (hovered: boolean) => void];

// The app's mark and, from Tailwind's sm up, its name. Hovered in either header, the mark
// fills with the accent colour from left to right, as Studio's logomark fills.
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
          icon ends on the column's edge, as Studio's, while its round hit area stays inside
          the row, which `tests/screen.ts` would otherwise count as cut */}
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

// A tab's box, two to a row from Tailwind's sm up and one under the other on a phone, a 1 px
// line between them. Studio draws its lines as gaps between black boxes over a grey ground,
// which the glass would show through; here they are borders.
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

// A tab leading to `href`, highlighted on hover out to the window's edge on its side: a box
// shadow far wider than the window, clipped above, below and on the column's side, which
// neither widens the panel nor clips the focus ring drawn inside the tab. A section's tab
// scrolls it into view (`views.tsx`); on that address already the hash does not change, so
// the click scrolls, once the menu has closed.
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
        {/* a placeholder filling the grid, not a link (the owner, 2026-10-18) */}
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
        {/* the glass panel would show this header through it, blurred, where Studio's black
            hides it: it fades out as the panel opens, and back in as it closes */}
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
      {/* the sheet, with no colour of its own: the page's Aurora is its ground and the glass
          cards stand on it, as before the menu (the owner, 2026-10-18) */}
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

// The menu over the page; `path`, the view's address without its query, remounts it closed
// on a new view, the logo's hover held above that.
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
