import { NextResponse } from "next/server";

import { auth } from "@/lib/auth";

/** The host the browser actually requested. req.nextUrl.origin is
 * normalized by Next and can report localhost for a 127.0.0.1
 * request — redirecting there drops the session cookie. */
function browsedOrigin(req: { headers: Headers; nextUrl: URL }): string {
  const host =
    req.headers.get("x-forwarded-host") ?? req.headers.get("host");
  if (!host) return req.nextUrl.origin;
  const proto =
    req.headers.get("x-forwarded-proto") ??
    req.nextUrl.protocol.replace(":", "");
  return `${proto}://${host}`;
}

/**
 * Both `localhost` and `127.0.0.1` are fully supported in development,
 * and any real domain in production.
 *
 * The one exception is Spotify's OAuth handshake: Spotify refuses
 * `localhost` for http redirect URIs, so `/api/spotify/connect` insists on
 * the loopback IP. Rather than force every page onto one host, only that
 * route redirects — and the import page explains the switch when it
 * happens. Everything else works identically on either name.
 *
 * Set DEV_CANONICAL_HOST=off to disable even that.
 */
const CANONICAL_DEV_HOST = "127.0.0.1";
const HOST_SENSITIVE_ROUTES = ["/api/spotify/connect"];

function canonicalRedirect(req: {
  headers: Headers;
  nextUrl: URL;
}): URL | null {
  if (process.env.NEXT_PUBLIC_APP_URL) return null; // deployed: real domain
  if (process.env.DEV_CANONICAL_HOST === "off") return null;
  if (!HOST_SENSITIVE_ROUTES.some((p) => req.nextUrl.pathname.startsWith(p))) {
    return null;
  }
  const host = req.headers.get("host");
  if (!host?.startsWith("localhost")) return null;

  const url = new URL(req.nextUrl);
  url.protocol = "http:";
  url.host = host.replace("localhost", CANONICAL_DEV_HOST);
  return url;
}

const PROTECTED = [
  "/dashboard",
  "/galaxy",
  "/profile",
  "/settings",
  "/import",
  "/analyze",
];

export default auth((req) => {
  const canonical = canonicalRedirect(req);
  if (canonical) return NextResponse.redirect(canonical);

  const { pathname } = req.nextUrl;
  const origin = browsedOrigin(req);

  // A NextAuth cookie can outlive the backend session it was minted
  // alongside. When that happens the two disagree: NextAuth says "signed
  // in", the API says 401. Treating that as signed-in caused an infinite
  // loop — the dashboard bounced to /login, and this middleware bounced
  // it straight back. A session whose backend token cannot be renewed is
  // signed out, full stop.
  const backendDisowned = Boolean(req.auth?.backendError);
  const signedIn = Boolean(req.auth) && !backendDisowned;

  const isProtected = PROTECTED.some((p) => pathname.startsWith(p));
  if (isProtected && !signedIn) {
    const url = new URL("/login", origin);
    url.searchParams.set("from", pathname);
    if (backendDisowned) url.searchParams.set("stale", "1");
    return NextResponse.redirect(url);
  }
  // `?stale=1` means a page just discovered the API rejected this session
  // and sent the user here to re-authenticate. Bouncing them back to the
  // app would restart that discovery — an infinite loop that renders
  // nothing at all. Whatever the cookie claims, let this request through.
  const escapingBrokenSession = req.nextUrl.searchParams.get("stale") === "1";

  if (
    signedIn &&
    !escapingBrokenSession &&
    (pathname === "/login" || pathname === "/signup")
  ) {
    return NextResponse.redirect(new URL("/dashboard", origin));
  }
  return NextResponse.next();
});

export const config = {
  // Pages plus the Spotify connect route (which needs the canonical-host
  // rule). NextAuth's own endpoints and the backend proxy are excluded —
  // wrapping them in this middleware breaks the sign-in POST.
  matcher: ["/((?!_next/static|_next/image|favicon.ico|api/auth|api/backend).*)"],
};
