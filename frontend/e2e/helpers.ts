import { expect, type APIRequestContext, type APIResponse, type BrowserContext, type Page } from "@playwright/test";

export const PASSWORD = "testpass123";

export function freshEmail(tag: string) {
  return `e2e-${tag}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`;
}

// the API allows 10 signups and 10 logins a minute per IP, and every test runs from one IP
async function withRateLimit(call: () => Promise<APIResponse>) {
  for (let attempt = 0; attempt < 3; attempt++) {
    const res = await call();
    if (res.status() !== 429) return res;
    await new Promise((r) => setTimeout(r, 61_000));
  }
  throw new Error("still rate limited after waiting");
}

export async function signupApi(context: BrowserContext, tag: string) {
  const email = freshEmail(tag);
  const res = await withRateLimit(() =>
    context.request.post("/api/auth/signup", {
      data: { email, password: PASSWORD, first_name: "E2e", last_name: "User" },
    }),
  );
  expect(res.status()).toBe(201);
  return email;
}

// logs in through the context's own request client, so the refresh cookie lands in the
// browser and the app restores the session on load
export async function newUser(context: BrowserContext, tag: string) {
  const email = await signupApi(context, tag);
  const res = await withRateLimit(() =>
    context.request.post("/api/auth/login", { data: { email, password: PASSWORD } }),
  );
  expect(res.status()).toBe(200);
  const { access } = (await res.json()) as { access: string };
  return { email, token: access, api: authedApi(context.request, access) };
}

// a page load rotates the session and kills older access tokens, so like the app
// itself this refreshes once on 401 and retries
export function authedApi(request: APIRequestContext, token: string) {
  const send = async (call: (headers: Record<string, string>) => Promise<APIResponse>) => {
    const res = await call({ Authorization: `Bearer ${token}` });
    if (res.status() !== 401) return res;
    const refreshed = await request.post("/api/auth/refresh");
    expect(refreshed.status(), "refresh").toBe(200);
    token = ((await refreshed.json()) as { access: string }).access;
    return call({ Authorization: `Bearer ${token}` });
  };
  return {
    async get<T>(path: string): Promise<T> {
      const res = await send((headers) => request.get(path, { headers }));
      expect(res.status(), `GET ${path}`).toBe(200);
      return (await res.json()) as T;
    },
    async post<T>(path: string, data: unknown): Promise<T> {
      const res = await send((headers) => request.post(path, { headers, data }));
      expect(res.status(), `POST ${path}: ${await res.text()}`).toBe(201);
      return (await res.json()) as T;
    },
  };
}

export type Experience = {
  id: string;
  job_title: string;
  company_name: string;
  location: string | null;
  achievements: string[] | null;
};
export type Profile = { experiences: Experience[] };

// submits the login form; on 429 waits for the window to reset and submits again
export async function submitLogin(page: Page, email: string, password: string) {
  for (let attempt = 0; attempt < 3; attempt++) {
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password").fill(password);
    const res = page.waitForResponse((r) => r.url().endsWith("/api/auth/login"));
    await page.getByRole("button", { name: "Log in" }).click();
    if ((await res).status() !== 429) return;
    await page.waitForTimeout(61_000);
  }
  throw new Error("login still rate limited");
}
