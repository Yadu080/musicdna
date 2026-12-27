"use client";

import { motion } from "framer-motion";
import dynamic from "next/dynamic";
import Link from "next/link";

import { Button } from "@/components/ui/button";

const HeroNebula = dynamic(() => import("@/components/three/HeroNebula"), {
  ssr: false,
});

const ease = [0.22, 1, 0.36, 1] as const;

export default function Hero() {
  return (
    <section className="observatory relative flex min-h-dvh flex-col items-center justify-center overflow-hidden">
      <HeroNebula />

      <div className="relative z-10 mx-auto max-w-4xl px-6 text-center">
        <motion.h1
          initial={{ opacity: 0, y: 28, letterSpacing: "0.02em" }}
          animate={{ opacity: 1, y: 0, letterSpacing: "-0.03em" }}
          transition={{ duration: 1.1, ease }}
          className="font-display text-[clamp(3rem,9vw,5.5rem)] font-extrabold leading-[0.98] text-ink"
        >
          Your taste,
          <br />
          mapped.
        </motion.h1>

        <motion.p
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.9, ease, delay: 0.35 }}
          className="mx-auto mt-6 max-w-xl text-balance text-lg leading-relaxed text-muted"
        >
          MusicDNA reads everything you can tell it about your music — the
          artists, the lyrics, the album art, the way you'd describe a 3 a.m.
          drive — and builds the universe you've been listening to all along.
        </motion.p>

        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, ease, delay: 0.6 }}
          className="mt-10 flex flex-wrap items-center justify-center gap-3"
        >
          <Link href="/signup">
            <Button size="lg" className="">
              Map my universe
            </Button>
          </Link>
          <a href="#galaxy">
            <Button size="lg" variant="outline">
              Explore a demo galaxy
            </Button>
          </a>
        </motion.div>
      </div>

      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 1.6, duration: 1 }}
        aria-hidden
        className="absolute bottom-8 left-1/2 z-10 -translate-x-1/2 font-mono text-[11px] uppercase tracking-[0.3em] text-faint"
      >
        scroll
      </motion.div>
    </section>
  );
}
