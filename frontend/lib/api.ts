import "server-only";

import { auth } from "@/lib/auth";

const BACKEND = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

/** Why a server-side backend call failed.
 *
 * "unauthorized" and "unreachable" look identical to a caller that only
 * gets `null` back, but they need opposite responses: one means sign in
 * again, the other means start the API. Conflating them sends people
 * debugging the wrong thing. */
export type BackendFailure = "unauthorized" | "unreachable";

export type BackendResult<T> =
  | { ok: true; data: T }
  | { ok: false; reason: BackendFailure };

export async function backendCall<T>(
  path: string,
  init: RequestInit = {},
): Promise<BackendResult<T>> {
  const session = await auth();
  if (!session?.backendAccessToken) {
    return { ok: false, reason: "unauthorized" };
  }
  try {
    const res = await fetch(`${BACKEND}/api/v1${path}`, {
      ...init,
      headers: {
        Authorization: `Bearer ${session.backendAccessToken}`,
        "Content-Type": "application/json",
        ...init.headers,
      },
      cache: "no-store",
    });
    if (res.status === 401 || res.status === 403) {
      return { ok: false, reason: "unauthorized" };
    }
    if (!res.ok) return { ok: false, reason: "unreachable" };
    return { ok: true, data: (await res.json()) as T };
  } catch {
    // fetch itself threw — the API isn't answering at all
    return { ok: false, reason: "unreachable" };
  }
}

/** Is the API actually answering? Never claim "the backend is down"
 * without asking it — that message sent real debugging time in the wrong
 * direction more than once. */
export async function backendReachable(): Promise<boolean> {
  try {
    const res = await fetch(`${BACKEND}/api/v1/health`, { cache: "no-store" });
    return res.ok;
  } catch {
    return false;
  }
}

/** Convenience wrapper for callers that only care about the happy path. */
export async function backendFetch<T>(
  path: string,
  init: RequestInit = {},
): Promise<T | null> {
  const result = await backendCall<T>(path, init);
  return result.ok ? result.data : null;
}

/** The galaxy scene graph — a public endpoint, so no session needed.
 *
 * Fetched server-side for the landing page so the scroll sequence has
 * its data in the first paint rather than popping in after hydration.
 * Returns null rather than throwing: the landing page must render even
 * with the API down, since that is exactly when someone is most likely
 * to be looking at it. */
export async function publicGalaxy<T>(): Promise<T | null> {
  try {
    const res = await fetch(`${BACKEND}/api/v1/galaxy`, {
      // Revalidate rather than no-store: the catalogue changes when
      // someone imports, but not within a single page view, and a cold
      // landing page should not wait on a database round trip.
      next: { revalidate: 60 },
    });
    return res.ok ? ((await res.json()) as T) : null;
  } catch {
    return null;
  }
}
