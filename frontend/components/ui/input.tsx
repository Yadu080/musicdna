"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

export const Input = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(({ className, ...props }, ref) => (
  <input
    ref={ref}
    className={cn(
      "h-10 w-full rounded-control border border-line bg-surface-2 px-3 text-sm text-ink",
      "placeholder:text-muted",
      "transition-colors duration-150",
      "hover:border-faint",
      "focus:border-faint focus:outline-none focus-visible:outline-2 focus-visible:outline-starlight",
      "disabled:cursor-not-allowed disabled:opacity-50",
      "aria-[invalid=true]:border-ember",
      className,
    )}
    {...props}
  />
));
Input.displayName = "Input";

export const Textarea = React.forwardRef<
  HTMLTextAreaElement,
  React.TextareaHTMLAttributes<HTMLTextAreaElement>
>(({ className, ...props }, ref) => (
  <textarea
    ref={ref}
    className={cn(
      "w-full rounded-control border border-line bg-surface-2 px-3 py-2 text-sm text-ink",
      "placeholder:text-muted transition-colors duration-150",
      "hover:border-faint focus:border-faint focus:outline-none focus-visible:outline-2 focus-visible:outline-starlight",
      "disabled:cursor-not-allowed disabled:opacity-50",
      className,
    )}
    {...props}
  />
));
Textarea.displayName = "Textarea";
