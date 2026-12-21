import * as Sentry from "@sentry/nextjs";

// unset locally, so dev errors stay in the console
const dsn = process.env.NEXT_PUBLIC_SENTRY_DSN;

if (dsn) {
  Sentry.init({
    dsn,
    // resumes are personal data: no ips, cookies or request bodies
    dataCollection: { userInfo: false, cookies: false, httpBodies: [] },
    tracesSampleRate: 0.1,
  });
}

export const onRouterTransitionStart = Sentry.captureRouterTransitionStart;
