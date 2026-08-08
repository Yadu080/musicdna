import { NextRequest, NextResponse } from "next/server";

import { auth } from "@/lib/auth";
import { linkConnection, requestOrigin, verifyState } from "@/lib/oauth";
import {
  SPOTIFY_TOKEN,
  STATE_COOKIE,
  redirectUri,
  spotifyCredentials,
} from "@/lib/spotify";

interface TokenResponse {
  access_token: string;
  refresh_token?: string;
  expires_in?: number;
  scope?: string;
}

interface SpotifyMe {
  id: string;
  display_name: string | null;
}

function fail(origin: string, reason: string) {
  return NextResponse.redirect(new URL(`/import?error=${reason}`, origin));
}

export async function GET(req: NextRequest) {
  // Must be the browsed host, not Next's normalized one: the session
  // cookie lives on whichever host the user typed.
  const origin = requestOrigin(req);
  const session = await auth();
  if (!session?.backendAccessToken) {
    return NextResponse.redirect(new URL("/login?from=/import", origin));
  }

  // The user declined on Spotify's consent screen.
  if (req.nextUrl.searchParams.get("error")) return fail(origin, "denied");

  const code = req.nextUrl.searchParams.get("code");
  const state = req.nextUrl.searchParams.get("state");
  const nonce = req.cookies.get(STATE_COOKIE)?.value;
  if (!code) return fail(origin, "no_code");
  if (!verifyState(state, nonce)) return fail(origin, "bad_state");

  const creds = spotifyCredentials();
  if (!creds) return fail(origin, "not_configured");

  // 1. Authorization code -> tokens
  const basic = Buffer.from(`${creds.id}:${creds.secret}`).toString("base64");
  const tokenRes = await fetch(SPOTIFY_TOKEN, {
    method: "POST",
    headers: {
      Authorization: `Basic ${basic}`,
      "Content-Type": "application/x-www-form-urlencoded",
    },
    body: new URLSearchParams({
      grant_type: "authorization_code",
      code,
      redirect_uri: redirectUri(requestOrigin(req)),
    }),
  });
  if (!tokenRes.ok) return fail(origin, "token_exchange");
  const tokens = (await tokenRes.json()) as TokenResponse;
  if (!tokens.refresh_token) return fail(origin, "no_refresh_token");

  // 2. Identify the Spotify account these tokens belong to
  const meRes = await fetch("https://api.spotify.com/v1/me", {
    headers: { Authorization: `Bearer ${tokens.access_token}` },
  });
  if (!meRes.ok) return fail(origin, "profile_fetch");
  const me = (await meRes.json()) as SpotifyMe;

  // 3. Hand the connection to the backend, which encrypts it at rest
  const linked = await linkConnection("spotify", session.backendAccessToken, {
    external_id: me.id,
    display_name: me.display_name,
    access_token: tokens.access_token,
    refresh_token: tokens.refresh_token,
    expires_in: tokens.expires_in ?? 3600,
    scopes: tokens.scope ?? "",
  });
  if (!linked) return fail(origin, "link_failed");

  const res = NextResponse.redirect(new URL("/import?connected=1", origin));
  res.cookies.delete(STATE_COOKIE);
  return res;
}
