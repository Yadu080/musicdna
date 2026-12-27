"use client";

import { useState } from "react";

import MagneticButton from "@/components/landing/MagneticButton";

/**
 * Configure the engine.
 *
 * Every number on this screen is measured, not asserted. They come from
 * `docs/BENCHMARK.md`, the minority-genre holdout over 300 simulated
 * listeners — the protocol where held-out artists are drawn from the
 * parts of someone's taste a similarity ranker structurally cannot
 * reach. Regenerate with `cd backend && python -m ml.benchmark`; the run
 * is seeded, so the numbers are reproducible rather than a snapshot.
 *
 * They are transcribed here rather than imported because the benchmark
 * lives outside the Next root. If you change the engine, re-run it and
 * update these four rows — a landing page quoting stale metrics is
 * worse than one quoting none.
 */

type Preset = {
  id: string;
  name: string;
  lambda: number;
  tau: number;
  summary: string;
  metrics: { label: string; value: string; note: string }[];
  tradeoff: string;
};

const PRESETS: Preset[] = [
  {
    id: "mirror",
    name: "Mirror",
    lambda: 0,
    tau: 0,
    summary:
      "Pure similarity. Ranks the catalogue by cosine distance to your taste vector and stops there.",
    metrics: [
      { label: "precision@10", value: "0.326", note: "held-out hits" },
      { label: "calibration", value: "58%", note: "list mix vs yours" },
      { label: "first hit", value: "0.769", note: "mean reciprocal rank" },
      { label: "long tail", value: "80.1%", note: "share of list" },
    ],
    tradeoff:
      "Highest raw similarity, and the only setting that will hand you ten artists from one genre while ignoring the second genre you actually listen to.",
  },
  {
    id: "balanced",
    name: "Balanced",
    lambda: 0.35,
    tau: 0.1,
    summary:
      "Steck calibrated re-ranking. Builds the list one slot at a time so its genre mix matches yours.",
    metrics: [
      { label: "precision@10", value: "0.326", note: "held-out hits" },
      { label: "calibration", value: "70%", note: "list mix vs yours" },
      { label: "first hit", value: "0.816", note: "mean reciprocal rank" },
      { label: "long tail", value: "82.9%", note: "share of list" },
    ],
    tradeoff:
      "Finds the first relevant artist sooner than pure similarity and matches your mix twelve points better, at no measurable precision cost.",
  },
  {
    id: "expedition",
    name: "Expedition",
    lambda: 0.6,
    tau: 0.2,
    summary:
      "Calibration plus a continuous novelty term that leans the list away from the most-played artists.",
    metrics: [
      { label: "precision@10", value: "0.323", note: "held-out hits" },
      { label: "calibration", value: "71%", note: "list mix vs yours" },
      { label: "first hit", value: "0.823", note: "mean reciprocal rank" },
      { label: "long tail", value: "84.1%", note: "share of list" },
    ],
    tradeoff:
      "Four points more of the long tail than Mirror, for three thousandths of precision. Pays for itself if you are here to find something.",
  },
];

export default function Configure() {
  const [active, setActive] = useState(1);
  const preset = PRESETS[active]!;

  return (
    <section id="configure" className="border-t border-line">
      <div className="mx-auto max-w-[92rem] px-6 py-24 md:px-12 md:py-32">
        <p className="annotation" data-side="right">
          009 — configuration
        </p>
        <h2 className="display-lg mt-5 max-w-[14ch]">
          Choose how it
          <br />
          recommends.
        </h2>
        <p className="mt-6 max-w-[52ch] text-[15px] leading-relaxed text-muted">
          Most recommenders give you one setting and no numbers. These are the
          three the engine ships with, measured on a held-out protocol where
          the answers come from the parts of your taste a similarity ranker
          cannot reach.
        </p>

        <div
          role="radiogroup"
          aria-label="Recommender configuration"
          className="mt-14 grid gap-px border border-line bg-line md:grid-cols-3"
        >
          {PRESETS.map((p, i) => {
            const on = i === active;
            return (
              <button
                key={p.id}
                role="radio"
                aria-checked={on}
                onClick={() => setActive(i)}
                className={[
                  "milled group relative px-6 py-7 text-left transition-colors duration-300",
                  on ? "bg-panel" : "bg-field hover:bg-panel/60",
                ].join(" ")}
              >
                <span
                  aria-hidden
                  className="absolute left-0 top-0 h-[2px] bg-jade transition-all duration-500"
                  style={{ width: on ? "100%" : "0%" }}
                />
                <span className="flex items-baseline justify-between gap-4">
                  <span
                    className={[
                      "font-display text-2xl font-semibold transition-colors",
                      on ? "text-ink" : "text-muted group-hover:text-ink",
                    ].join(" ")}
                  >
                    {p.name}
                  </span>
                  <span
                    data-metric
                    className="font-mono text-[10px] tracking-widest text-faint"
                  >
                    λ {p.lambda.toFixed(2)} · τ {p.tau.toFixed(2)}
                  </span>
                </span>
                <span className="mt-3 block text-sm leading-relaxed text-muted">
                  {p.summary}
                </span>
              </button>
            );
          })}
        </div>

        {/* Readout for the selected configuration. */}
        <div className="milled border-x border-b border-line bg-panel">
          <dl className="grid grid-cols-2 gap-px bg-line md:grid-cols-4">
            {preset.metrics.map((m) => (
              <div key={m.label} className="bg-panel px-6 py-6">
                <dt className="annotation">{m.label}</dt>
                <dd
                  data-metric
                  className="mt-3 font-display text-3xl font-semibold leading-none text-ink"
                >
                  {m.value}
                </dd>
                <dd className="mt-1.5 text-xs text-muted">{m.note}</dd>
              </div>
            ))}
          </dl>
          <p className="border-t border-line px-6 py-5 text-sm leading-relaxed text-ink">
            {preset.tradeoff}
          </p>
        </div>

        <div className="mt-10 flex flex-wrap items-center gap-6">
          <MagneticButton href="/signup">Map my universe</MagneticButton>
          <p className="max-w-[34ch] text-xs leading-relaxed text-faint">
            Connect Spotify, or upload the data export if the API will not give
            you your own history. Both paths build the same vector.
          </p>
        </div>

        <p className="mt-16 border-t border-line pt-6 text-xs leading-relaxed text-faint">
          Figures from the minority-genre holdout, 300 simulated listeners,
          catalogue of 118 artists, k=10. Seeded and reproducible:{" "}
          <code className="text-muted">cd backend &amp;&amp; python -m ml.benchmark</code>
          . A simulated cohort shows how the strategies compare to each other,
          not what accuracy you personally should expect.
        </p>
      </div>
    </section>
  );
}
