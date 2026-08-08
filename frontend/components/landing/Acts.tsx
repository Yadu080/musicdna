"use client";

import { motion } from "framer-motion";

const ease = [0.22, 1, 0.36, 1] as const;

function Reveal({
  children,
  delay = 0,
  className,
}: {
  children: React.ReactNode;
  delay?: number;
  className?: string;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 32 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-15% 0px" }}
      transition={{ duration: 0.9, ease, delay }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

/* Values below are real output from the MusicDNA analyzers — not mockups. */

const SAMPLE_LYRIC =
  "Neon rain on the windshield, we drove until the city lights gave up. I miss the noise, I miss the ghost of you in the passenger seat — but morning is coming, and I believe it always does.";

const SAMPLE_EMOTIONS: [string, number][] = [
  ["melancholy", 0.607],
  ["hope", 0.286],
  ["joy", 0.107],
];

const SAMPLE_TRAITS: [string, number][] = [
  ["introspection", 0.54],
  ["adventurousness", 0.5],
  ["warmth", 0.43],
  ["movement", 0.41],
  ["intensity", 0.35],
];

function Meter({ value, label }: { value: number; label: string }) {
  return (
    <div className="flex items-center gap-4">
      <span className="w-36 shrink-0 text-sm capitalize text-muted">
        {label}
      </span>
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-2">
        <motion.div
          initial={{ width: 0 }}
          whileInView={{ width: `${value * 100}%` }}
          viewport={{ once: true }}
          transition={{ duration: 1.1, ease, delay: 0.2 }}
          className="h-full rounded-full bg-ember"
        />
      </div>
      <span className="w-12 shrink-0 text-right font-mono text-xs text-starlight">
        {value.toFixed(2)}
      </span>
    </div>
  );
}

export default function Acts() {
  return (
    <div className="relative">
      {/* Act I — the analysis */}
      <section className="mx-auto grid max-w-6xl items-center gap-14 px-6 py-32 md:grid-cols-[1.1fr_1fr] md:py-44">
        <Reveal>
          <h2 className="font-display text-[clamp(2rem,4.5vw,3.4rem)] font-bold leading-[1.05] text-ink">
            It listens to how
            <br />
            you listen.
          </h2>
          <p className="mt-6 max-w-md text-lg leading-relaxed text-muted">
            Paste a lyric and MusicDNA maps its emotional weather. Upload album
            art and it extracts the palette your eyes keep choosing. Every
            input sharpens one thing: a taste vector that is measurably,
            computably yours.
          </p>
        </Reveal>
        <Reveal delay={0.15}>
          <figure className="rounded-card border border-line bg-surface p-6">
            <blockquote className="border-b border-line pb-5 text-sm italic leading-relaxed text-muted">
              "{SAMPLE_LYRIC}"
            </blockquote>
            <figcaption className="pt-5">
              <div className="space-y-3">
                {SAMPLE_EMOTIONS.map(([label, value]) => (
                  <Meter key={label} value={value} label={label} />
                ))}
              </div>
              <p className="mt-5 font-mono text-[11px] uppercase tracking-widest text-faint">
                live output · lexicon engine · sentiment −0.21
              </p>
            </figcaption>
          </figure>
        </Reveal>
      </section>

      {/* Act II — the DNA report */}
      <section className="border-y border-line bg-surface/40">
        <div className="mx-auto grid max-w-6xl items-center gap-14 px-6 py-32 md:grid-cols-[1fr_1.1fr] md:py-44">
          <Reveal className="order-2 md:order-1">
            <div className="rounded-card border border-line bg-void p-8">
              <p className="font-mono text-[11px] uppercase tracking-[0.3em] text-starlight">
                musical archetype
              </p>
              <h3 className="mt-3 font-display text-3xl font-bold text-ink">
                Nocturnal Cartographer
              </h3>
              <p className="mt-2 text-sm italic text-muted">
                "You map feelings other people can't name yet."
              </p>
              <div className="mt-8 space-y-3">
                {SAMPLE_TRAITS.map(([label, value]) => (
                  <Meter key={label} value={value} label={label} />
                ))}
              </div>
              <p className="mt-6 font-mono text-[11px] uppercase tracking-widest text-faint">
                computed from: ambient · electronic · dream pop
              </p>
            </div>
          </Reveal>
          <Reveal delay={0.15} className="order-1 md:order-2">
            <h2 className="font-display text-[clamp(2rem,4.5vw,3.4rem)] font-bold leading-[1.05] text-ink">
              Eight archetypes.
              <br />
              One is unmistakably you.
            </h2>
            <p className="mt-6 max-w-md text-lg leading-relaxed text-muted">
              Your genres carry acoustic fingerprints — energy, valence,
              intensity, movement. MusicDNA fuses them with what you write
              about your own listening and resolves the pattern into an
              archetype with traits you can compare, share, and argue about.
            </p>
          </Reveal>
        </div>
      </section>

      {/* Act III — the galaxy (leads into the live demo below) */}
      <section className="mx-auto max-w-4xl px-6 pb-10 pt-32 text-center md:pt-44">
        <Reveal>
          <h2 className="font-display text-[clamp(2.2rem,5vw,3.8rem)] font-bold leading-[1.03] text-ink">
            A hundred artists. Sixteen constellations.
            <br />
            One sky that's yours.
          </h2>
          <p className="mx-auto mt-6 max-w-xl text-lg leading-relaxed text-muted">
            Artists become stars, sized by gravity and colored by genre.
            Constellation lines trace real similarity, not chart adjacency.
            This one below is live — drag it.
          </p>
        </Reveal>
      </section>
    </div>
  );
}
