"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

/**
 * Almost invisible navigation.
 *
 * No bar, no background, no border until you have scrolled past the
 * first stage — and then only a hairline and a blur, never a filled
 * header. A product film does not put a toolbar over the film.
 *
 * It hides on scroll-down and returns on scroll-up, so the sequence is
 * never competing with chrome while you are moving through it, but the
 * way out is one upward flick away. Scroll state is read in a passive
 * listener and compared before setting, so the common case (scrolling
 * within the same zone) costs no re-render.
 */
export function Wordmark({ className = "" }: { className?: string }) {
  return (
    <span
      className={`font-display text-[15px] font-semibold tracking-[0.2em] text-ink ${className}`}
    >
      MUSIC<span className="text-jade">DNA</span>
    </span>
  );
}

export default function Nav() {
  const [scrolled, setScrolled] = useState(false);
  const [hidden, setHidden] = useState(false);

  useEffect(() => {
    let last = window.scrollY;
    const onScroll = () => {
      const y = window.scrollY;
      const past = y > 80;
      setScrolled((c) => (c === past ? c : past));
      // Only hide well past the fold, and only on a deliberate
      // downward move — a 2px jitter should not animate the header.
      const down = y > last + 6 && y > 400;
      const up = y < last - 6;
      if (down) setHidden((c) => c || true);
      else if (up) setHidden((c) => (c ? false : c));
      last = y;
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <header
      className="fixed inset-x-0 top-0 transition-transform duration-500 ease-out"
      style={{
        zIndex: "var(--z-nav)",
        transform: hidden ? "translateY(-100%)" : "translateY(0)",
      }}
    >
      <div
        className={[
          "transition-colors duration-500",
          scrolled
            ? "border-b border-line bg-field/70 backdrop-blur-xl"
            : "border-b border-transparent",
        ].join(" ")}
      >
        <nav className="mx-auto flex max-w-[92rem] items-center justify-between px-6 py-5 md:px-12">
          <Link href="/" aria-label="MusicDNA home">
            <Wordmark />
          </Link>

          <div className="flex items-center gap-4 sm:gap-7">
            <Link
              href="#configure"
              className="hidden text-[13px] text-muted transition-colors hover:text-ink sm:block"
            >
              Engine
            </Link>
            <Link
              href="/galaxy"
              className="hidden text-[13px] text-muted transition-colors hover:text-ink sm:block"
            >
              Galaxy
            </Link>
            <Link
              href="/login"
              className="text-[13px] text-muted transition-colors hover:text-ink"
            >
              Sign in
            </Link>
            <Link
              href="/signup"
              className="rounded-[2px] border border-edge px-4 py-2 text-[13px] text-ink transition-colors hover:border-ink/60 hover:bg-panel"
            >
              Start
            </Link>
          </div>
        </nav>
      </div>
    </header>
  );
}
