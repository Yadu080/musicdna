"use client";

import { motion } from "framer-motion";

const ease = [0.22, 1, 0.36, 1] as const;

export default function TraitMeters({
  traits,
  accent = "ember",
}: {
  traits: Record<string, number>;
  accent?: "ember" | "starlight";
}) {
  return (
    <div className="space-y-3">
      {Object.entries(traits).map(([label, value], i) => (
        <div key={label} className="flex items-center gap-3">
          <span className="w-32 shrink-0 text-sm capitalize text-muted">
            {label}
          </span>
          <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-2">
            <motion.div
              initial={{ width: 0 }}
              animate={{ width: `${Math.round(value * 100)}%` }}
              transition={{ duration: 0.9, ease, delay: 0.1 + i * 0.07 }}
              className={
                accent === "ember"
                  ? "h-full rounded-full bg-ember"
                  : "h-full rounded-full bg-starlight"
              }
            />
          </div>
          <span className="w-10 shrink-0 text-right font-mono text-xs text-muted">
            {Math.round(value * 100)}
          </span>
        </div>
      ))}
    </div>
  );
}
