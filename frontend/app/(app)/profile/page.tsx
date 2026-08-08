"use client";

import { AnimatePresence, motion } from "framer-motion";
import Link from "next/link";
import { useEffect, useState } from "react";

import TraitMeters from "@/components/dashboard/TraitMeters";
import SpotifyMark from "@/components/spotify/SpotifyMark";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Badge, Card, ErrorText, Label, Skeleton } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";
import type { MusicProfile, Personality, TimelineEntry } from "@/lib/types";

const GENRES = [
  "indie rock", "dream pop", "electronic", "techno", "hip-hop", "jazz",
  "classical", "metal", "folk", "r&b", "pop", "ambient", "punk", "soul",
  "house", "shoegaze",
];

const ease = [0.22, 1, 0.36, 1] as const;

export default function ProfilePage() {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [artists, setArtists] = useState<string[]>([]);
  const [artistInput, setArtistInput] = useState("");
  const [genres, setGenres] = useState<string[]>([]);
  const [freeText, setFreeText] = useState("");
  const [timeline, setTimeline] = useState<TimelineEntry[]>([]);
  const [result, setResult] = useState<Personality | null>(null);

  useEffect(() => {
    fetch("/api/backend/users/me")
      .then((r) => (r.ok ? r.json() : null))
      .then((me: { music_profile: MusicProfile | null } | null) => {
        const p = me?.music_profile;
        if (p) {
          setArtists(p.favorite_artists);
          setGenres(p.favorite_genres);
          setFreeText(p.free_text ?? "");
          setTimeline(p.timeline);
        }
      })
      .finally(() => setLoading(false));
  }, []);

  function addArtist() {
    const name = artistInput.trim();
    if (!name || artists.some((a) => a.toLowerCase() === name.toLowerCase()))
      return;
    if (artists.length >= 25) return;
    setArtists([...artists, name]);
    setArtistInput("");
  }

  function toggleGenre(g: string) {
    setGenres((prev) =>
      prev.includes(g)
        ? prev.filter((x) => x !== g)
        : prev.length < 10
          ? [...prev, g]
          : prev,
    );
  }

  async function save() {
    setError(null);
    if (genres.length === 0) {
      setError("Pick at least one genre — that's what lights the stars.");
      return;
    }
    setSaving(true);
    const res = await fetch("/api/backend/profile/music", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        favorite_artists: artists,
        favorite_genres: genres,
        free_text: freeText || null,
        timeline: timeline.filter((t) => t.era.trim() || t.note.trim()),
      }),
    }).catch(() => null);
    setSaving(false);
    if (!res?.ok) {
      setError("Couldn't save — is the backend running?");
      return;
    }
    const data = (await res.json()) as { personality: Personality };
    setResult(data.personality);
  }

  if (loading) {
    return (
      <main className="mx-auto max-w-3xl space-y-4 px-6 py-10">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-40 w-full" />
        <Skeleton className="h-64 w-full" />
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-3xl px-6 py-10">
      <h1 className="font-display text-3xl font-bold">The taste survey</h1>
      <p className="mt-2 max-w-xl leading-relaxed text-muted">
        Everything here feeds the analysis. More signal, sharper DNA — but even
        three genres are enough for first light.
      </p>

      <Link href="/import" className="mt-8 block">
        <Card className="transition-colors duration-150 hover:border-faint">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <span className="text-success">
                <SpotifyMark className="h-6 w-6" />
              </span>
              <div>
                <p className="font-medium text-ink">
                  Import from Spotify instead
                </p>
                <p className="text-sm text-muted">
                  Real listening history beats a form — top artists, eras, and
                  playlist names in one pass.
                </p>
              </div>
            </div>
            <span aria-hidden className="shrink-0 text-muted">
              →
            </span>
          </div>
        </Card>
      </Link>

      <Card className="mt-4">
        <Label>Genres you live in</Label>
        <p className="mt-1 text-xs text-muted">
          Choose up to 10 — these place your constellations.
        </p>
        <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Genres">
          {GENRES.map((g) => {
            const active = genres.includes(g);
            return (
              <button
                key={g}
                type="button"
                onClick={() => toggleGenre(g)}
                aria-pressed={active}
                className={cn(
                  "rounded-full border px-3.5 py-1.5 text-sm transition-colors duration-150",
                  active
                    ? "border-transparent bg-ember text-white"
                    : "border-line bg-transparent text-muted hover:border-faint hover:text-ink",
                )}
              >
                {g}
              </button>
            );
          })}
        </div>
      </Card>

      <Card className="mt-4">
        <Label htmlFor="artist-input">Artists you'd defend at 2 a.m.</Label>
        <div className="mt-3 flex gap-2">
          <Input
            id="artist-input"
            value={artistInput}
            onChange={(e) => setArtistInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                addArtist();
              }
            }}
            placeholder="Type a name, press Enter"
          />
          <Button type="button" variant="outline" onClick={addArtist}>
            Add
          </Button>
        </div>
        {artists.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2">
            {artists.map((a) => (
              <span
                key={a}
                className="inline-flex items-center gap-1.5 rounded-full bg-surface-2 py-1 pl-3 pr-1.5 text-sm text-ink"
              >
                {a}
                <button
                  type="button"
                  onClick={() => setArtists(artists.filter((x) => x !== a))}
                  aria-label={`Remove ${a}`}
                  className="rounded-full px-1.5 text-muted transition-colors hover:bg-surface hover:text-ink"
                >
                  ×
                </button>
              </span>
            ))}
          </div>
        )}
      </Card>

      <Card className="mt-4">
        <Label htmlFor="free-text">In your own words</Label>
        <p className="mt-1 text-xs text-muted">
          What do you listen for? The NLP engine reads this for emotion and
          sentiment — it genuinely changes your result.
        </p>
        <Textarea
          id="free-text"
          rows={4}
          className="mt-3"
          maxLength={2000}
          value={freeText}
          onChange={(e) => setFreeText(e.target.value)}
          placeholder="Late-night driving music. Songs that feel like remembering something that hasn't happened yet…"
        />
      </Card>

      <Card className="mt-4">
        <Label>Your musical timeline</Label>
        <p className="mt-1 text-xs text-muted">
          Optional — a few eras of your listening life.
        </p>
        <div className="mt-4 space-y-3">
          {timeline.map((entry, i) => (
            <div key={i} className="flex gap-2">
              <Input
                aria-label={`Era ${i + 1}`}
                className="w-32 shrink-0"
                placeholder="2016–2019"
                value={entry.era}
                onChange={(e) =>
                  setTimeline(
                    timeline.map((t, j) =>
                      j === i ? { ...t, era: e.target.value } : t,
                    ),
                  )
                }
              />
              <Input
                aria-label={`Note for era ${i + 1}`}
                placeholder="the emo years, no regrets"
                value={entry.note}
                onChange={(e) =>
                  setTimeline(
                    timeline.map((t, j) =>
                      j === i ? { ...t, note: e.target.value } : t,
                    ),
                  )
                }
              />
              <Button
                type="button"
                variant="ghost"
                aria-label={`Remove era ${i + 1}`}
                onClick={() => setTimeline(timeline.filter((_, j) => j !== i))}
              >
                ×
              </Button>
            </div>
          ))}
          {timeline.length < 8 && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() =>
                setTimeline([...timeline, { era: "", genres: [], note: "" }])
              }
            >
              + Add an era
            </Button>
          )}
        </div>
      </Card>

      <div className="mt-6 flex items-center gap-4">
        <Button size="lg" onClick={save} loading={saving} className="ember-glow">
          Compute my DNA
        </Button>
        <ErrorText>{error}</ErrorText>
      </div>

      <AnimatePresence>
        {result && (
          <motion.div
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.7, ease }}
            className="mt-8"
          >
            <Card className="border-starlight/30">
              <p className="font-mono text-[11px] uppercase tracking-[0.3em] text-starlight">
                sequencing complete
              </p>
              <h2 className="mt-3 font-display text-3xl font-bold">
                {result.archetype}
              </h2>
              <p className="mt-2 italic text-muted">"{result.tagline}"</p>
              <div className="mt-6 max-w-md">
                <TraitMeters traits={result.traits} accent="starlight" />
              </div>
              <div className="mt-6 flex gap-3">
                <Link href="/galaxy">
                  <Button>See your galaxy</Button>
                </Link>
                <Link href="/dashboard">
                  <Button variant="outline">Full report</Button>
                </Link>
              </div>
            </Card>
          </motion.div>
        )}
      </AnimatePresence>
    </main>
  );
}
