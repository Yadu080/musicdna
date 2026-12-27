"use client";

import { motion } from "framer-motion";
import Link from "next/link";

import { Wordmark } from "@/components/landing/Nav";

/** Static starlit backdrop — pure CSS, zero WebGL cost on auth screens. */
function Backdrop() {
  return (
    <div aria-hidden className="absolute inset-0 overflow-hidden">
      <div
        className="absolute inset-0 opacity-70"
        style={{
          backgroundImage: `
            radial-gradient(1px 1px at 12% 24%, rgba(255,244,230,.8) 50%, transparent 51%),
            radial-gradient(1px 1px at 34% 68%, rgba(255,244,230,.5) 50%, transparent 51%),
            radial-gradient(1.5px 1.5px at 56% 12%, rgba(255,244,230,.7) 50%, transparent 51%),
            radial-gradient(1px 1px at 71% 43%, rgba(255,244,230,.45) 50%, transparent 51%),
            radial-gradient(1.5px 1.5px at 88% 76%, rgba(255,244,230,.65) 50%, transparent 51%),
            radial-gradient(1px 1px at 22% 88%, rgba(255,244,230,.5) 50%, transparent 51%),
            radial-gradient(1px 1px at 65% 91%, rgba(255,244,230,.4) 50%, transparent 51%),
            radial-gradient(1.5px 1.5px at 43% 37%, rgba(255,244,230,.6) 50%, transparent 51%),
            radial-gradient(1px 1px at 91% 18%, rgba(255,244,230,.55) 50%, transparent 51%),
            radial-gradient(1px 1px at 5% 55%, rgba(255,244,230,.4) 50%, transparent 51%)
          `,
        }}
      />
      <div
        className="absolute -top-1/3 left-1/2 h-[80vh] w-[80vw] -translate-x-1/2 rounded-full opacity-25 blur-3xl"
        style={{
          background:
            "radial-gradient(ellipse at center, oklch(0.78 0.145 172 / 0.16), transparent 70%)",
        }}
      />
    </div>
  );
}

export default function AuthShell({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
}) {
  return (
    <main className="relative flex min-h-dvh items-center justify-center px-4 py-12">
      <Backdrop />
      <motion.div
        initial={{ opacity: 0, y: 20, scale: 0.985 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
        className="glass-panel relative z-10 w-full max-w-md p-8"
      >
        <Link href="/" className="rounded">
          <Wordmark />
        </Link>
        <h1 className="mt-6 font-display text-2xl font-bold text-ink">
          {title}
        </h1>
        {subtitle && <p className="mt-1.5 text-sm text-muted">{subtitle}</p>}
        <div className="mt-7">{children}</div>
        {footer && (
          <div className="mt-7 border-t border-line pt-5 text-sm text-muted">
            {footer}
          </div>
        )}
      </motion.div>
    </main>
  );
}
