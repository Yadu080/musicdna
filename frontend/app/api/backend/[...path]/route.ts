/** Authenticated proxy: client components call /api/backend/<path> and the
 * server attaches the backend bearer token from the NextAuth session. */

import { NextRequest, NextResponse } from "next/server";

import { auth } from "@/lib/auth";

const BACKEND = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";
// "auth" is pass-through: the backend itself enforces bearer tokens on the
// endpoints that need them; forgot/reset-password must work signed out.
const PUBLIC_PATHS = new Set(["galaxy", "auth", "health"]);

async function proxy(
  req: NextRequest,
  { params }: { params: Promise<{ path: string[] }> },
) {
  const { path } = await params;
  const joined = path.join("/");
  const session = await auth();
  const isPublic = PUBLIC_PATHS.has(path[0] ?? "");
  if (!session?.backendAccessToken && !isPublic) {
    return NextResponse.json(
      { error: { status: 401, detail: "Not authenticated" } },
      { status: 401 },
    );
  }

  const url = new URL(`${BACKEND}/api/v1/${joined}`);
  req.nextUrl.searchParams.forEach((v, k) => url.searchParams.set(k, v));

  const headers = new Headers();
  if (session?.backendAccessToken) {
    headers.set("Authorization", `Bearer ${session.backendAccessToken}`);
  }
  const contentType = req.headers.get("content-type");
  if (contentType) headers.set("Content-Type", contentType);

  const res = await fetch(url, {
    method: req.method,
    headers,
    body: req.method === "GET" || req.method === "HEAD" ? undefined : req.body,
    // @ts-expect-error — required by Node fetch when streaming a body
    duplex: "half",
  });

  const body = await res.arrayBuffer();
  return new NextResponse(body, {
    status: res.status,
    headers: {
      "Content-Type": res.headers.get("content-type") ?? "application/json",
    },
  });
}

export {
  proxy as GET,
  proxy as POST,
  proxy as PUT,
  proxy as PATCH,
  proxy as DELETE,
};
