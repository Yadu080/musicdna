"use client";

import { AnimatePresence, motion } from "framer-motion";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import ImportReveal from "@/components/spotify/ImportReveal";
import {
  SpotifyConnectCard,
  UploadCard,
} from "@/components/spotify/ConnectPanel";
import { ErrorText, Skeleton } from "@/components/ui/primitives";
import { useReducedMotion } from "@/hooks/useReducedMotion";
import type { ImportSummary, SpotifyStatus } from "@/lib/types";

const ease = [0.22, 1, 0.36, 1] as const;

/** Errors a real person can actually hit, phrased so they know what to do
 *  next rather than what went wrong internally. */
const CONNECT_ERRORS: Record<string, string> = {
  denied:
    "Spotify wouldn't grant access to that account. New Spotify apps can only be used by accounts the developer has added by hand — so unless you've been added, use the data upload below instead. It works for everyone and reads far more.",
  not_configured:
    "Spotify isn't set up on this deployment. You can still upload your Spotify data export below, or fill in the taste survey by hand.",
  localhost:
    "Open the app at http://127.0.0.1:3000 rather than localhost:3000 — Spotify only accepts the numeric loopback address for sign-in.",
  host_mismatch:
    "The Spotify redirect address points at a different host than the one you're on. Open the app at that address so sign-in and the callback match.",
  bad_state:
    "That sign-in attempt expired. Please start again.",
  no_code: "Spotify didn't complete the sign-in. Please try again.",
  token_exchange:
    "Spotify rejected the sign-in. The redirect address registered in the Spotify app needs to match this site exactly.",
  no_refresh_token:
    "Spotify didn't grant lasting access. Remove MusicDNA at spotify.com/account/apps and connect again.",
  profile_fetch: "Couldn't read your Spotify profile. Please try again.",
  link_failed: "Couldn't save the connection — is the server running?",
};

/** Real steps of the import, cycled as activity — not a progress bar
 *  pretending to know how far along it is. */
const ACTIVITY = [
  "Reading your library…",
  "Identifying every artist…",
  "Looking up genres…",
  "Weighting what you play most…",
  "Measuring how far from the charts you live…",
  "Resolving your archetype…",
];

function Pulse() {
  const reduced = useReducedMotion();
  return (
    <div aria-hidden className="relative mx-auto h-32 w-32">
      {[0, 1, 2].map((i) => (
        <motion.span
          key={i}
          className="absolute inset-0 rounded-full border border-ember"
          initial={{ scale: 0.4, opacity: 0.7 }}
          animate={
            reduced
              ? { scale: 0.8, opacity: 0.4 }
              : { scale: [0.4, 1.15], opacity: [0.7, 0] }
          }
          transition={
            reduced
              ? { duration: 0.2 }
              : {
                  duration: 2.6,
                  repeat: Infinity,
                  delay: i * 0.85,
                  ease: "easeOut",
                }
          }
        />
      ))}
      <span className="absolute inset-[42%] rounded-full bg-ember ember-glow" />
    </div>
  );
}

function ImportView() {
  const params = useSearchParams();
  const [status, setStatus] = useState<SpotifyStatus | null>(null);
  const [summary, setSummary] = useState<ImportSummary | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(
    CONNECT_ERRORS[params.get("error") ?? ""] ?? null,
  );
  const [activity, setActivity] = useState(0);
  const sentUri = params.get("sent");
  const [browsingOrigin, setBrowsingOrigin] = useState("");
  useEffect(() => setBrowsingOrigin(window.location.origin), []);

  const refresh = useCallback(async () => {
    const res = await fetch("/api/backend/spotify/status").catch(() => null);
    setStatus(res?.ok ? await res.json() : { connected: false });
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    if (!busy) return;
    const id = setInterval(
      () => setActivity((a) => (a + 1) % ACTIVITY.length),
      2200,
    );
    return () => clearInterval(id);
  }, [busy]);

  async function send(
    label: string,
    path: string,
    init: RequestInit,
  ): Promise<void> {
    setError(null);
    setBusy(label);
    setActivity(0);
    try {
      const res = await fetch(path, init);
      const body = await res.json();
      if (!res.ok) {
        setError(body?.error?.detail ?? "That didn't work. Please try again.");
      } else {
        setSummary(body as ImportSummary);
        void refresh();
      }
    } catch {
      setError("Couldn't reach the server. Is it running?");
    } finally {
      setBusy(null);
    }
  }

  function uploadHistory(file: File) {
    const form = new FormData();
    form.append("file", file);
    void send("upload", "/api/backend/spotify/import/history", {
      method: "POST",
      body: form,
    });
  }

  async function disconnect() {
    await fetch("/api/backend/spotify", { method: "DELETE" }).catch(() => null);
    void refresh();
    setSummary(null);
  }

  if (summary) return <ImportReveal summary={summary} />;

  return (
    <div className="mx-auto max-w-4xl px-6 py-16">
      <AnimatePresence mode="wait">
        {busy ? (
          <motion.div
            key="importing"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="py-16 text-center"
          >
            <Pulse />
            <h1 className="mt-10 font-display text-2xl font-bold">
              Reading your listening life
            </h1>
            <div className="mt-3 h-6">
              <AnimatePresence mode="wait">
                <motion.p
                  key={activity}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -6 }}
                  transition={{ duration: 0.4, ease }}
                  className="text-sm text-muted"
                >
                  {ACTIVITY[activity]}
                </motion.p>
              </AnimatePresence>
            </div>
            {busy === "upload" && (
              <p className="mt-6 text-xs text-faint">
                Large exports can take a minute — there may be years of plays
                in there.
              </p>
            )}
          </motion.div>
        ) : (
          <motion.div
            key="idle"
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, ease }}
          >
            <h1 className="font-display text-[clamp(2rem,5vw,3rem)] font-extrabold leading-[1.05]">
              Build your DNA from
              <br />
              what you actually play.
            </h1>
            <p className="mt-4 max-w-2xl leading-relaxed text-muted">
              Two ways in. Connecting is instant. Uploading your Spotify data
              export takes a few days to arrive but reads your whole listening
              history rather than the last fifty plays — so it produces a much
              richer result.
            </p>

            {status === null ? (
              <div className="mt-8 grid gap-4 md:grid-cols-2">
                <Skeleton className="h-80 w-full" />
                <Skeleton className="h-80 w-full" />
              </div>
            ) : (
              <div className="mt-8 grid items-stretch gap-4 md:grid-cols-2">
                <SpotifyConnectCard
                  status={status}
                  busy={busy === "connect"}
                  onImport={() =>
                    void send("connect", "/api/backend/spotify/import", {
                      method: "POST",
                    })
                  }
                  onDisconnect={disconnect}
                />
                <UploadCard busy={busy === "upload"} onUpload={uploadHistory} />
              </div>
            )}

            <div className="mt-4">
              <ErrorText>{error}</ErrorText>
              {sentUri && (
                <p className="mt-2 font-mono text-[11px] text-faint">
                  redirect sent: {sentUri}
                  <br />
                  you are on: {browsingOrigin}
                </p>
              )}
            </div>

            <div className="mt-10 border-t border-line pt-6">
              <p className="text-sm text-muted">
                Don't use Spotify?{" "}
                <button
                  type="button"
                  onClick={() =>
                    void send("sample", "/api/backend/spotify/import/demo", {
                      method: "POST",
                    })
                  }
                  className="rounded text-starlight underline-offset-2 hover:underline"
                >
                  See it run on a sample library
                </button>{" "}
                or{" "}
                <Link href="/profile" className="text-starlight hover:underline">
                  tell us your taste by hand
                </Link>
                .
              </p>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export default function ImportPage() {
  return (
    <Suspense>
      <ImportView />
    </Suspense>
  );
}
