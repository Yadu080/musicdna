import { avatarHue } from "@/lib/utils";

/** Deterministic constellation avatar: a tiny star chart generated from a
 * seed — every user gets a unique little sky. */
export default function Avatar({
  seed,
  size = 32,
  className = "",
}: {
  seed: string;
  size?: number;
  className?: string;
}) {
  const hue = avatarHue(seed);
  let h = 2166136261;
  for (let i = 0; i < seed.length; i++) {
    h = Math.imul(h ^ seed.charCodeAt(i), 16777619) >>> 0;
  }
  const rand = () => {
    h = Math.imul(h ^ (h >>> 13), 0x5bd1e995) >>> 0;
    return (h >>> 8) / 16777216;
  };
  const stars = Array.from({ length: 5 }, () => ({
    x: 15 + rand() * 70,
    y: 15 + rand() * 70,
    r: 3 + rand() * 5,
  }));
  const path = stars.map((s, i) => `${i === 0 ? "M" : "L"}${s.x},${s.y}`).join(" ");

  return (
    <svg
      viewBox="0 0 100 100"
      width={size}
      height={size}
      role="img"
      aria-label="Your constellation avatar"
      className={`rounded-full ${className}`}
    >
      <rect width="100" height="100" fill={`oklch(0.22 0.05 ${hue})`} />
      <path
        d={path}
        fill="none"
        stroke={`oklch(0.8 0.1 ${hue})`}
        strokeWidth="1.5"
        opacity="0.5"
      />
      {stars.map((s, i) => (
        <circle
          key={i}
          cx={s.x}
          cy={s.y}
          r={s.r}
          fill={`oklch(0.9 0.08 ${(hue + i * 25) % 360})`}
        />
      ))}
    </svg>
  );
}
