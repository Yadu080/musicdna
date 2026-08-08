"use client";

import { useCallback, useEffect, useState } from "react";

import {
  AudioPanel,
  ImagePanel,
  LyricsPanel,
  PlaylistPanel,
} from "@/components/analyze/Panels";
import { Card } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";
import type { SavedAnalysis } from "@/lib/types";

type Tab = "lyrics" | "image" | "playlist" | "audio";

const TABS: { id: Tab; label: string; blurb: string }[] = [
  { id: "lyrics", label: "Lyrics", blurb: "Emotional weather from words" },
  { id: "image", label: "Album art", blurb: "Palette, mood and style" },
  { id: "playlist", label: "Playlists", blurb: "How you name things" },
  { id: "audio", label: "Audio", blurb: "Tempo and energy from waveform" },
];

const KIND_LABEL: Record<string, string> = {
  lyrics: "Lyrics",
  image: "Album art",
  playlist: "Playlists",
  audio: "Audio",
};

function summarize(entry: SavedAnalysis): string {
  const r = entry.result as Record<string, unknown>;
  switch (entry.kind) {
    case "lyrics":
      return `${r.dominant_emotion ?? "—"} · sentiment ${
        typeof r.sentiment === "number" ? r.sentiment.toFixed(2) : "—"
      }`;
    case "image":
      return `${r.mood ?? "—"} · ${r.style ?? "—"}`;
    case "playlist":
      return `${r.naming_style ?? "—"} · ${r.count ?? 0} names`;
    case "audio":
      return `${r.tempo_bpm ?? "—"} BPM`;
    default:
      return "";
  }
}

export default function AnalyzePage() {
  const [tab, setTab] = useState<Tab>("lyrics");
  const [history, setHistory] = useState<SavedAnalysis[]>([]);

  const loadHistory = useCallback(() => {
    fetch("/api/backend/analyze/history")
      .then((r) => (r.ok ? r.json() : null))
      .then((body: { analyses: SavedAnalysis[] } | null) => {
        if (body) setHistory(body.analyses);
      })
      .catch(() => null);
  }, []);

  useEffect(() => loadHistory(), [loadHistory]);

  return (
    <main className="mx-auto max-w-3xl px-6 py-10">
      <h1 className="font-display text-3xl font-bold">The lab</h1>
      <p className="mt-2 max-w-xl leading-relaxed text-muted">
        Four analyzers, run on whatever you feed them. Nothing here is a
        mock-up — every number is computed on the spot, and every run is
        saved to your history below.
      </p>

      <div
        role="tablist"
        aria-label="Analyzers"
        className="mt-8 flex flex-wrap gap-2"
      >
        {TABS.map((t) => {
          const active = tab === t.id;
          return (
            <button
              key={t.id}
              role="tab"
              type="button"
              aria-selected={active}
              onClick={() => setTab(t.id)}
              className={cn(
                "rounded-control border px-4 py-2 text-left transition-colors duration-150",
                active
                  ? "border-transparent bg-surface text-ink"
                  : "border-line text-muted hover:border-faint hover:text-ink",
              )}
            >
              <span className="block text-sm font-medium">{t.label}</span>
              <span className="block text-xs text-muted">{t.blurb}</span>
            </button>
          );
        })}
      </div>

      <div className="mt-6">
        {tab === "lyrics" && <LyricsPanel onSaved={loadHistory} />}
        {tab === "image" && <ImagePanel onSaved={loadHistory} />}
        {tab === "playlist" && <PlaylistPanel onSaved={loadHistory} />}
        {tab === "audio" && <AudioPanel onSaved={loadHistory} />}
      </div>

      <Card className="mt-10">
        <h2 className="text-sm font-medium text-muted">Saved analyses</h2>
        {history.length === 0 ? (
          <p className="mt-3 text-sm text-muted">
            Nothing analysed yet. Every run you do above is kept here.
          </p>
        ) : (
          <ul className="mt-4 divide-y divide-[var(--border)]">
            {history.slice(0, 12).map((entry) => (
              <li
                key={entry.id}
                className="flex items-center justify-between gap-4 py-3"
              >
                <div className="min-w-0">
                  <p className="text-sm text-ink">
                    {KIND_LABEL[entry.kind] ?? entry.kind}
                  </p>
                  <p className="truncate text-xs text-muted">
                    {summarize(entry)}
                  </p>
                </div>
                <span className="shrink-0 font-mono text-[11px] text-faint">
                  {new Date(entry.created_at + "Z").toLocaleDateString()}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </main>
  );
}
