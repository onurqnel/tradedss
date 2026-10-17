import { z } from "zod";

import {
  eveningsSchema,
  refusalSchema,
  reportSchema,
  type Evenings,
  type Report,
} from "./schemas";

const healthSchema = z.strictObject({
  status: z.literal("ok"),
  scope: z.literal("api"),
  mode: z.literal("scaffold"),
});

export type ApiHealth = z.infer<typeof healthSchema>;

export async function fetchHealth(signal: AbortSignal): Promise<ApiHealth> {
  const response = await fetch("/api/health", {
    signal: AbortSignal.any([signal, AbortSignal.timeout(5_000)]),
    cache: "no-store",
    headers: { Accept: "application/json" },
  });

  if (!response.ok) throw new Error("API health request failed.");
  const payload: unknown = await response.json();
  return healthSchema.parse(payload);
}

// A listing re-checks every set it names, so the data requests get more time than the
// health check.
function fetchData(path: string, signal: AbortSignal) {
  return fetch(path, {
    signal: AbortSignal.any([signal, AbortSignal.timeout(10_000)]),
    cache: "no-store",
    headers: { Accept: "application/json" },
  });
}

export async function fetchEvenings(
  _key: string,
  signal: AbortSignal,
): Promise<Evenings> {
  const response = await fetchData("/api/evenings", signal);
  if (!response.ok) throw new Error("Evening listing request failed.");
  return eveningsSchema.parse(await response.json());
}

export type EveningResult =
  | { kind: "report"; report: Report }
  | { kind: "refused"; reason: string }
  | { kind: "missing" };

export async function fetchEvening(
  id: string,
  signal: AbortSignal,
): Promise<EveningResult> {
  const response = await fetchData(
    `/api/evenings/${encodeURIComponent(id)}`,
    signal,
  );
  if (response.status === 404) return { kind: "missing" };
  if (response.status === 409) {
    const refusal = refusalSchema.parse(await response.json());
    return { kind: "refused", reason: refusal.detail };
  }
  if (!response.ok) throw new Error("Evening report request failed.");
  return { kind: "report", report: reportSchema.parse(await response.json()) };
}
