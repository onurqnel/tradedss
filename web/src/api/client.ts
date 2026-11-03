import {
  eveningsSchema,
  newestSchema,
  refusalSchema,
  reportSchema,
  sessionDateSchema,
  type Evenings,
  type Report,
} from "./schemas";

// Whether the API last said this browser holds no session (HTTP 401, which the production
// site answers without a sign-in); the evening views give way to the Login page while it does.
// null until the API first answers.
let signedOut: boolean | null = null;
const listeners = new Set<() => void>();

// Whether the API's last answer in this browser found a session: not a secret, only the guess a
// production build's skeleton goes by until the API first answers, and the asking ahead from a
// public page, as page code cannot read the HttpOnly session cookie.
const hint = "signed-in";

// A published set is never replaced, so a served report stays by its id for the page's life: a
// return to a view shows it at once, and asking ahead and the view share one request, which
// leaving a view does not cancel. Nothing else is kept, so a retry asks again; a lost session
// drops them all.
// ponytail: every report opened stays in memory; drop the oldest if a session opens dozens.
type KeptReport = { answer: Promise<EveningResult>; served?: EveningResult };
const reports = new Map<string, KeptReport>();

function setSignedOut(value: boolean) {
  if (value) reports.clear();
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
async function fetchData(path: string) {
  const response = await fetch(path, {
    signal: AbortSignal.timeout(10_000),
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

// The newest evening's name; null before the first.
export async function fetchNewest(): Promise<string | null> {
  const response = await fetchData("/api/evenings/newest");
  if (!response.ok) throw new Error("Newest evening request failed.");
  return newestSchema.parse(await response.json()).id;
}

// A page of evenings: those older than the name, or the newest for an empty one.
export async function fetchEvenings(before: string): Promise<Evenings> {
  const query = before ? `?before=${encodeURIComponent(before)}` : "";
  const response = await fetchData(`/api/evenings${query}`);
  if (!response.ok) throw new Error("Evening listing request failed.");
  return eveningsSchema.parse(await response.json());
}

export type EveningResult =
  | { kind: "report"; report: Report; session: string | null }
  | { kind: "refused"; reason: string }
  | { kind: "missing" };

async function askEvening(id: string): Promise<EveningResult> {
  const response = await fetchData(`/api/evenings/${encodeURIComponent(id)}`);
  if (response.status === 404) return { kind: "missing" };
  if (response.status === 409) {
    const refusal = refusalSchema.parse(await response.json());
    return { kind: "refused", reason: refusal.detail };
  }
  if (!response.ok) throw new Error("Evening report request failed.");
  return {
    kind: "report",
    report: reportSchema.parse(await response.json()),
    session: sessionDateSchema.parse(response.headers.get("X-Session-Date")),
  };
}

export function fetchEvening(id: string): Promise<EveningResult> {
  const asked = reports.get(id);
  if (asked) return asked.answer;
  const entry: KeptReport = { answer: askEvening(id) };
  reports.set(id, entry);
  const drop = () => {
    reports.delete(id);
  };
  void entry.answer.then((result) => {
    if (result.kind === "report") entry.served = result;
    else drop();
  }, drop);
  return entry.answer;
}

export function keptEvening(id: string) {
  return reports.get(id)?.served;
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
