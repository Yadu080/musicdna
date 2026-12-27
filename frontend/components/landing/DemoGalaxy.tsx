"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/primitives";
import type { GalaxyData } from "@/lib/types";

const GalaxyScene = dynamic(() => import("@/components/three/GalaxyScene"), {
  ssr: false,
});

export default function DemoGalaxy() {
  const [data, setData] = useState<GalaxyData | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    fetch("/api/backend/galaxy")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then(setData)
      .catch(() => setFailed(true));
  }, []);

  return (
    <section id="galaxy" className="relative px-4 pb-32 md:px-8">
      <div className="observatory relative mx-auto h-[80vh] max-w-7xl overflow-hidden rounded-glass border border-line shadow-lift-3">
        {data ? (
          <GalaxyScene data={data} mode="demo" className="absolute inset-0" />
        ) : failed ? (
          <div className="flex h-full flex-col items-center justify-center gap-3 px-6 text-center">
            <p className="text-lg text-ink">The demo galaxy is offline.</p>
            <p className="max-w-md text-sm text-muted">
              Start the backend (<code className="font-mono">uvicorn main:app
              --reload</code>) and reload this page to see 118 artists in
              orbit.
            </p>
          </div>
        ) : (
          <div className="flex h-full items-center justify-center">
            <Skeleton className="h-3/4 w-11/12 rounded-glass" />
          </div>
        )}
        {data && (
          <div className="pointer-events-none absolute inset-x-0 bottom-0 flex items-end justify-between p-6">
            <p className="font-mono text-[11px] uppercase tracking-[0.25em] text-white/40">
              {data.artists.length} artists · {data.genres.length} constellations
            </p>
            <Link href="/signup" className="pointer-events-auto">
              <Button>Build yours</Button>
            </Link>
          </div>
        )}
      </div>
    </section>
  );
}
