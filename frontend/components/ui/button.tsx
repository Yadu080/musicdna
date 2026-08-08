"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

type Variant = "solid" | "ghost" | "outline";
type Size = "sm" | "md" | "lg";

const variants: Record<Variant, string> = {
  solid:
    "bg-ember text-white hover:bg-ember-hot active:bg-ember disabled:hover:bg-ember",
  ghost: "bg-transparent text-ink hover:bg-surface-2 active:bg-surface",
  outline:
    "bg-transparent text-ink border border-line hover:border-faint hover:bg-surface active:bg-surface-2",
};

const sizes: Record<Size, string> = {
  sm: "h-8 px-3 text-sm",
  md: "h-10 px-4 text-sm",
  lg: "h-12 px-6 text-base",
};

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    { className, variant = "solid", size = "md", loading, disabled, children, ...props },
    ref,
  ) => (
    <button
      ref={ref}
      disabled={disabled || loading}
      className={cn(
        "relative inline-flex items-center justify-center gap-2 rounded-control font-medium",
        "transition-colors duration-150 ease-out select-none",
        "disabled:opacity-50 disabled:cursor-not-allowed",
        variants[variant],
        sizes[size],
        className,
      )}
      {...props}
    >
      {loading && (
        <span
          aria-hidden
          className="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white"
        />
      )}
      <span
        className={cn(
          "inline-flex items-center gap-2 whitespace-nowrap",
          loading && "opacity-70",
        )}
      >
        {children}
      </span>
    </button>
  ),
);
Button.displayName = "Button";
