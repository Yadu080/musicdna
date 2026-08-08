"use client";

import { signIn } from "next-auth/react";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";

const LABELS: Record<string, string> = {
  google: "Google",
  github: "GitHub",
  spotify: "Spotify",
};

const ICONS: Record<string, React.ReactNode> = {
  google: (
    <svg viewBox="0 0 24 24" className="h-4 w-4 fill-current" aria-hidden>
      <path d="M21.35 11.1H12v2.9h5.35c-.5 2.5-2.6 4.3-5.35 4.3a5.8 5.8 0 1 1 0-11.6c1.5 0 2.8.55 3.85 1.45l2.15-2.15A8.9 8.9 0 0 0 12 3.5a8.5 8.5 0 1 0 0 17c4.9 0 8.5-3.45 8.5-8.3 0-.37-.05-.74-.15-1.1Z" />
    </svg>
  ),
  github: (
    <svg viewBox="0 0 24 24" className="h-4 w-4 fill-current" aria-hidden>
      <path d="M12 2a10 10 0 0 0-3.16 19.49c.5.09.68-.22.68-.48v-1.7c-2.78.6-3.37-1.34-3.37-1.34-.45-1.16-1.11-1.47-1.11-1.47-.9-.62.07-.6.07-.6 1 .07 1.53 1.03 1.53 1.03.9 1.52 2.34 1.08 2.91.83.1-.65.35-1.09.63-1.34-2.22-.25-4.55-1.11-4.55-4.94 0-1.1.39-1.99 1.03-2.69-.1-.25-.45-1.27.1-2.64 0 0 .84-.27 2.75 1.02a9.58 9.58 0 0 1 5 0c1.91-1.3 2.75-1.02 2.75-1.02.55 1.37.2 2.39.1 2.64.64.7 1.03 1.6 1.03 2.69 0 3.84-2.34 4.68-4.57 4.93.36.31.68.92.68 1.85V21c0 .27.18.58.69.48A10 10 0 0 0 12 2Z" />
    </svg>
  ),
  spotify: (
    <svg viewBox="0 0 24 24" className="h-4 w-4 fill-current" aria-hidden>
      <path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20Zm4.59 14.42a.62.62 0 0 1-.86.21c-2.35-1.44-5.3-1.76-8.79-.97a.62.62 0 1 1-.28-1.22c3.82-.87 7.1-.5 9.72 1.12.3.18.39.57.21.86Zm1.22-2.72a.78.78 0 0 1-1.07.26c-2.69-1.65-6.79-2.13-9.97-1.17a.78.78 0 1 1-.45-1.5c3.63-1.1 8.15-.56 11.23 1.34.37.22.48.7.26 1.07Zm.11-2.83c-3.23-1.92-8.55-2.09-11.63-1.15a.94.94 0 1 1-.54-1.79c3.53-1.07 9.4-.87 13.12 1.34a.94.94 0 0 1-.95 1.6Z" />
    </svg>
  ),
};

export default function OAuthButtons({ callbackUrl }: { callbackUrl: string }) {
  const [providers, setProviders] = useState<string[]>([]);

  useEffect(() => {
    fetch("/api/auth/providers")
      .then((r) => (r.ok ? r.json() : {}))
      .then((p: Record<string, unknown>) =>
        setProviders(Object.keys(p).filter((id) => id !== "credentials")),
      )
      .catch(() => setProviders([]));
  }, []);

  if (providers.length === 0) return null;

  return (
    <>
      <div aria-hidden className="my-6 flex items-center gap-3">
        <div className="h-px flex-1 bg-line" />
        <span className="font-mono text-[10px] uppercase tracking-widest text-faint">
          or
        </span>
        <div className="h-px flex-1 bg-line" />
      </div>
      <div className="grid gap-2">
        {providers.map((id) => (
          <Button
            key={id}
            type="button"
            variant="outline"
            onClick={() => signIn(id, { callbackUrl })}
          >
            {ICONS[id]}
            Continue with {LABELS[id] ?? id}
          </Button>
        ))}
      </div>
    </>
  );
}
