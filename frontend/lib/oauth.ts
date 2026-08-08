import "server-only";

import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";

/** The origin the browser actually requested.
 *
 * `req.url` / `req.nextUrl` cannot be trusted for this: the Next dev
 * server normalizes them, so a request typed as 127.0.0.1 can still report
 * `localhost`. The Host header is what the browser really sent. */
export function requestOrigin(req: {
  headers: Headers;
  nextUrl: { protocol: string; origin: string };
}): string {
  const host = req.headers.get("x-forwarded-host") ?? req.headers.get("host");
  if (!host) return req.nextUrl.origin;
  const proto =
    req.headers.get("x-forwarded-proto") ??
    req.nextUrl.protocol.replace(":", "") ??
    "http";
  return `${proto}://${host}`;
}

function secret(): string {
  return process.env.AUTH_SECRET ?? "musicdna-dev-state-secret";
}

/** Signed CSRF state: the nonce goes in an httpOnly cookie, the signature
 * travels through the provider and is verified on the way back. */
export function createState(): { state: string; nonce: string } {
  const nonce = randomBytes(16).toString("hex");
  const signature = createHmac("sha256", secret()).update(nonce).digest("hex");
  return { state: `${nonce}.${signature}`, nonce };
}

export function verifyState(
  state: string | null,
  nonce: string | undefined,
): boolean {
  if (!state || !nonce) return false;
  const [statedNonce, signature] = state.split(".");
  if (!statedNonce || !signature || statedNonce !== nonce) return false;
  const expected = createHmac("sha256", secret()).update(nonce).digest("hex");
  const a = Buffer.from(signature);
  const b = Buffer.from(expected);
  return a.length === b.length && timingSafeEqual(a, b);
}

/** Hand a freshly-obtained provider connection to the backend, which
 * encrypts the tokens before storing them. */
export async function linkConnection(
  provider: string,
  backendAccessToken: string,
  body: {
    external_id: string;
    display_name: string | null;
    access_token: string;
    refresh_token: string;
    expires_in: number;
    scopes: string;
  },
): Promise<boolean> {
  const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";
  const res = await fetch(`${backend}/api/v1/${provider}/link`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${backendAccessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });
  return res.ok;
}
