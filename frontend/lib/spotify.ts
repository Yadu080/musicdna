import "server-only";

export { createState, requestOrigin, verifyState } from "@/lib/oauth";

export const SPOTIFY_AUTHORIZE = "https://accounts.spotify.com/authorize";
export const SPOTIFY_TOKEN = "https://accounts.spotify.com/api/token";

/** Read-only scopes. We never request playback, library writes, or
 * follower modification — the product only ever reads listening history. */
export const SPOTIFY_SCOPES = [
  "user-top-read",
  "user-read-private",
  "user-read-email",
  "playlist-read-private",
  "user-library-read", // saved tracks — the strongest curation signal
  "user-follow-read", // followed artists
  "user-read-recently-played",
].join(" ");

export const STATE_COOKIE = "musicdna_spotify_state";

export function spotifyCredentials(): { id: string; secret: string } | null {
  // `||` not `??`: an env var declared but left blank must fall through to
  // the AUTH_SPOTIFY_* pair, and an all-blank setup must read as absent.
  const id = process.env.SPOTIFY_CLIENT_ID || process.env.AUTH_SPOTIFY_ID;
  const secret =
    process.env.SPOTIFY_CLIENT_SECRET || process.env.AUTH_SPOTIFY_SECRET;
  if (!id || !secret) return null;
  return { id, secret };
}

/** Spotify requires a byte-exact redirect-URI match. Pin it with
 * SPOTIFY_REDIRECT_URI when you want zero ambiguity; otherwise it is
 * derived from the origin being browsed, so the session cookie and the
 * callback always share a host. */
export function redirectUri(origin: string): string {
  const pinned = process.env.SPOTIFY_REDIRECT_URI;
  if (pinned) return pinned.trim();
  const base = process.env.NEXT_PUBLIC_APP_URL || origin;
  return `${base.replace(/\/$/, "")}/api/spotify/callback`;
}

/** Spotify rejects `localhost` for http redirect URIs — only the literal
 * loopback IP is accepted. Catch that here rather than letting the user
 * bounce off Spotify's "redirect_uri: Not matching configuration" page,
 * which says nothing about why. */
export function loopbackHostProblem(origin: string): string | null {
  const target = new URL(redirectUri(origin));
  const current = new URL(origin);

  if (target.protocol === "http:" && target.hostname === "localhost") {
    return "localhost";
  }
  // The callback must land on the same host that holds the session cookie.
  if (target.host !== current.host) return "host_mismatch";
  return null;
}
