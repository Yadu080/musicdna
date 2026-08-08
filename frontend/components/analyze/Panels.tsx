"use client";

import { motion } from "framer-motion";
import { useRef, useState } from "react";

import EmotionBars from "@/components/analyze/EmotionBars";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Badge, Card, ErrorText, Label } from "@/components/ui/primitives";
import type {
  AudioAnalysis,
  ImageAnalysis,
  LyricsAnalysis,
  PlaylistAnalysis,
} from "@/lib/types";

const ease = [0.22, 1, 0.36, 1] as const;

function Result({ children }: { children: React.ReactNode }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, ease }}
    >
      <Card className="mt-4">{children}</Card>
    </motion.div>
  );
}

function Engine({ engine }: { engine: string }) {
  return (
    <p className="mt-6 font-mono text-[11px] uppercase tracking-widest text-faint">
      engine · {engine}
    </p>
  );
}

async function post<T>(
  path: string,
  body: BodyInit,
  headers?: HeadersInit,
): Promise<{ ok: true; data: T } | { ok: false; error: string }> {
  try {
    const res = await fetch(path, { method: "POST", body, headers });
    const payload = await res.json();
    if (!res.ok) {
      return {
        ok: false,
        error: payload?.error?.detail ?? "That analysis failed.",
      };
    }
    return { ok: true, data: payload as T };
  } catch {
    return { ok: false, error: "Couldn't reach the server." };
  }
}

/* ------------------------------------------------------------- lyrics */

export function LyricsPanel({ onSaved }: { onSaved: () => void }) {
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<LyricsAnalysis | null>(null);

  async function run() {
    setError(null);
    if (text.trim().length < 10) {
      setError("Give it at least a line or two to read.");
      return;
    }
    setLoading(true);
    const res = await post<LyricsAnalysis>(
      "/api/backend/analyze/lyrics",
      JSON.stringify({ text }),
      { "Content-Type": "application/json" },
    );
    setLoading(false);
    if (res.ok) {
      setResult(res.data);
      onSaved();
    } else setError(res.error);
  }

  return (
    <>
      <Card>
        <Label htmlFor="lyrics">Paste a lyric</Label>
        <p className="mt-1 text-xs text-muted">
          A verse, a chorus, a whole song. The lexicon engine reads it for
          emotional weather, sentiment and recurring themes.
        </p>
        <Textarea
          id="lyrics"
          rows={7}
          className="mt-3"
          maxLength={20000}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={
            "Neon rain on the windshield, we drove until the city lights gave up…"
          }
        />
        <div className="mt-4 flex items-center gap-4">
          <Button onClick={run} loading={loading}>
            Read the weather
          </Button>
          <span className="font-mono text-xs text-faint">
            {text.trim() ? text.trim().split(/\s+/).length : 0} words
          </span>
          <ErrorText>{error}</ErrorText>
        </div>
      </Card>

      {result && (
        <Result>
          <div className="flex flex-wrap items-baseline justify-between gap-3">
            <h2 className="font-display text-2xl font-bold first-letter:uppercase">
              {result.dominant_emotion}
            </h2>
            <span className="font-mono text-sm text-starlight">
              sentiment {result.sentiment > 0 ? "+" : ""}
              {result.sentiment.toFixed(3)}
            </span>
          </div>

          <div className="mt-6">
            <EmotionBars emotions={result.emotions} />
          </div>

          {result.topics.length > 0 && (
            <div className="mt-6">
              <p className="text-sm text-muted">Themes</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {result.topics.map((t) => (
                  <Badge key={t} tone="starlight">
                    {t}
                  </Badge>
                ))}
              </div>
            </div>
          )}

          {result.keywords.length > 0 && (
            <div className="mt-4">
              <p className="text-sm text-muted">Words it kept returning to</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {result.keywords.map((w) => (
                  <Badge key={w}>{w}</Badge>
                ))}
              </div>
            </div>
          )}
          <Engine engine={result.engine} />
        </Result>
      )}
    </>
  );
}

/* -------------------------------------------------------------- image */

export function ImagePanel({ onSaved }: { onSaved: () => void }) {
  const [preview, setPreview] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ImageAnalysis | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  async function onFile(file: File) {
    setError(null);
    setResult(null);
    if (file.size > 15 * 1024 * 1024) {
      setError("That image is over the 15 MB limit.");
      return;
    }
    setPreview(URL.createObjectURL(file));
    setLoading(true);
    const form = new FormData();
    form.append("file", file);
    const res = await post<ImageAnalysis>("/api/backend/analyze/image", form);
    setLoading(false);
    if (res.ok) {
      setResult(res.data);
      onSaved();
    } else setError(res.error);
  }

  return (
    <>
      <Card>
        <Label>Upload album art</Label>
        <p className="mt-1 text-xs text-muted">
          k-means over the pixels extracts the palette, then hue and
          brightness resolve a mood and a visual style.
        </p>

        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            const file = e.dataTransfer.files?.[0];
            if (file) void onFile(file);
          }}
          className="mt-4 rounded-card border border-dashed border-line p-8 text-center transition-colors hover:border-faint"
        >
          {preview ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={preview}
              alt="The artwork you uploaded"
              className="mx-auto max-h-56 rounded-control object-contain"
            />
          ) : (
            <p className="text-sm text-muted">
              Drop an image here, or choose a file
            </p>
          )}
          <input
            ref={inputRef}
            type="file"
            accept="image/*"
            className="sr-only"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) void onFile(file);
            }}
          />
          <Button
            variant="outline"
            className="mt-5"
            loading={loading}
            onClick={() => inputRef.current?.click()}
          >
            {preview ? "Choose another" : "Choose a file"}
          </Button>
        </div>
        <div className="mt-3">
          <ErrorText>{error}</ErrorText>
        </div>
      </Card>

      {result && (
        <Result>
          <div className="flex flex-wrap items-baseline justify-between gap-3">
            <h2 className="font-display text-2xl font-bold first-letter:uppercase">
              {result.mood}
            </h2>
            <span className="font-mono text-sm text-starlight">
              {result.style}
            </span>
          </div>

          <div className="mt-6 flex overflow-hidden rounded-control">
            {result.palette.map((swatch, i) => (
              <motion.div
                key={`${swatch.hex}-${i}`}
                initial={{ opacity: 0, scaleY: 0.4 }}
                animate={{ opacity: 1, scaleY: 1 }}
                transition={{ duration: 0.5, ease, delay: i * 0.06 }}
                className="h-20"
                style={{
                  background: swatch.hex,
                  flexGrow: Math.max(swatch.share, 0.05),
                }}
                title={`${swatch.hex} · ${(swatch.share * 100).toFixed(0)}%`}
              />
            ))}
          </div>
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1">
            {result.palette.map((s, i) => (
              <span key={i} className="font-mono text-[11px] text-faint">
                {s.hex} {(s.share * 100).toFixed(0)}%
              </span>
            ))}
          </div>

          <dl className="mt-6 grid grid-cols-3 gap-4">
            {(
              [
                ["brightness", result.brightness],
                ["saturation", result.saturation],
                ["contrast", result.contrast],
              ] as const
            ).map(([label, value]) => (
              <div key={label}>
                <dt className="font-mono text-[10px] uppercase tracking-widest text-faint">
                  {label}
                </dt>
                <dd className="mt-1 font-mono text-lg text-starlight">
                  {value.toFixed(3)}
                </dd>
              </div>
            ))}
          </dl>
          <Engine engine={result.engine} />
        </Result>
      )}
    </>
  );
}

/* ----------------------------------------------------------- playlist */

export function PlaylistPanel({ onSaved }: { onSaved: () => void }) {
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<PlaylistAnalysis | null>(null);

  const titles = text
    .split("\n")
    .map((t) => t.trim())
    .filter(Boolean);

  async function run() {
    setError(null);
    if (titles.length === 0) {
      setError("Add at least one playlist name.");
      return;
    }
    setLoading(true);
    const res = await post<PlaylistAnalysis>(
      "/api/backend/analyze/playlist",
      JSON.stringify({ titles }),
      { "Content-Type": "application/json" },
    );
    setLoading(false);
    if (res.ok) {
      setResult(res.data);
      onSaved();
    } else setError(res.error);
  }

  return (
    <>
      <Card>
        <Label htmlFor="titles">Your playlist names</Label>
        <p className="mt-1 text-xs text-muted">
          One per line. How you name a playlist says as much as what's in it.
        </p>
        <Textarea
          id="titles"
          rows={7}
          className="mt-3"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={"songs for the drive home\n3am and the rain won't stop\nquiet light"}
        />
        <div className="mt-4 flex items-center gap-4">
          <Button onClick={run} loading={loading}>
            Read my naming voice
          </Button>
          <span className="font-mono text-xs text-faint">
            {titles.length} playlist{titles.length === 1 ? "" : "s"}
          </span>
          <ErrorText>{error}</ErrorText>
        </div>
      </Card>

      {result && (
        <Result>
          <h2 className="font-display text-2xl font-bold first-letter:uppercase">
            {result.naming_style}
          </h2>
          {result.dominant_emotion && (
            <p className="mt-2 text-sm text-muted">
              They read as{" "}
              <span className="text-starlight">{result.dominant_emotion}</span>.
            </p>
          )}
          <div className="mt-6">
            <EmotionBars emotions={result.emotions} max={4} />
          </div>
          {result.recurring_words.length > 0 && (
            <div className="mt-6">
              <p className="text-sm text-muted">Recurring words</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {result.recurring_words.map((w) => (
                  <Badge key={w}>{w}</Badge>
                ))}
              </div>
            </div>
          )}
          <Engine engine={result.engine} />
        </Result>
      )}
    </>
  );
}

/* -------------------------------------------------------------- audio */

export function AudioPanel({ onSaved }: { onSaved: () => void }) {
  const [name, setName] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AudioAnalysis | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  async function onFile(file: File) {
    setError(null);
    setResult(null);
    setName(file.name);
    setLoading(true);
    const form = new FormData();
    form.append("file", file);
    const res = await post<AudioAnalysis>("/api/backend/analyze/audio", form);
    setLoading(false);
    if (res.ok) {
      setResult(res.data);
      onSaved();
    } else setError(res.error);
  }

  return (
    <>
      <Card>
        <Label>Upload a track</Label>
        <p className="mt-1 text-xs text-muted">
          librosa measures tempo, energy, brightness and danceability from
          the waveform itself — the first 60 seconds, mono, to keep memory
          small.
        </p>
        <div className="mt-4 flex items-center gap-3">
          <Input
            readOnly
            value={name ?? ""}
            placeholder="No file chosen"
            className="cursor-default"
          />
          <input
            ref={inputRef}
            type="file"
            accept="audio/*"
            className="sr-only"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) void onFile(file);
            }}
          />
          <Button
            variant="outline"
            loading={loading}
            onClick={() => inputRef.current?.click()}
          >
            Choose audio
          </Button>
        </div>
        <div className="mt-3">
          <ErrorText>{error}</ErrorText>
        </div>
      </Card>

      {result && (
        <Result>
          <div className="flex flex-wrap items-baseline justify-between gap-3">
            <h2 className="font-display text-3xl font-bold">
              {result.tempo_bpm} <span className="text-lg text-muted">BPM</span>
            </h2>
            <span className="font-mono text-sm text-starlight">
              {result.beats_detected} beats · {result.duration_analyzed_s}s read
            </span>
          </div>
          <dl className="mt-6 grid grid-cols-2 gap-5 sm:grid-cols-4">
            {(
              [
                ["energy", result.energy],
                ["danceability", result.danceability],
                ["brightness", result.brightness],
                ["noisiness", result.noisiness],
              ] as const
            ).map(([label, value]) => (
              <div key={label}>
                <dt className="font-mono text-[10px] uppercase tracking-widest text-faint">
                  {label}
                </dt>
                <dd className="mt-1 font-mono text-lg text-starlight">
                  {value.toFixed(3)}
                </dd>
                <div className="mt-2 h-1 overflow-hidden rounded-full bg-surface-2">
                  <div
                    className="h-full rounded-full bg-ember"
                    style={{ width: `${Math.min(value, 1) * 100}%` }}
                  />
                </div>
              </div>
            ))}
          </dl>
          <Engine engine={result.engine} />
        </Result>
      )}
    </>
  );
}
