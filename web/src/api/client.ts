import { z } from "zod";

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
