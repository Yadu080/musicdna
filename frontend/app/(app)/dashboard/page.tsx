import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import Image from "next/image";

import FeatureRadar from "@/components/dashboard/FeatureRadar";
import TraitMeters from "@/components/dashboard/TraitMeters";
import SpotifyMark from "@/components/spotify/SpotifyMark";
import { Button } from "@/components/ui/button";
import { Badge, Card } from "@/components/ui/primitives";
import { backendCall, backendFetch, backendReachable } from "@/lib/api";
import type { ApiUser, MusicProfile, Recommendation } from "@/lib/types";

export const metadata: Metadata = { title: "Dashboard" };

interface MeResponse {
  user: ApiUser;
  music_profile: MusicProfile | null;
  followers: number;
  following: number;
}

export default async function DashboardPage() {
  const result = await backendCall<MeResponse>("/users/me");

  // A stale session and a dead API look the same from here unless you ask.
  // Sending someone to restart a backend that is already running is worse
  // than showing nothing, so separate the two.
  if (!result.ok && result.reason === "unauthorized") {
    redirect("/login?stale=1&from=/dashboard");
  }

  const me = result.ok ? result.data : null;
  const profile = me?.music_profile ?? null;
  const recs = profile
    ? await backendFetch<{ recommendations: Recommendation[] }>(
        "/recommendations",
      )
    : null;

  if (!me) {
    // Ask the API before blaming it.
    const alive = await backendReachable();
    return (
      <main className="mx-auto max-w-3xl px-6 py-24 text-center">
        <h1 className="font-display text-2xl font-bold">
          {alive ? "Couldn't load your profile" : "The observatory is offline"}
        </h1>
        {alive ? (
          <>
            <p className="mx-auto mt-3 max-w-md text-muted">
              The API is running and healthy, so this isn't a server problem —
              the request for your profile was rejected. Signing in again
              almost always clears it.
            </p>
            <Link href="/login?stale=1" className="mt-8 inline-block">
              <Button size="lg">Sign in again</Button>
            </Link>
          </>
        ) : (
          <p className="mx-auto mt-3 max-w-md text-muted">
            The MusicDNA backend isn't responding. Start it with{" "}
            <code className="font-mono text-sm">
              ./.venv/bin/uvicorn main:app --reload --port 8000
            </code>{" "}
            in <code className="font-mono text-sm">backend/</code>, then
            reload.
          </p>
        )}
      </main>
    );
  }

  if (!profile) {
    return (
      <main className="mx-auto max-w-3xl px-6 py-24">
        <div className="rounded-card border border-line bg-surface p-10 text-center">
          <p className="font-mono text-[11px] uppercase tracking-[0.3em] text-starlight">
            first light
          </p>
          <h1 className="mt-4 font-display text-3xl font-bold">
            Your sky is still dark, {me.user.display_name ?? me.user.username}.
          </h1>
          <p className="mx-auto mt-3 max-w-md leading-relaxed text-muted">
            Connect Spotify and MusicDNA reads what you actually play — or
            tell it a few artists and genres by hand. Either one is enough to
            compute your first archetype and light your stars.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-3">
            <Link href="/import">
              <Button size="lg" className="ember-glow">
                Import from Spotify
              </Button>
            </Link>
            <Link href="/profile">
              <Button size="lg" variant="outline">
                Fill in the survey
              </Button>
            </Link>
          </div>
        </div>
      </main>
    );
  }

  const p = profile.personality;
  const insights = profile.insights;

  return (
    <main className="mx-auto max-w-7xl px-4 py-10 md:px-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl font-bold">
            {me.user.display_name ?? me.user.username}
          </h1>
          <p className="mt-1 text-sm text-muted">
            {me.followers} follower{me.followers === 1 ? "" : "s"} ·{" "}
            {me.following} following · profile{" "}
            {me.user.is_public ? "public" : "private"}
          </p>
        </div>
        <Link href="/galaxy">
          <Button variant="outline">Enter your galaxy →</Button>
        </Link>
      </div>

      {profile.source === "spotify" && insights && (
        <p className="mt-4 flex flex-wrap items-center gap-2 text-sm text-muted">
          <span className="text-success">
            <SpotifyMark />
          </span>
          Built from {insights.counts.artists} artists,{" "}
          {insights.counts.tracks} tracks and {insights.counts.playlists}{" "}
          playlists in your Spotify history.
          <Link href="/import" className="text-starlight hover:underline">
            Re-read
          </Link>
        </p>
      )}

      <div className="mt-8 grid items-start gap-4 lg:grid-cols-[1.2fr_1fr]">
        {/* DNA card */}
        <Card className="relative overflow-hidden">
          <div
            aria-hidden
            className="pointer-events-none absolute -right-24 -top-24 h-64 w-64 rounded-full opacity-20 blur-3xl"
            style={{
              background:
                "radial-gradient(circle, oklch(0.62 0.185 29), transparent 70%)",
            }}
          />
          <p className="font-mono text-[11px] uppercase tracking-[0.3em] text-starlight">
            musical archetype
          </p>
          <h2 className="mt-3 font-display text-4xl font-bold">{p.archetype}</h2>
          <p className="mt-2 italic text-muted">"{p.tagline}"</p>
          <div className="mt-8 max-w-md">
            <TraitMeters traits={p.traits} />
          </div>
          {p.dominant_emotion && (
            <p className="mt-6 text-sm text-muted">
              Your own words read as{" "}
              <span className="text-starlight">{p.dominant_emotion}</span> ·
              spanning {p.genre_breadth} genre
              {p.genre_breadth === 1 ? "" : "s"}
            </p>
          )}
        </Card>

        {/* Radar */}
        <Card>
          <h2 className="text-sm font-medium text-muted">Acoustic profile</h2>
          <div className="mt-4">
            <FeatureRadar features={profile.audio_features} />
          </div>
          <p className="mt-2 text-center font-mono text-[11px] uppercase tracking-widest text-faint">
            derived from your genres + free text
          </p>
        </Card>
      </div>

      <div className="mt-4 grid items-start gap-4 lg:grid-cols-[1fr_1.2fr]">
        {/* Favorites */}
        <Card>
          <h2 className="text-sm font-medium text-muted">Charted so far</h2>
          <div className="mt-4 flex flex-wrap gap-2">
            {profile.favorite_genres.map((g) => (
              <Badge key={g} tone="starlight">
                {g}
              </Badge>
            ))}
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            {profile.favorite_artists.map((a) => (
              <Badge key={a}>{a}</Badge>
            ))}
          </div>
          {profile.timeline.length > 0 && (
            <ol className="mt-6 space-y-4 border-t border-line pt-5">
              {profile.timeline.map((entry, i) => (
                <li key={i} className="flex gap-4">
                  <span className="w-28 shrink-0 font-mono text-xs text-starlight">
                    {entry.era}
                  </span>
                  <p className="text-sm leading-relaxed text-muted">
                    {entry.note}
                  </p>
                </li>
              ))}
            </ol>
          )}
          <Link
            href="/profile"
            className="mt-6 inline-block text-sm text-starlight hover:underline"
          >
            Refine your chart →
          </Link>
        </Card>

        {/* Recommendations */}
        <Card>
          <h2 className="text-sm font-medium text-muted">
            Stars you haven't visited yet
          </h2>
          {recs && recs.recommendations.length > 0 ? (
            <ul className="mt-4 divide-y divide-[var(--border)]">
              {recs.recommendations.slice(0, 6).map((r) => (
                <li
                  key={r.id}
                  className="flex items-center justify-between gap-4 py-3"
                >
                  <div>
                    <p className="font-medium text-ink">{r.name}</p>
                    <p className="text-xs text-muted">{r.genres.join(" · ")}</p>
                  </div>
                  <span className="shrink-0 font-mono text-xs text-starlight">
                    {(r.score * 100).toFixed(0)}% match
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 text-sm text-muted">
              Recommendations appear once your taste vector is computed.
            </p>
          )}
        </Card>
      </div>

      {insights && (
        <>
          <div className="mt-4 grid gap-4 md:grid-cols-3">
            <Card>
              <h2 className="text-sm font-medium text-muted">
                Distance from the charts
              </h2>
              <p className="mt-3 font-display text-2xl font-bold first-letter:uppercase">
                {insights.obscurity.label}
              </p>
              <div className="mt-4 h-1.5 overflow-hidden rounded-full bg-surface-2">
                <div
                  className="h-full rounded-full bg-starlight"
                  style={{ width: `${insights.obscurity.score * 100}%` }}
                />
              </div>
              <p className="mt-3 text-sm text-muted">
                Mean artist popularity{" "}
                <span className="font-mono text-starlight">
                  {insights.obscurity.mean_popularity ?? "—"}
                </span>
                /100
              </p>
            </Card>

            <Card>
              <h2 className="text-sm font-medium text-muted">Taste drift</h2>
              <p className="mt-3 font-display text-2xl font-bold first-letter:uppercase">
                {insights.drift.label}
              </p>
              {insights.drift.emerging.length > 0 && (
                <div className="mt-4 flex flex-wrap gap-1.5">
                  {insights.drift.emerging.map((g) => (
                    <Badge key={g} tone="ember">
                      ↑ {g}
                    </Badge>
                  ))}
                </div>
              )}
              {insights.drift.fading.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {insights.drift.fading.map((g) => (
                    <Badge key={g}>↓ {g}</Badge>
                  ))}
                </div>
              )}
            </Card>

            <Card>
              <h2 className="text-sm font-medium text-muted">
                Playlist voice
              </h2>
              <p className="mt-3 font-display text-2xl font-bold first-letter:uppercase">
                {insights.playlist_read.naming_style}
              </p>
              {insights.palette.length > 0 && (
                <>
                  <div className="mt-4 flex gap-1">
                    {insights.palette.map((s, i) => (
                      <div
                        key={`${s.hex}-${i}`}
                        className="h-8 flex-1 rounded"
                        style={{ background: s.hex }}
                        title={`${s.hex} · ${s.mood}`}
                      />
                    ))}
                  </div>
                  <p className="mt-2 font-mono text-[11px] text-faint">
                    palette from your artists' artwork
                  </p>
                </>
              )}
            </Card>
          </div>

          {insights.top_artists.length > 0 && (
            <Card className="mt-4">
              <h2 className="text-sm font-medium text-muted">
                Your brightest stars
              </h2>
              <ul className="mt-5 grid grid-cols-3 gap-4 sm:grid-cols-4 lg:grid-cols-8">
                {insights.top_artists.slice(0, 8).map((artist) => (
                  <li key={artist.id ?? artist.name}>
                    {artist.image ? (
                      <Image
                        src={artist.image}
                        alt={artist.name}
                        width={160}
                        height={160}
                        className="aspect-square w-full rounded-card object-cover"
                      />
                    ) : (
                      <div className="aspect-square w-full rounded-card bg-surface-2" />
                    )}
                    <p className="mt-2 truncate text-sm text-ink">
                      {artist.name}
                    </p>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </>
      )}
    </main>
  );
}
