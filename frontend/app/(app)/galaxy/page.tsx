"use client";

import { AnimatePresence, motion } from "framer-motion";
import dynamic from "next/dynamic";
import { useEffect, useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import { Badge, Skeleton } from "@/components/ui/primitives";
import type { GalaxyArtist, GalaxyData, MusicProfile } from "@/lib/types";

const GalaxyScene = dynamic(() => import("@/components/three/GalaxyScene"), {
  ssr: false,
});

interface ArtistDetail {
  artist: GalaxyArtist;
  neighbors: { id: string; name: string; similarity: number }[];
}

const ease = [0.22, 1, 0.36, 1] as const;

export default function GalaxyPage() {
  const [data, setData] = useState<GalaxyData | null>(null);
  const [failed, setFailed] = useState(false);
  const [favorites, setFavorites] = useState<string[]>([]);
  const [selected, setSelected] = useState<GalaxyArtist | null>(null);
  const [detail, setDetail] = useState<ArtistDetail | null>(null);
  const [listView, setListView] = useState(false);

  useEffect(() => {
    fetch("/api/backend/galaxy")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then(setData)
      .catch(() => setFailed(true));
    fetch("/api/backend/users/me")
      .then((r) => (r.ok ? r.json() : null))
      .then((me: { music_profile: MusicProfile | null } | null) => {
        if (me?.music_profile) setFavorites(me.music_profile.favorite_artists);
      })
      .catch(() => null);
  }, []);

  useEffect(() => {
    if (!selected) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    setDetail(null);
    fetch(`/api/backend/galaxy/artist/${selected.id}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d: ArtistDetail | null) => {
        if (!cancelled && d) setDetail(d);
      })
      .catch(() => null);
    return () => {
      cancelled = true;
    };
  }, [selected]);

  const byGenre = useMemo(() => {
    if (!data) return new Map<string, GalaxyArtist[]>();
    const map = new Map<string, GalaxyArtist[]>();
    for (const genre of data.genres) map.set(genre.name, []);
    for (const artist of data.artists) {
      const primary = artist.genres[0];
      if (primary && map.has(primary)) map.get(primary)!.push(artist);
    }
    return map;
  }, [data]);

  function travelTo(id: string) {
    const artist = data?.artists.find((a) => a.id === id);
    if (artist) setSelected(artist);
  }

  if (failed) {
    return (
      <main className="mx-auto max-w-3xl px-6 py-24 text-center">
        <h1 className="font-display text-2xl font-bold">The sky is offline</h1>
        <p className="mx-auto mt-3 max-w-md text-muted">
          The galaxy needs the backend. Start it with{" "}
          <code className="font-mono text-sm">uvicorn main:app --reload</code>{" "}
          and reload this page.
        </p>
      </main>
    );
  }

  return (
    <main
      className="relative overflow-hidden"
      style={{ height: "calc(100dvh - 57px)" }}
    >
      {!data ? (
        <div className="flex h-full items-center justify-center">
          <div className="space-y-3 text-center">
            <Skeleton className="mx-auto h-40 w-72 rounded-glass" />
            <p className="font-mono text-[11px] uppercase tracking-[0.3em] text-faint">
              charting the sky…
            </p>
          </div>
        </div>
      ) : listView ? (
        <div className="h-full overflow-y-auto px-6 py-8">
          <div className="mx-auto max-w-4xl">
            <h1 className="font-display text-2xl font-bold">
              The galaxy, as a list
            </h1>
            <p className="mt-1 text-sm text-muted">
              Every star, grouped by constellation. Same data, no WebGL.
            </p>
            <div className="mt-8 columns-1 gap-6 sm:columns-2 lg:columns-3">
              {[...byGenre.entries()].map(([genre, artists]) => (
                <section key={genre} className="mb-8 break-inside-avoid">
                  <h2 className="font-mono text-xs uppercase tracking-[0.25em] text-starlight">
                    {genre}
                  </h2>
                  <ul className="mt-3 space-y-1.5">
                    {artists.map((a) => (
                      <li key={a.id}>
                        <button
                          type="button"
                          className="text-left text-sm text-muted transition-colors hover:text-ink"
                          onClick={() => {
                            setListView(false);
                            setSelected(a);
                          }}
                        >
                          {a.name}
                          {favorites.some(
                            (f) => f.toLowerCase() === a.name.toLowerCase(),
                          ) && (
                            <span className="ml-2 text-starlight" aria-label="favorite">
                              ★
                            </span>
                          )}
                        </button>
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
            </div>
          </div>
        </div>
      ) : (
        <GalaxyScene
          data={data}
          mode="full"
          selectedId={selected?.id ?? null}
          highlightNames={favorites}
          onSelect={setSelected}
          className="absolute inset-0"
        />
      )}

      {/* top-left: hint + view toggle */}
      {data && (
        <div className="absolute left-4 top-4 z-10 flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => setListView((v) => !v)}
            className="bg-void/70 backdrop-blur"
          >
            {listView ? "3D view" : "List view"}
          </Button>
          {!listView && (
            <p className="hidden rounded-full border border-line bg-void/70 px-3 py-1.5 font-mono text-[10px] uppercase tracking-widest text-muted backdrop-blur md:block">
              drag to orbit · scroll to zoom · click a star
            </p>
          )}
        </div>
      )}

      {/* star detail panel — the second sanctioned glass surface */}
      <AnimatePresence>
        {selected && !listView && (
          <motion.aside
            key={selected.id}
            initial={{ opacity: 0, x: 40 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: 40 }}
            transition={{ duration: 0.45, ease }}
            className="glass-panel absolute bottom-4 right-4 top-4 z-10 flex w-[min(22rem,calc(100vw-2rem))] flex-col overflow-y-auto p-6"
            aria-label={`Details for ${selected.name}`}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="font-mono text-[10px] uppercase tracking-[0.3em] text-starlight">
                  {selected.genres.join(" · ")}
                </p>
                <h2 className="mt-2 font-display text-2xl font-bold text-ink">
                  {selected.name}
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setSelected(null)}
                aria-label="Close details"
                className="rounded-full px-2.5 py-1 text-muted transition-colors hover:bg-surface-2 hover:text-ink"
              >
                ×
              </button>
            </div>

            <div className="mt-4 flex items-center gap-3">
              <div className="h-1 flex-1 overflow-hidden rounded-full bg-surface-2">
                <div
                  className="h-full rounded-full bg-starlight"
                  style={{ width: `${selected.popularity * 100}%` }}
                />
              </div>
              <span className="font-mono text-xs text-muted">
                gravity {(selected.popularity * 100).toFixed(0)}
              </span>
            </div>

            {favorites.some(
              (f) => f.toLowerCase() === selected.name.toLowerCase(),
            ) && (
              <Badge tone="starlight" className="mt-4 self-start">
                ★ in your chart
              </Badge>
            )}

            <h3 className="mt-8 text-sm font-medium text-muted">
              Nearest stars
            </h3>
            {detail ? (
              <ul className="mt-3 space-y-1">
                {detail.neighbors.map((n) => (
                  <li key={n.id}>
                    <button
                      type="button"
                      onClick={() => travelTo(n.id)}
                      className="group flex w-full items-center justify-between rounded-control px-2 py-2 text-left transition-colors hover:bg-surface-2"
                    >
                      <span className="text-sm text-ink">{n.name}</span>
                      <span className="font-mono text-xs text-muted group-hover:text-starlight">
                        {(n.similarity * 100).toFixed(0)}% · travel →
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="mt-3 space-y-2">
                <Skeleton className="h-8 w-full" />
                <Skeleton className="h-8 w-full" />
                <Skeleton className="h-8 w-2/3" />
              </div>
            )}
          </motion.aside>
        )}
      </AnimatePresence>
    </main>
  );
}
