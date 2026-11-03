import { useEffect, useState } from "react";

// A view that shows another key is mounted afresh (React's `key`), so a new key starts at
// "loading" without a state change inside the effect. A null key loads nothing and keeps the
// result as it is.
export type Load<T> =
  { state: "loading" } | { state: "failed" } | { state: "done"; value: T };

export function useLoad<K, T>(
  load: (key: K) => Promise<T>,
  key: K | null,
): [Load<T>, () => void, () => void] {
  const [result, setResult] = useState<Load<T>>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (key === null) return;
    let left = false;
    load(key).then(
      (value) => {
        if (!left) setResult({ state: "done", value });
      },
      () => {
        if (!left)
          setResult((last) =>
            last.state === "done" ? last : { state: "failed" },
          );
      },
    );
    return () => {
      left = true;
    };
  }, [load, key, attempt]);

  function retry() {
    setResult({ state: "loading" });
    setAttempt((value) => value + 1);
  }

  // asks again behind the last answer: no loading state, and a failure leaves that answer
  function refresh() {
    setAttempt((value) => value + 1);
  }

  return [result, retry, refresh];
}
