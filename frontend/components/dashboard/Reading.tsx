"use client";

import { motion } from "framer-motion";

const ease = [0.22, 1, 0.36, 1] as const;

export type Reading = {
  value: number | null;
  confidence: number;
  level: "none" | "low" | "moderate" | "high";
  n: number;
  basis: string;
  label?: string;
  interval?: [number, number];
  needs?: string;
  mean_popularity?: number | null;
};

const LEVEL_COPY: Record<Reading["level"], string> = {
  none: "not measured",
  low: "thin evidence",
  moderate: "fair evidence",
  high: "well evidenced",
};

function LevelPip({ level }: { level: Reading["level"] }) {
  const filled = { none: 0, low: 1, moderate: 2, high: 3 }[level];
  return (
    <span
      className="inline-flex items-center gap-[3px]"
      title={`${LEVEL_COPY[level]} — ${filled} of 3`}
    >
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          className={[
            "block h-2.5 w-[3px] rounded-[1px]",
            i < filled ? "bg-jade" : "bg-edge/45",
          ].join(" ")}
        />
      ))}
    </span>
  );
}

/**
 * One measured value, with how much to trust it.
 *
 * The version this replaces printed a dash and the word "uncharted" when
 * it had no popularity data, and "not enough history" when it had one
 * time range instead of two. Both read to a user as a broken product
 * rather than a thin dataset, which is why this component treats the
 * confidence and the "what would fix it" line as part of the reading
 * rather than as an error state bolted beside it.
 */
export default function ReadingCard({
  title,
  reading,
  format = (v) => `${Math.round(v * 100)}`,
  suffix = "%",
  hint,
}: {
  title: string;
  reading: Reading | null | undefined;
  format?: (v: number) => string;
  suffix?: string;
  hint?: string;
}) {
  const unknown = !reading || reading.value === null;

  return (
    <div className="panel p-5">
      <div className="flex items-baseline justify-between gap-3">
        <h3 className="text-sm font-medium text-muted">{title}</h3>
        {reading ? <LevelPip level={reading.level} /> : null}
      </div>

      {unknown ? (
        <>
          <p className="mt-3 font-display text-3xl font-semibold text-faint">
            —
          </p>
          <p className="mt-1 text-xs font-medium text-muted">
            {reading?.label ?? "not measured yet"}
          </p>
        </>
      ) : (
        <>
          <p
            data-metric
            className="mt-3 font-display text-4xl font-semibold leading-none text-ink"
          >
            {format(reading!.value!)}
            <span className="ml-0.5 text-xl text-muted">{suffix}</span>
          </p>
          {reading!.label ? (
            <p className="mt-1.5 text-sm text-jade">{reading!.label}</p>
          ) : null}

          {/* The interval is a seeded bootstrap, so it is identical every
              time this profile is recomputed. An error bar that jittered
              between page loads would undermine the thing it is for. */}
          {reading!.interval ? (
            <div className="mt-4">
              <div className="relative h-1.5 rounded-full bg-sunken">
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ duration: 0.5, ease }}
                  className="absolute inset-y-0 rounded-full bg-jade/30"
                  style={{
                    left: `${Math.max(0, reading!.interval[0] * 100)}%`,
                    right: `${Math.max(0, 100 - reading!.interval[1] * 100)}%`,
                  }}
                />
                <motion.span
                  initial={{ scaleY: 0 }}
                  animate={{ scaleY: 1 }}
                  transition={{ duration: 0.5, ease, delay: 0.15 }}
                  className="absolute top-1/2 h-3 w-[2px] -translate-y-1/2 rounded-full bg-jade"
                  style={{ left: `${reading!.value! * 100}%` }}
                />
              </div>
              <p className="mt-1.5 font-mono text-[10px] text-faint">
                90% interval {format(reading!.interval[0])}–
                {format(reading!.interval[1])}
                {suffix}
              </p>
            </div>
          ) : null}
        </>
      )}

      <p className="mt-4 border-t border-line pt-3 text-xs leading-relaxed text-muted">
        {reading?.needs ?? hint ?? (
          <>
            From {reading?.n ?? 0} {reading?.n === 1 ? "artist" : "artists"} ·{" "}
            {reading?.basis}
          </>
        )}
      </p>
    </div>
  );
}
