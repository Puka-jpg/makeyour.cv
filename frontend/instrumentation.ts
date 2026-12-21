import * as Sentry from "@sentry/nextjs";

export function register() {
  const dsn = process.env.NEXT_PUBLIC_SENTRY_DSN;
  if (!dsn) return;
  // resumes are personal data: no ips, cookies or request bodies
  Sentry.init({
    dsn,
    dataCollection: { userInfo: false, cookies: false, httpBodies: [] },
    tracesSampleRate: 0.1,
  });
}

export const onRequestError = Sentry.captureRequestError;
