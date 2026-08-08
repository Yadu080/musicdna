import { NextRequest, NextResponse } from "next/server";

import { auth } from "@/lib/auth";
import {
  SPOTIFY_AUTHORIZE,
  SPOTIFY_SCOPES,
  STATE_COOKIE,
  createState,
  loopbackHostProblem,
  redirectUri,
  requestOrigin,
  spotifyCredentials,
} from "@/lib/spotify";

export async function GET(req: NextRequest) {
  // Every redirect below must land on the host the browser actually
  // used. req.nextUrl.origin normalizes to localhost, which would
  // silently move the user off 127.0.0.1 and strand them there.
  const origin = requestOrigin(req);
  const session = await auth();
  if (!session) {
    return NextResponse.redirect(new URL("/login?from=/import", origin));
  }

  const creds = spotifyCredentials();
  if (!creds) {
    return NextResponse.redirect(
      new URL("/import?error=not_configured", origin),
    );
  }


  // Fail loudly here rather than at Spotify, which only says
  // "redirect_uri: Not matching configuration".
  const hostProblem = loopbackHostProblem(origin);
  if (hostProblem) {
    const url = new URL(`/import`, origin);
    url.searchParams.set("error", hostProblem);
    url.searchParams.set("sent", redirectUri(origin));
    return NextResponse.redirect(url);
  }

  const { state, nonce } = createState();
  const authorize = new URL(SPOTIFY_AUTHORIZE);
  authorize.searchParams.set("client_id", creds.id);
  authorize.searchParams.set("response_type", "code");
  authorize.searchParams.set("redirect_uri", redirectUri(origin));
  authorize.searchParams.set("scope", SPOTIFY_SCOPES);
  authorize.searchParams.set("state", state);

  const res = NextResponse.redirect(authorize);
  res.cookies.set(STATE_COOKIE, nonce, {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    maxAge: 600,
    secure: req.nextUrl.protocol === "https:",
  });
  return res;
}
