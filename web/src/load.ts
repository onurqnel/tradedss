import { useEffect, useState } from "react";

// A view that shows another key is mounted afresh (React's `key`), so a new key starts at
// "loading" without a state change inside the effect. A null key loads nothing and keeps the
// result as it is.
export type Load<T> =
  { state: "loading" } | { state: "failed" } | { state: "done"; value: T };

export function useLoad<K, T>(
  load: (key: K, signal: AbortSignal) => Promise<T>,
  key: K | null,
): [Load<T>, () => void] {
  const [result, setResult] = useState<Load<T>>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (key === null) return;
    const controller = new AbortController();
    load(key, controller.signal).then(
      (value) => {
        if (!controller.signal.aborted) setResult({ state: "done", value });
      },
      () => {
        if (!controller.signal.aborted) setResult({ state: "failed" });
      },
    );
    return () => controller.abort();
  }, [load, key, attempt]);

  function retry() {
    setResult({ state: "loading" });
    setAttempt((value) => value + 1);
  }

  return [result, retry];
}
