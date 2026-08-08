"use client";

import { useRef } from "react";

import SpotifyMark from "@/components/spotify/SpotifyMark";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/primitives";
import type { SpotifyStatus } from "@/lib/types";

/**
 * Two routes to the same result, presented honestly.
 *
 * Connecting is instant but Spotify only permits it for accounts the app
 * owner has explicitly granted access to — that's a platform policy, not
 * something the app can work around. Uploading the data export works for
 * everyone, always, and actually carries *more* history than the API will
 * ever hand over. Neither is hidden behind the other.
 */

function Step({ n, children }: { n: number; children: React.ReactNode }) {
  return (
    <li className="flex gap-3">
      <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-surface-2 font-mono text-[10px] text-starlight">
        {n}
      </span>
      <span className="text-sm leading-relaxed text-muted">{children}</span>
    </li>
  );
}

export function SpotifyConnectCard({
  status,
  busy,
  onImport,
  onDisconnect,
}: {
  status: SpotifyStatus | null;
  busy: boolean;
  onImport: () => void;
  onDisconnect: () => void;
}) {
  const connected = Boolean(status?.connected);

  return (
    <Card className="flex h-full flex-col">
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className={connected ? "text-success" : "text-muted"}>
            <SpotifyMark className="h-6 w-6" />
          </span>
          <div>
            <p className="font-medium text-ink">Connect Spotify</p>
            <p className="text-xs text-muted">
              {connected
                ? `Connected as ${status?.display_name ?? "your account"}`
                : "Instant · needs access from the app owner"}
            </p>
          </div>
        </div>
        {connected && (
          <button
            type="button"
            onClick={onDisconnect}
            className="rounded-control px-2 py-1 text-xs text-muted transition-colors hover:bg-surface-2 hover:text-ink"
          >
            Disconnect
          </button>
        )}
      </div>

      <dl className="mt-5 space-y-2 text-sm">
        <div className="flex gap-2">
          <dt className="w-16 shrink-0 text-muted">Reads</dt>
          <dd className="text-ink">
            top artists and tracks, saved songs and albums, followed artists,
            recent plays, playlist names
          </dd>
        </div>
        <div className="flex gap-2">
          <dt className="w-16 shrink-0 text-muted">Never</dt>
          <dd className="text-ink">
            plays music, changes your library, follows anyone, or posts
          </dd>
        </div>
      </dl>

      <div className="mt-auto pt-6">
        {connected ? (
          <>
            <Button className="ember-glow w-full" onClick={onImport} loading={busy}>
              {status?.last_import_at ? "Re-read my library" : "Build my DNA"}
            </Button>
            {status?.last_import_at && (
              <p className="mt-2 text-center text-xs text-faint">
                Last read {new Date(status.last_import_at + "Z").toLocaleString()}
              </p>
            )}
          </>
        ) : (
          <>
            <a href="/api/spotify/connect" className="block">
              <Button variant="outline" className="w-full">
                <SpotifyMark className="h-5 w-5" />
                Connect Spotify
              </Button>
            </a>
            <p className="mt-3 text-xs leading-relaxed text-faint">
              Spotify restricts new apps to accounts the developer has added by
              hand. If it refuses you, use the upload instead — it works for
              everyone and gives more.
            </p>
          </>
        )}
      </div>
    </Card>
  );
}

export function UploadCard({
  busy,
  onUpload,
}: {
  busy: boolean;
  onUpload: (file: File) => void;
}) {
  const ref = useRef<HTMLInputElement>(null);

  return (
    <Card className="flex h-full flex-col border-starlight/25">
      <div className="flex items-center gap-3">
        <span className="text-starlight">
          <svg viewBox="0 0 24 24" className="h-6 w-6 fill-current" aria-hidden>
            <path d="M12 3a1 1 0 0 1 .7.3l4 4a1 1 0 1 1-1.4 1.4L13 6.4V15a1 1 0 1 1-2 0V6.4L8.7 8.7a1 1 0 0 1-1.4-1.4l4-4A1 1 0 0 1 12 3ZM5 15a1 1 0 0 1 1 1v3h12v-3a1 1 0 1 1 2 0v4a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1v-4a1 1 0 0 1 1-1Z" />
          </svg>
        </span>
        <div>
          <p className="font-medium text-ink">Upload your Spotify data</p>
          <p className="text-xs text-muted">
            Works for everyone · years of history
          </p>
        </div>
      </div>

      <p className="mt-5 text-sm leading-relaxed text-muted">
        Spotify's API can only show the last 50 plays. Your data export
        contains <span className="text-ink">every song you have ever
        played</span> — often years of it — which makes for a far sharper
        result.
      </p>

      <ol className="mt-5 space-y-3">
        <Step n={1}>
          Open{" "}
          <a
            href="https://www.spotify.com/account/privacy/"
            target="_blank"
            rel="noreferrer noopener"
            className="text-starlight hover:underline"
          >
            Spotify → Account → Privacy
          </a>
        </Step>
        <Step n={2}>
          Tick <span className="text-ink">Extended streaming history</span> and
          request the download
        </Step>
        <Step n={3}>
          Confirm the email Spotify sends, then wait — it usually arrives
          within a few days
        </Step>
        <Step n={4}>Upload the .zip here, exactly as it arrived</Step>
      </ol>

      <div className="mt-auto pt-6">
        <input
          ref={ref}
          type="file"
          accept=".zip,.json,application/zip,application/json"
          className="sr-only"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) onUpload(f);
          }}
        />
        <Button
          className="ember-glow w-full"
          onClick={() => ref.current?.click()}
          loading={busy}
        >
          Upload my export
        </Button>
        <p className="mt-3 text-xs text-faint">
          Nothing is stored but the analysis — the file is read and discarded.
        </p>
      </div>
    </Card>
  );
}
