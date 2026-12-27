import * as React from "react";

import { cn } from "@/lib/utils";

export function Label({
  className,
  ...props
}: React.LabelHTMLAttributes<HTMLLabelElement>) {
  return (
    <label
      className={cn("text-sm font-medium text-ink", className)}
      {...props}
    />
  );
}

export function Card({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-card border border-line bg-panel p-6",
        className,
      )}
      {...props}
    />
  );
}

export function Badge({
  className,
  tone = "neutral",
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & {
  /** Role, not colour — so the next palette change touches tokens only. */
  tone?: "neutral" | "solid" | "accent" | "caution";
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        tone === "neutral" && "bg-sunken text-muted",
        tone === "solid" && "bg-jade text-white",
        // jade-wash is a solved tint: ink reads 15.3:1 on it and jade 5.8:1,
        // where a naive jade/15 over panel lands under the AA threshold.
        tone === "accent" && "bg-jade-wash text-jade",
        tone === "caution" && "bg-amber/15 text-ink",
        className,
      )}
      {...props}
    />
  );
}

export function Skeleton({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      aria-hidden
      className={cn("animate-pulse rounded-control bg-sunken", className)}
      {...props}
    />
  );
}

export function ErrorText({
  children,
  id,
}: {
  children: React.ReactNode;
  id?: string;
}) {
  if (!children) return null;
  return (
    <p id={id} role="alert" className="text-sm text-jade-deep">
      {children}
    </p>
  );
}
