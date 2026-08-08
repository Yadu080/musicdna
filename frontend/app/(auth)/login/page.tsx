"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { signIn } from "next-auth/react";
import { Suspense, useState } from "react";

import AuthShell from "@/components/auth/AuthShell";
import OAuthButtons from "@/components/auth/OAuthButtons";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ErrorText, Label } from "@/components/ui/primitives";

async function backendReachable(): Promise<boolean> {
  try {
    const res = await fetch("/api/backend/health");
    return res.ok;
  } catch {
    return false;
  }
}

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const from = params.get("from") ?? "/dashboard";
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const stale = params.get("stale") === "1";
  const justReset = params.get("reset") === "1";

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    const form = new FormData(e.currentTarget);
    const res = await signIn("credentials", {
      email: String(form.get("email")),
      password: String(form.get("password")),
      mode: "login",
      redirect: false,
    });
    setLoading(false);
    if (res?.error) {
      // A sign-in can fail because the credentials are wrong OR because the
      // API is down. Saying "invalid password" for an outage sends people
      // hunting for the wrong bug, so find out which it is.
      setError(
        (await backendReachable())
          ? "Invalid email or password."
          : "Can't reach the MusicDNA API. Start the backend with `uvicorn main:app --reload` in backend/, then try again.",
      );
    } else {
      router.push(from);
      router.refresh();
    }
  }

  return (
    <AuthShell
      title="Welcome back"
      subtitle="Your universe kept spinning while you were away."
      footer={
        <p>
          New here?{" "}
          <Link href="/signup" className="text-starlight hover:underline">
            Map your universe
          </Link>
        </p>
      }
    >
      {stale && (
        <p className="mb-5 rounded-card border border-starlight/30 bg-starlight/5 p-3 text-sm text-ink">
          Your session expired, so we signed you out. Everything in your
          account is intact — sign in again to pick up where you left off.
        </p>
      )}
      {justReset && (
        <p className="mb-5 rounded-card border border-success/30 bg-success/5 p-3 text-sm text-ink">
          Password updated. Sign in with your new one.
        </p>
      )}

      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <div className="space-y-1.5">
          <Label htmlFor="email">Email</Label>
          <Input
            id="email"
            name="email"
            type="email"
            autoComplete="email"
            required
            placeholder="you@example.com"
          />
        </div>
        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <Label htmlFor="password">Password</Label>
            <Link
              href="/forgot-password"
              className="text-xs text-muted hover:text-ink"
            >
              Forgot password?
            </Link>
          </div>
          <Input
            id="password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
            placeholder="••••••••"
            aria-invalid={Boolean(error)}
          />
        </div>
        <ErrorText>{error}</ErrorText>
        <Button type="submit" className="w-full" loading={loading}>
          Sign in
        </Button>
      </form>
      <OAuthButtons callbackUrl={from} />
    </AuthShell>
  );
}

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}
