"use client";

import { motion } from "framer-motion";

const ease = [0.22, 1, 0.36, 1] as const;

export type Personality = {
  archetype: string;
  tagline: string;
  confidence?: number;
  margin?: number;
  runner_up?: { archetype: string; tagline: string; probability: number };
  blend?: { archetype: string; probability: number }[];
};

/**
 * The archetype, as a distribution rather than a verdict.
 *
 * The engine used to pick an archetype with a first-match-wins chain of
 * threshold rules, so "unmistakably a Storm Chaser" and "edged past
 * Basement Scholar by a hundredth of a point" rendered identically. It
 * now scores every archetype by distance to a prototype and softmaxes,
 * which means there is a real confidence and a real runner-up — and a
 * near-tie is worth showing honestly, because a reader who recognises
 * themselves in second place trusts the first place more, not less.
 */
export default function ArchetypeBlend({
  personality,
}: {
  personality: Personality;
}) {
  const confidence = personality.confidence ?? 0;
  const margin = personality.margin ?? 0;
  const blend = (personality.blend ?? []).slice(0, 5);
  // A margin under 8 points over eight archetypes is a coin flip, and
  // saying so is the difference between a measurement and a horoscope.
  const closeCall = margin > 0 && margin < 0.08;

  return (
    <div className="panel p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="text-sm font-medium text-muted">Your archetype</p>
          <h2 className="mt-1 font-display text-3xl font-bold leading-tight text-ink">
            {personality.archetype}
          </h2>
          <p className="mt-1.5 max-w-prose text-[15px] leading-relaxed text-muted">
            {personality.tagline}
          </p>
        </div>
        {confidence > 0 ? (
          <div className="shrink-0 text-right">
            <p
              data-metric
              className="font-display text-3xl font-semibold leading-none text-jade"
            >
              {Math.round(confidence * 100)}
              <span className="text-lg text-muted">%</span>
            </p>
            <p className="mt-1 font-mono text-[10px] uppercase tracking-widest text-faint">
              match
            </p>
          </div>
        ) : null}
      </div>

      {blend.length > 1 ? (
        <div className="mt-6">
          {/* One stacked bar rather than eight rows: the shape of the
              blend is the point, and eight near-identical meters would
              bury it. */}
          <div className="flex h-2 w-full overflow-hidden rounded-full bg-sunken">
            {blend.map((b, i) => (
              <motion.span
                key={b.archetype}
                initial={{ width: 0 }}
                animate={{ width: `${b.probability * 100}%` }}
                transition={{ duration: 0.8, ease, delay: 0.1 + i * 0.06 }}
                title={`${b.archetype} · ${Math.round(b.probability * 100)}%`}
                className="block h-full first:rounded-l-full last:rounded-r-full"
                style={{
                  background: `color-mix(in oklab, var(--jade) ${Math.round(
                    100 - i * 17,
                  )}%, var(--sunken))`,
                }}
              />
            ))}
          </div>

          <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5">
            {blend.map((b, i) => (
              <li key={b.archetype} className="flex items-center gap-2">
                <span
                  aria-hidden
                  className="h-2 w-2 shrink-0 rounded-[2px]"
                  style={{
                    background: `color-mix(in oklab, var(--jade) ${Math.round(
                      100 - i * 17,
                    )}%, var(--sunken))`,
                  }}
                />
                <span className="text-xs text-muted">{b.archetype}</span>
                <span data-metric className="font-mono text-xs text-faint">
                  {Math.round(b.probability * 100)}%
                </span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {personality.runner_up ? (
        <p className="mt-5 border-t border-line pt-4 text-xs leading-relaxed text-muted">
          {closeCall ? (
            <>
              <span className="font-medium text-ink">Close call.</span> You sit
              almost exactly between {personality.archetype} and{" "}
              {personality.runner_up.archetype} — {Math.round(margin * 100)}{" "}
              points apart. More listening history will separate them.
            </>
          ) : (
            <>
              Nearest other reading:{" "}
              <span className="text-ink">
                {personality.runner_up.archetype}
              </span>{" "}
              at {Math.round(personality.runner_up.probability * 100)}%, a{" "}
              {Math.round(margin * 100)}-point gap.
            </>
          )}
        </p>
      ) : null}
    </div>
  );
}
