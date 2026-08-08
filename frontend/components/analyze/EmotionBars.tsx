"use client";

import { motion } from "framer-motion";

const ease = [0.22, 1, 0.36, 1] as const;

/** Emotion scores are a normalized distribution, so the largest one is
 * rarely close to 1. Scale bars against the peak or everything looks flat. */
export default function EmotionBars({
  emotions,
  max = 6,
}: {
  emotions: Record<string, number>;
  max?: number;
}) {
  const ranked = Object.entries(emotions)
    .filter(([, v]) => v > 0)
    .sort((a, b) => b[1] - a[1])
    .slice(0, max);

  if (ranked.length === 0) {
    return (
      <p className="text-sm text-muted">
        No emotional cues detected in this text.
      </p>
    );
  }

  const peak = Math.max(...ranked.map(([, v]) => v), 0.01);

  return (
    <div className="space-y-2.5">
      {ranked.map(([label, value], i) => (
        <div key={label} className="flex items-center gap-3">
          <span className="w-28 shrink-0 text-sm capitalize text-muted">
            {label}
          </span>
          <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-2">
            <motion.div
              initial={{ width: 0 }}
              animate={{ width: `${(value / peak) * 100}%` }}
              transition={{ duration: 0.8, ease, delay: i * 0.06 }}
              className="h-full rounded-full bg-ember"
            />
          </div>
          <span className="w-12 shrink-0 text-right font-mono text-xs text-starlight">
            {value.toFixed(3)}
          </span>
        </div>
      ))}
    </div>
  );
}
