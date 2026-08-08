"use client";

import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Card, ErrorText, Label, Skeleton } from "@/components/ui/primitives";
import { useGraphicsTier } from "@/hooks/useGraphicsTier";
import { cn } from "@/lib/utils";
import type { ApiUser, DeviceSession } from "@/lib/types";

export default function SettingsPage() {
  const [user, setUser] = useState<ApiUser | null>(null);
  const [sessions, setSessions] = useState<DeviceSession[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { tier, setTier, isAuto } = useGraphicsTier();

  useEffect(() => {
    Promise.all([
      fetch("/api/backend/users/me").then((r) => (r.ok ? r.json() : null)),
      fetch("/api/backend/auth/sessions").then((r) => (r.ok ? r.json() : [])),
    ])
      .then(([me, sess]: [{ user: ApiUser } | null, DeviceSession[]]) => {
        if (me) setUser(me.user);
        setSessions(Array.isArray(sess) ? sess : []);
      })
      .finally(() => setLoading(false));
  }, []);

  async function saveAccount(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!user) return;
    setSaving(true);
    setSaved(false);
    setError(null);
    const form = new FormData(e.currentTarget);
    const res = await fetch("/api/backend/users/me", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        display_name: String(form.get("display_name") || "") || null,
        bio: String(form.get("bio") || "") || null,
        is_public: form.get("is_public") === "on",
      }),
    }).catch(() => null);
    setSaving(false);
    if (res?.ok) {
      setSaved(true);
      setUser(await res.json());
    } else {
      setError("Couldn't save your profile.");
    }
  }

  async function revoke(id: string) {
    const res = await fetch(`/api/backend/auth/sessions/${id}`, {
      method: "DELETE",
    }).catch(() => null);
    if (res?.ok) setSessions((s) => s.filter((x) => x.id !== id));
  }

  if (loading) {
    return (
      <main className="mx-auto max-w-3xl space-y-4 px-6 py-10">
        <Skeleton className="h-10 w-48" />
        <Skeleton className="h-64 w-full" />
        <Skeleton className="h-40 w-full" />
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-3xl px-6 py-10">
      <h1 className="font-display text-3xl font-bold">Settings</h1>

      <Card className="mt-8">
        <h2 className="text-sm font-medium text-muted">Account</h2>
        {user ? (
          <form onSubmit={saveAccount} className="mt-4 space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="email">Email</Label>
                <Input id="email" value={user.email} disabled />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="username">Username</Label>
                <Input id="username" value={`@${user.username}`} disabled />
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="display_name">Display name</Label>
              <Input
                id="display_name"
                name="display_name"
                defaultValue={user.display_name ?? ""}
                placeholder="How you appear to others"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="bio">Bio</Label>
              <Textarea
                id="bio"
                name="bio"
                rows={3}
                maxLength={500}
                defaultValue={user.bio ?? ""}
                placeholder="Two lines about your listening life"
              />
            </div>
            <label className="flex items-center gap-3 text-sm text-ink">
              <input
                type="checkbox"
                name="is_public"
                defaultChecked={user.is_public}
                className="h-4 w-4 accent-[var(--ember)]"
              />
              Public profile — other listeners can find and compare with you
            </label>
            <div className="flex items-center gap-3">
              <Button type="submit" loading={saving}>
                Save changes
              </Button>
              {saved && <span className="text-sm text-success">Saved.</span>}
              <ErrorText>{error}</ErrorText>
            </div>
          </form>
        ) : (
          <p className="mt-3 text-sm text-muted">
            Couldn't load your account — is the backend running?
          </p>
        )}
      </Card>

      <Card className="mt-4">
        <h2 className="text-sm font-medium text-muted">Graphics</h2>
        <p className="mt-1 text-xs text-muted">
          The galaxy scales itself to your hardware. Current tier:{" "}
          <span className="font-mono text-starlight">
            {tier}
            {isAuto ? " (auto)" : ""}
          </span>
        </p>
        <div className="mt-4 flex flex-wrap gap-2">
          {(["auto", "low", "medium", "high"] as const).map((option) => {
            const active = option === "auto" ? isAuto : !isAuto && tier === option;
            return (
              <button
                key={option}
                type="button"
                onClick={() => setTier(option)}
                aria-pressed={active}
                className={cn(
                  "rounded-full border px-4 py-1.5 text-sm capitalize transition-colors duration-150",
                  active
                    ? "border-transparent bg-ember text-white"
                    : "border-line text-muted hover:border-faint hover:text-ink",
                )}
              >
                {option}
              </button>
            );
          })}
        </div>
      </Card>

      <Card className="mt-4">
        <h2 className="text-sm font-medium text-muted">Devices & sessions</h2>
        <ul className="mt-4 divide-y divide-[var(--border)]">
          {sessions.map((s) => (
            <li key={s.id} className="flex items-center justify-between gap-4 py-3">
              <div className="min-w-0">
                <p className="truncate text-sm text-ink">
                  {describeUserAgent(s.user_agent)}
                  {s.current && (
                    <span className="ml-2 font-mono text-[10px] uppercase tracking-wider text-success">
                      this device
                    </span>
                  )}
                </p>
                <p className="text-xs text-muted">
                  {s.ip ?? "unknown ip"} · active{" "}
                  {new Date(s.last_seen_at + "Z").toLocaleString()}
                </p>
              </div>
              {!s.current && (
                <Button variant="outline" size="sm" onClick={() => revoke(s.id)}>
                  Revoke
                </Button>
              )}
            </li>
          ))}
          {sessions.length === 0 && (
            <li className="py-3 text-sm text-muted">No active sessions found.</li>
          )}
        </ul>
      </Card>
    </main>
  );
}

function describeUserAgent(ua: string | null): string {
  if (!ua) return "Unknown device";
  const browser = /firefox/i.test(ua)
    ? "Firefox"
    : /edg/i.test(ua)
      ? "Edge"
      : /chrome|crios/i.test(ua)
        ? "Chrome"
        : /safari/i.test(ua)
          ? "Safari"
          : "Browser";
  const os = /mac os/i.test(ua)
    ? "macOS"
    : /windows/i.test(ua)
      ? "Windows"
      : /android/i.test(ua)
        ? "Android"
        : /iphone|ipad|ios/i.test(ua)
          ? "iOS"
          : /linux/i.test(ua)
            ? "Linux"
            : "";
  return os ? `${browser} on ${os}` : browser;
}
