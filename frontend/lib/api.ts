// Thin fetch wrapper: same-origin /api, bearer token in memory,
// one shared refresh on 401 then a single retry.

let accessToken: string | null = null;
let refreshing: Promise<boolean> | null = null;
let onSessionLost: (() => void) | null = null;

export function setAccessToken(token: string | null) {
  accessToken = token;
}

export function setSessionLostHandler(fn: (() => void) | null) {
  onSessionLost = fn;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
  ) {
    super(detail);
  }
}

export async function refreshSession(): Promise<boolean> {
  // single-flight: parallel 401s share one refresh call
  refreshing ??= (async () => {
    try {
      // tabs share the cookie and each refresh rotates it, so two tabs at once
      // would send the same cookie and the loser is logged out; take turns
      const post = () => fetch("/api/auth/refresh", { method: "POST", credentials: "same-origin" });
      const once = () => (navigator.locks ? navigator.locks.request("makeyourcv-refresh", post) : post());
      // only a 4xx means the session is gone; a 5xx or dropped connection is the
      // server waking up, and the cookie is still good
      for (const wait of [0, 2000, 5000]) {
        await new Promise((r) => setTimeout(r, wait));
        const res = await once().catch(() => null);
        if (res?.ok) {
          accessToken = ((await res.json()) as { access: string }).access;
          return true;
        }
        if (res && res.status < 500) break;
      }
      accessToken = null;
      return false;
    } finally {
      refreshing = null;
    }
  })();
  return refreshing;
}

type Options = Omit<RequestInit, "body"> & { json?: unknown; body?: BodyInit };

async function send(path: string, opts: Options): Promise<Response> {
  const headers = new Headers(opts.headers);
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  let body = opts.body;
  if (opts.json !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(opts.json);
  }
  return fetch(path, { ...opts, headers, body, credentials: "same-origin" });
}

// fastapi 422: {loc: ["body", "password"], msg: "String should have at least 8 characters"}
function validationMessage(e: { loc?: unknown[]; msg: string }) {
  const msg = e.msg.replace(/^Value error, /, "");
  const field = e.loc?.length && e.loc.length > 1 ? String(e.loc[e.loc.length - 1]) : null;
  if (!field) return msg;
  const label = field.replace(/_/g, " ");
  return `${label[0].toUpperCase()}${label.slice(1)}: ${msg.charAt(0).toLowerCase()}${msg.slice(1)}`;
}

async function errorFrom(res: Response): Promise<ApiError> {
  let detail = "Something went wrong. Try again.";
  try {
    const data = (await res.json()) as { detail?: unknown };
    if (typeof data.detail === "string") detail = data.detail;
    else if (Array.isArray(data.detail) && data.detail[0]?.msg) detail = validationMessage(data.detail[0]);
  } catch {
    // non-JSON error body, keep the generic message
  }
  return new ApiError(res.status, detail);
}

export async function apiRaw(path: string, opts: Options = {}): Promise<Response> {
  let res = await send(path, opts);
  if (res.status === 401 && !path.startsWith("/api/auth/")) {
    if (await refreshSession()) {
      res = await send(path, opts);
    } else {
      onSessionLost?.();
    }
  }
  if (!res.ok) throw await errorFrom(res);
  return res;
}

export async function api<T>(path: string, opts: Options = {}): Promise<T> {
  const res = await apiRaw(path, opts);
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  return (text ? JSON.parse(text) : undefined) as T;
}
