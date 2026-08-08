"use client";

import { motion } from "framer-motion";
import Image from "next/image";
import Link from "next/link";

import TraitMeters from "@/components/dashboard/TraitMeters";
import { Button } from "@/components/ui/button";
import { Badge, Card } from "@/components/ui/primitives";
import type { ImportSummary } from "@/lib/types";

const ease = [0.22, 1, 0.36, 1] as const;

/** Staged reveal of results that already exist — presentation, not fake
 * progress. Each block appears once the data is in hand. */
function Stage({
  children,
  index,
  className,
}: {
  children: React.ReactNode;
  index: number;
  className?: string;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 26 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.75, ease, delay: 0.15 + index * 0.16 }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

function AffinityBars({ affinities }: { affinities: ImportSummary["genre_affinities"] }) {
  const max = Math.max(...affinities.map((a) => a.weight), 0.01);
  return (
    <div className="space-y-2.5">
      {affinities.map((a, i) => (
        <div key={a.genre} className="flex items-center gap-3">
          <span className="w-28 shrink-0 truncate text-sm capitalize text-muted">
            {a.genre}
          </span>
          <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-2">
            <motion.div
              initial={{ width: 0 }}
              animate={{ width: `${(a.weight / max) * 100}%` }}
              transition={{ duration: 1, ease, delay: 0.6 + i * 0.06 }}
              className="h-full rounded-full bg-ember"
            />
          </div>
          <span className="w-10 shrink-0 text-right font-mono text-xs text-starlight">
            {(a.weight * 100).toFixed(0)}%
          </span>
        </div>
      ))}
    </div>
  );
}

export default function ImportReveal({ summary }: { summary: ImportSummary }) {
  const {
    personality,
    genre_affinities,
    obscurity,
    drift,
    eras,
    top_artists,
    playlist_read,
    palette,
    counts,
    genre_coverage,
  } = summary;

  return (
    <div className="mx-auto max-w-5xl px-6 pb-24">
      {summary.demo && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="mb-8 rounded-card border border-starlight/30 bg-starlight/5 p-4"
        >
          <p className="text-sm text-ink">
            <span className="font-medium text-starlight">Sample data.</span>{" "}
            This ran the real analysis pipeline over a synthetic library, so
            you can see exactly what an import produces. Nothing was saved to
            your profile.
          </p>
          <a href="/api/spotify/connect" className="mt-3 inline-block">
            <Button size="sm">Do it with my Spotify</Button>
          </a>
        </motion.div>
      )}

      <Stage index={0}>
        <p className="font-mono text-[11px] uppercase tracking-[0.3em] text-starlight">
          {summary.demo ? "sample sequencing" : "sequencing complete"}
        </p>
        <h1 className="mt-3 font-display text-[clamp(2.4rem,6vw,4rem)] font-extrabold leading-[1.02]">
          {personality.archetype}
        </h1>
        <p className="mt-3 text-lg italic text-muted">"{personality.tagline}"</p>
        <p className="mt-4 font-mono text-xs text-faint">
          built from {counts.artists} artists · {counts.tracks} tracks ·{" "}
          {counts.playlists} playlists
        </p>

        {summary.sources && (
          <dl className="mt-6 flex flex-wrap gap-x-6 gap-y-2 border-t border-line pt-5">
            {(
              [
                ["top artists", summary.sources.top_artists],
                ["top tracks", summary.sources.top_tracks],
                ["saved tracks", summary.sources.saved_tracks],
                ["followed", summary.sources.followed_artists],
                ["recently played", summary.sources.recently_played],
                ["playlists", summary.sources.playlists],
              ] as const
            ).map(([label, n]) => (
              <div key={label}>
                <dt className="font-mono text-[10px] uppercase tracking-widest text-faint">
                  {label}
                </dt>
                <dd
                  className={
                    n > 0
                      ? "font-mono text-sm text-starlight"
                      : "font-mono text-sm text-faint"
                  }
                >
                  {n}
                </dd>
              </div>
            ))}
          </dl>
        )}

        {summary.missing_scopes && summary.missing_scopes.length > 0 && (
          <div className="mt-6 rounded-card border border-ember/40 bg-ember/5 p-4">
            <p className="text-sm text-ink">
              This connection was made before MusicDNA could read your saved
              library, followed artists and recent plays — so those came back
              empty. Reconnecting grants them and makes the DNA sharper.
            </p>
            <a href="/api/spotify/connect" className="mt-3 inline-block">
              <Button size="sm">Reconnect for the full picture</Button>
            </a>
          </div>
        )}
      </Stage>

      <div className="mt-10 grid gap-4 md:grid-cols-2">
        <Stage index={1}>
          <Card className="h-full">
            <h2 className="text-sm font-medium text-muted">Your traits</h2>
            <div className="mt-5">
              <TraitMeters traits={personality.traits} accent="starlight" />
            </div>
          </Card>
        </Stage>

        <Stage index={2}>
          <Card className="h-full">
            <h2 className="text-sm font-medium text-muted">Genre gravity</h2>
            <div className="mt-5">
              <AffinityBars affinities={genre_affinities} />
            </div>
            {genre_coverage < 1 && (
              <p className="mt-4 font-mono text-[11px] text-faint">
                genres resolved for {Math.round(genre_coverage * 100)}% of your
                top artists
              </p>
            )}
          </Card>
        </Stage>
      </div>

      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <Stage index={3}>
          <Card className="h-full">
            <h2 className="text-sm font-medium text-muted">How far from the charts</h2>
            {obscurity.basis === "unavailable" ? (
              <>
                <p className="mt-4 font-display text-2xl font-bold text-muted">
                  Not measurable yet
                </p>
                <p className="mt-3 text-sm leading-relaxed text-muted">
                  Spotify no longer exposes artist popularity to apps without
                  extended quota, so there's nothing honest to compute this
                  from. Adding a free Last.fm API key restores it from
                  listener counts.
                </p>
              </>
            ) : (
              <>
                <p className="mt-4 font-display text-3xl font-bold first-letter:uppercase">
                  {obscurity.label}
                </p>
                <div className="mt-4 h-1.5 overflow-hidden rounded-full bg-surface-2">
                  <motion.div
                    initial={{ width: 0 }}
                    animate={{ width: `${obscurity.score * 100}%` }}
                    transition={{ duration: 1.1, ease, delay: 0.8 }}
                    className="h-full rounded-full bg-starlight"
                  />
                </div>
                <p className="mt-3 text-sm text-muted">
                  Mean {obscurity.basis ?? "popularity"} of your artists:{" "}
                  <span className="font-mono text-starlight">
                    {obscurity.mean_popularity ?? "—"}
                  </span>{" "}
                  out of 100.
                </p>
              </>
            )}
          </Card>
        </Stage>

        <Stage index={4}>
          <Card className="h-full">
            <h2 className="text-sm font-medium text-muted">Where you're heading</h2>
            <p className="mt-4 font-display text-3xl font-bold first-letter:uppercase">
              {drift.label}
            </p>
            {drift.emerging.length > 0 && (
              <p className="mt-4 text-sm text-muted">
                Rising:{" "}
                {drift.emerging.map((g) => (
                  <Badge key={g} tone="ember" className="mr-1.5">
                    {g}
                  </Badge>
                ))}
              </p>
            )}
            {drift.fading.length > 0 && (
              <p className="mt-3 text-sm text-muted">
                Receding:{" "}
                {drift.fading.map((g) => (
                  <Badge key={g} className="mr-1.5">
                    {g}
                  </Badge>
                ))}
              </p>
            )}
          </Card>
        </Stage>
      </div>

      {top_artists.length > 0 && (
        <Stage index={5} className="mt-4">
          <Card>
            <h2 className="text-sm font-medium text-muted">Your brightest stars</h2>
            <ul className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
              {top_artists.slice(0, 6).map((artist, i) => (
                <motion.li
                  key={artist.id ?? artist.name}
                  initial={{ opacity: 0, y: 14 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.6, ease, delay: 1 + i * 0.07 }}
                >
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
                  <p className="mt-2 truncate text-sm text-ink">{artist.name}</p>
                  <p className="truncate text-xs text-muted">{artist.genres[0]}</p>
                </motion.li>
              ))}
            </ul>
          </Card>
        </Stage>
      )}

      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <Stage index={6}>
          <Card className="h-full">
            <h2 className="text-sm font-medium text-muted">Your listening eras</h2>
            <ol className="mt-5 space-y-5">
              {eras.map((era) => (
                <li key={era.range}>
                  <p className="font-mono text-[11px] uppercase tracking-[0.25em] text-starlight">
                    {era.era}
                  </p>
                  <p className="mt-1.5 text-sm leading-relaxed text-muted">
                    {era.note}
                  </p>
                </li>
              ))}
            </ol>
          </Card>
        </Stage>

        <Stage index={7}>
          <Card className="h-full">
            <h2 className="text-sm font-medium text-muted">
              How you name your playlists
            </h2>
            {playlist_read.count > 0 ? (
              <>
                <p className="mt-4 font-display text-2xl font-bold first-letter:uppercase">
                  {playlist_read.naming_style}
                </p>
                {playlist_read.dominant_emotion && (
                  <p className="mt-2 text-sm text-muted">
                    They read as{" "}
                    <span className="text-starlight">
                      {playlist_read.dominant_emotion}
                    </span>
                    .
                  </p>
                )}
                {playlist_read.recurring_words.length > 0 && (
                  <div className="mt-4 flex flex-wrap gap-1.5">
                    {playlist_read.recurring_words.map((w) => (
                      <Badge key={w}>{w}</Badge>
                    ))}
                  </div>
                )}
              </>
            ) : (
              <p className="mt-4 text-sm text-muted">
                No playlists were readable on this account.
              </p>
            )}

            {palette.length > 0 && (
              <>
                <h3 className="mt-8 text-sm font-medium text-muted">
                  The colors you listen to
                </h3>
                <div className="mt-3 flex gap-1.5">
                  {palette.map((swatch, i) => (
                    <motion.div
                      key={`${swatch.hex}-${i}`}
                      initial={{ opacity: 0, scaleY: 0.3 }}
                      animate={{ opacity: 1, scaleY: 1 }}
                      transition={{ duration: 0.5, ease, delay: 1.3 + i * 0.06 }}
                      className="h-12 flex-1 rounded-control"
                      style={{ background: swatch.hex }}
                      title={`${swatch.hex} · ${swatch.mood}`}
                    />
                  ))}
                </div>
                <p className="mt-2 font-mono text-[11px] text-faint">
                  extracted from your top artists' artwork
                </p>
              </>
            )}
          </Card>
        </Stage>
      </div>

      <Stage index={8} className="mt-8 flex flex-wrap gap-3">
        <Link href="/galaxy">
          <Button size="lg" className="ember-glow">
            See it as a galaxy
          </Button>
        </Link>
        <Link href="/dashboard">
          <Button size="lg" variant="outline">
            Full report
          </Button>
        </Link>
      </Stage>
    </div>
  );
}
