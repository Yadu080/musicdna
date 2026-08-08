"use client";

import { motion } from "framer-motion";

import type { AudioFeatures } from "@/lib/types";

const AXES: { key: keyof AudioFeatures; label: string }[] = [
  { key: "energy", label: "energy" },
  { key: "valence", label: "valence" },
  { key: "danceability", label: "dance" },
  { key: "acousticness", label: "acoustic" },
  { key: "intensity", label: "intensity" },
  { key: "tempo", label: "tempo" },
];

const CX = 130;
const CY = 120;
const R = 84;

function point(i: number, value: number): [number, number] {
  const angle = (Math.PI * 2 * i) / AXES.length - Math.PI / 2;
  return [CX + Math.cos(angle) * R * value, CY + Math.sin(angle) * R * value];
}

export default function FeatureRadar({ features }: { features: AudioFeatures }) {
  const values = AXES.map((a) => features[a.key] ?? 0.5);
  const polygon = values
    .map((v, i) => point(i, Math.max(0.04, v)).join(","))
    .join(" ");

  return (
    <figure>
      <svg
        viewBox="0 0 260 240"
        role="img"
        aria-label={`Audio feature radar: ${AXES.map(
          (a, i) => `${a.label} ${Math.round(values[i]! * 100)}%`,
        ).join(", ")}`}
        className="mx-auto w-full max-w-[280px]"
      >
        {[0.33, 0.66, 1].map((ring) => (
          <polygon
            key={ring}
            points={AXES.map((_, i) => point(i, ring).join(",")).join(" ")}
            fill="none"
            stroke="var(--border)"
            strokeWidth="1"
          />
        ))}
        {AXES.map((_, i) => {
          const [x, y] = point(i, 1);
          return (
            <line
              key={i}
              x1={CX}
              y1={CY}
              x2={x}
              y2={y}
              stroke="var(--border)"
              strokeWidth="1"
            />
          );
        })}
        <motion.polygon
          initial={{ opacity: 0, scale: 0.7 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1] }}
          style={{ transformOrigin: `${CX}px ${CY}px` }}
          points={polygon}
          fill="oklch(0.62 0.185 29 / 0.22)"
          stroke="var(--ember-hot)"
          strokeWidth="1.5"
        />
        {values.map((v, i) => {
          const [x, y] = point(i, Math.max(0.04, v));
          return <circle key={i} cx={x} cy={y} r="3" fill="var(--starlight)" />;
        })}
        {AXES.map((axis, i) => {
          const [x, y] = point(i, 1.22);
          return (
            <text
              key={axis.key}
              x={x}
              y={y}
              textAnchor="middle"
              dominantBaseline="middle"
              className="fill-[var(--muted)] font-mono text-[10px] uppercase tracking-wider"
            >
              {axis.label}
            </text>
          );
        })}
      </svg>
    </figure>
  );
}
