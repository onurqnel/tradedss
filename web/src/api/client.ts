import {
  eveningsSchema,
  refusalSchema,
  reportSchema,
  type Evenings,
  type Report,
} from "./schemas";

// Whether the API last said this browser holds no session (HTTP 401, which the production
// site answers without a sign-in); the evening views give way to the Login page while it does.
// null until the API first answers.
let signedOut: boolean | null = null;
const listeners = new Set<() => void>();

// Whether the API's last answer in this browser found a session: not a secret, only the guess a
// production build's skeleton goes by until the API first answers, as page code cannot read the
// HttpOnly session cookie.
const hint = "signed-in";

function setSignedOut(value: boolean) {
  if (signedOut === value) return;
  signedOut = value;
  try {
    if (value) localStorage.removeItem(hint);
    else localStorage.setItem(hint, "1");
  } catch {
    // a private window keeps no guess: the sign-in skeleton
  }
  for (const listener of listeners) listener();
}

export const session = {
  subscribe(listener: () => void) {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  },
  signedOut: () => signedOut,
  hinted() {
    try {
      return localStorage.getItem(hint) !== null;
    } catch {
      return false;
    }
  },
};

// A listing re-checks every set it names, so the data requests allow ten seconds.
async function fetchData(path: string, signal: AbortSignal) {
  const response = await fetch(path, {
    signal: AbortSignal.any([signal, AbortSignal.timeout(10_000)]),
    cache: "no-store",
    headers: { Accept: "application/json" },
  });
  if (response.status === 401) {
    void response.body?.cancel();
    setSignedOut(true);
    throw new Error("No session.");
  }
  // only a first answer: a late one after a Log out must not reopen the evening views
  if (signedOut === null) setSignedOut(false);
  return response;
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

// The session routes of the production site. The API keeps Supabase's tokens in its own cookie
// and answers a refusal with Supabase's short code alone.
function post(path: string, body?: { email: string; password: string }) {
  return fetch(path, {
    method: "POST",
    signal: AbortSignal.timeout(10_000),
    cache: "no-store",
    ...(body && {
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  });
}

// null when the request went through, else the code Supabase refused it with: "" when it named
// none or the request failed.
async function refusal(request: Promise<Response>) {
  try {
    const response = await request;
    if (response.ok) return null;
    const answer = refusalSchema.safeParse(await response.json());
    return answer.success ? answer.data.detail : "";
  } catch {
    return "";
  }
}

export async function signIn(email: string, password: string) {
  const code = await refusal(post("/api/login", { email, password }));
  if (code === null) setSignedOut(false);
  return code;
}

export function signUp(email: string, password: string) {
  return refusal(post("/api/signup", { email, password }));
}

// The cookie goes whatever the API answers.
export async function signOut() {
  await refusal(post("/api/logout"));
  setSignedOut(true);
}

// Whether this browser holds a session; a failed request reads as none.
export async function hasSession(signal: AbortSignal) {
  try {
    const response = await fetch("/api/session", {
      signal: AbortSignal.any([signal, AbortSignal.timeout(10_000)]),
      cache: "no-store",
    });
    void response.body?.cancel();
    setSignedOut(response.status !== 204);
    return response.status === 204;
  } catch {
    return false;
  }
}
