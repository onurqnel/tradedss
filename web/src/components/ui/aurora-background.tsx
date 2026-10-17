// Aurora background, after Aceternity UI's "Aurora Background" (Manu Arora) as served
// by 21st.dev; pasted by the owner, ported to Tailwind v4 theme variables. Decorative only:
// a fixed layer behind the page that ignores the pointer and stops under reduced motion.
export function AuroraBackground() {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed -inset-[10px] -z-10 [mask-image:radial-gradient(ellipse_at_100%_0%,black_10%,transparent_70%)] [background-image:var(--white-gradient),var(--aurora)] [background-size:300%,_200%] [background-position:50%_50%,50%_50%] opacity-50 blur-[10px] invert will-change-transform [--aurora:repeating-linear-gradient(100deg,var(--color-blue-500)_10%,var(--color-indigo-300)_15%,var(--color-blue-300)_20%,var(--color-violet-200)_25%,var(--color-blue-400)_30%)] [--dark-gradient:repeating-linear-gradient(100deg,var(--color-black)_0%,var(--color-black)_7%,transparent_10%,transparent_12%,var(--color-black)_16%)] [--white-gradient:repeating-linear-gradient(100deg,var(--color-white)_0%,var(--color-white)_7%,transparent_10%,transparent_12%,var(--color-white)_16%)] after:absolute after:inset-0 after:animate-aurora after:[background-image:var(--white-gradient),var(--aurora)] after:[background-size:200%,_100%] after:[background-attachment:fixed] after:mix-blend-difference motion-reduce:after:animate-none dark:[background-image:var(--dark-gradient),var(--aurora)] dark:invert-0 dark:after:[background-image:var(--dark-gradient),var(--aurora)]"
    />
  );
}
