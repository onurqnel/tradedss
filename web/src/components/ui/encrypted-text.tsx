import { useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";

import { cn } from "@/lib/utils";

// Encrypted Text, after the integration prompt the owner pasted from 21st.dev for the chat's
// answers (2026-10-18; no URL, author or licence given), rebuilt rather than copied, as the
// hero was: the text shows as flickering random letters, its real characters taking their
// place one by one, `revealDelayMs` apart, the flicker changing every `flipDelayMs`. Changed
// from the paste: it starts `delayMs` after it appears, where the paste waited until it
// scrolled into view, and stays hidden until then, its place kept; its letters hold no digit
// (the screen shows no digit of its own, `tests/screen.ts`); the real text is read out once
// and the flicker is hidden from the accessibility tree, where the paste's `role="text"` is no
// ARIA role; the flicker lives in state, set from the animation frames, not in a ref read
// during render; under reduced motion the text shows at once. `motion` was already pinned.

const LETTERS =
  "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!@#$%^&*()_+-={}[];:,.<>/?";

// random letters for every character but the spaces
function scramble(text: string, charset: string) {
  return text
    .split("")
    .map((char) =>
      char === " "
        ? " "
        : charset.charAt(Math.floor(Math.random() * charset.length)),
    )
    .join("");
}

export function EncryptedText({
  text,
  className,
  delayMs = 0,
  revealDelayMs = 50,
  charset = LETTERS,
  flipDelayMs = 50,
  encryptedClassName,
  revealedClassName,
}: {
  text: string;
  className?: string;
  delayMs?: number;
  revealDelayMs?: number;
  charset?: string;
  flipDelayMs?: number;
  encryptedClassName?: string;
  revealedClassName?: string;
}) {
  const still = useReducedMotion();
  // how many characters are real (-1 before it starts) and the letters in place of the rest
  const [shown, setShown] = useState({ count: -1, letters: "" });

  useEffect(() => {
    if (still) return;
    let frame = 0;
    let begun = 0;
    let flipped = 0;
    let letters = "";
    const update = (now: number) => {
      begun ||= now;
      const count = Math.min(
        text.length,
        Math.floor((now - begun) / Math.max(1, revealDelayMs)),
      );
      if (!letters || now - flipped >= flipDelayMs) {
        letters = scramble(text, charset);
        flipped = now;
      }
      setShown({ count, letters });
      if (count < text.length) frame = requestAnimationFrame(update);
    };
    const timer = setTimeout(() => {
      frame = requestAnimationFrame(update);
    }, delayMs);
    return () => {
      clearTimeout(timer);
      cancelAnimationFrame(frame);
    };
  }, [still, text, delayMs, revealDelayMs, charset, flipDelayMs]);

  if (still) return <span className={className}>{text}</span>;
  return (
    <span className={cn(className, shown.count < 0 && "invisible")}>
      <span className="sr-only">{text}</span>
      <span aria-hidden="true">
        {text.split("").map((char, index) => (
          <span
            key={index}
            className={
              index < shown.count ? revealedClassName : encryptedClassName
            }
          >
            {index < shown.count || shown.count < 0 || char === " "
              ? char
              : shown.letters[index]}
          </span>
        ))}
      </span>
    </span>
  );
}
