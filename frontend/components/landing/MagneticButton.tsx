"use client";

import Link from "next/link";
import { useRef, useState } from "react";

/**
 * A button that leans toward the cursor.
 *
 * The pull is capped at 7px and eased out over 340ms. Magnetic buttons
 * go wrong when the travel is large enough to move the hit target away
 * from the pointer — the control then feels evasive rather than
 * responsive, and on a touch screen it is pure liability. Small travel,
 * pointer-type gated, and disabled outright under reduced motion.
 */
export default function MagneticButton({
  href,
  children,
}: {
  href: string;
  children: React.ReactNode;
}) {
  const ref = useRef<HTMLAnchorElement>(null);
  const [offset, setOffset] = useState({ x: 0, y: 0 });

  const onMove = (e: React.PointerEvent<HTMLAnchorElement>) => {
    if (e.pointerType !== "mouse") return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const r = ref.current?.getBoundingClientRect();
    if (!r) return;
    const dx = (e.clientX - (r.left + r.width / 2)) / (r.width / 2);
    const dy = (e.clientY - (r.top + r.height / 2)) / (r.height / 2);
    setOffset({ x: dx * 7, y: dy * 7 });
  };

  return (
    <Link
      ref={ref}
      href={href}
      onPointerMove={onMove}
      onPointerLeave={() => setOffset({ x: 0, y: 0 })}
      style={{
        transform: `translate3d(${offset.x}px, ${offset.y}px, 0)`,
        transition: "transform 340ms cubic-bezier(0.22, 1, 0.36, 1)",
      }}
      className="group relative inline-flex items-center gap-3 overflow-hidden rounded-[2px] bg-ink px-6 py-3 text-sm font-medium text-field"
    >
      {/* A specular sweep across the face on hover — the highlight a
          machined surface throws when it turns under a light. */}
      <span
        aria-hidden
        className="pointer-events-none absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/45 to-transparent transition-transform duration-700 ease-out group-hover:translate-x-full"
      />
      <span className="relative whitespace-nowrap">{children}</span>
      <span
        aria-hidden
        className="relative transition-transform duration-300 ease-out group-hover:translate-x-1"
      >
        →
      </span>
    </Link>
  );
}
