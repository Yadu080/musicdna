"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { signIn } from "next-auth/react";
import { useState } from "react";
import { z } from "zod";

import AuthShell from "@/components/auth/AuthShell";
import OAuthButtons from "@/components/auth/OAuthButtons";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ErrorText, Label } from "@/components/ui/primitives";

const schema = z.object({
  email: z.string().email("Enter a valid email address."),
  username: z
    .string()
    .min(3, "Username needs at least 3 characters.")
    .max(32, "Username can be at most 32 characters.")
    .regex(/^[a-zA-Z0-9_.]+$/, "Letters, numbers, dots and underscores only."),
  password: z.string().min(8, "Password needs at least 8 characters."),
});

export default function SignupPage() {
  const router = useRouter();
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setErrors({});
    const form = new FormData(e.currentTarget);
    const values = {
      email: String(form.get("email")),
      username: String(form.get("username")),
      password: String(form.get("password")),
    };
    const parsed = schema.safeParse(values);
    if (!parsed.success) {
      const fieldErrors: Record<string, string> = {};
      for (const issue of parsed.error.issues) {
        fieldErrors[String(issue.path[0])] = issue.message;
      }
      setErrors(fieldErrors);
      return;
    }
    setLoading(true);
    const res = await signIn("credentials", {
      ...parsed.data,
      mode: "register",
      redirect: false,
    });
    setLoading(false);
    if (res?.error) {
      setErrors({
        form: "Could not create the account — that email or username may already be taken.",
      });
    } else {
      router.push("/profile?welcome=1");
      router.refresh();
    }
  }

  return (
    <AuthShell
      title="Map your universe"
      subtitle="One account. Every star you've ever loved."
      footer={
        <p>
          Already charted?{" "}
          <Link href="/login" className="text-starlight hover:underline">
            Sign in
          </Link>
        </p>
      }
    >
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
            aria-invalid={Boolean(errors.email)}
            aria-describedby="email-error"
          />
          <ErrorText id="email-error">{errors.email}</ErrorText>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="username">Username</Label>
          <Input
            id="username"
            name="username"
            autoComplete="username"
            required
            placeholder="nightdriver"
            aria-invalid={Boolean(errors.username)}
            aria-describedby="username-error"
          />
          <ErrorText id="username-error">{errors.username}</ErrorText>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="password">Password</Label>
          <Input
            id="password"
            name="password"
            type="password"
            autoComplete="new-password"
            required
            placeholder="At least 8 characters"
            aria-invalid={Boolean(errors.password)}
            aria-describedby="password-error"
          />
          <ErrorText id="password-error">{errors.password}</ErrorText>
        </div>
        <ErrorText>{errors.form}</ErrorText>
        <Button type="submit" className="w-full" loading={loading}>
          Create account
        </Button>
      </form>
      <OAuthButtons callbackUrl="/profile?welcome=1" />
    </AuthShell>
  );
}
