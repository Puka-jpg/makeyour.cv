import { NextResponse, type NextRequest } from "next/server";

// the api answers only requests carrying this secret, so a caller cannot reach it
// directly and forge X-Forwarded-For to dodge its per-ip limits
export function proxy(request: NextRequest) {
  const headers = new Headers(request.headers);
  headers.set("x-proxy-secret", process.env.PROXY_SECRET ?? "");
  return NextResponse.next({ request: { headers } });
}

export const config = { matcher: "/api/:path*" };
