"use client";

import { useEffect, useState } from "react";

import type { GraphicsTier } from "@/lib/types";

const STORAGE_KEY = "musicdna:graphics-tier";

export function detectTier(): GraphicsTier {
  if (typeof window === "undefined") return "medium";
  const nav = navigator as Navigator & {
    deviceMemory?: number;
    hardwareConcurrency?: number;
  };
  const memory = nav.deviceMemory ?? 8;
  const cores = nav.hardwareConcurrency ?? 8;

  let gpuScore = 1;
  try {
    const canvas = document.createElement("canvas");
    const gl = canvas.getContext("webgl2") ?? canvas.getContext("webgl");
    if (!gl) return "low";
    const ext = gl.getExtension("WEBGL_debug_renderer_info");
    const renderer = ext
      ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)).toLowerCase()
      : "";
    if (/swiftshader|software|llvmpipe/.test(renderer)) return "low";
    if (/apple|nvidia|radeon pro|rtx|m1|m2|m3|m4/.test(renderer)) gpuScore = 2;
  } catch {
    return "low";
  }

  if (memory <= 4 || cores <= 4) return "low";
  if (gpuScore >= 2 && memory >= 8) return "high";
  return "medium";
}

export function useGraphicsTier(): {
  tier: GraphicsTier;
  setTier: (t: GraphicsTier | "auto") => void;
  isAuto: boolean;
} {
  const [tier, setTierState] = useState<GraphicsTier>("medium");
  const [isAuto, setIsAuto] = useState(true);

  useEffect(() => {
    const stored = localStorage.getItem(STORAGE_KEY) as
      | GraphicsTier
      | "auto"
      | null;
    if (stored && stored !== "auto") {
      setTierState(stored);
      setIsAuto(false);
    } else {
      setTierState(detectTier());
      setIsAuto(true);
    }
  }, []);

  const setTier = (t: GraphicsTier | "auto") => {
    localStorage.setItem(STORAGE_KEY, t);
    if (t === "auto") {
      setTierState(detectTier());
      setIsAuto(true);
    } else {
      setTierState(t);
      setIsAuto(false);
    }
  };

  return { tier, setTier, isAuto };
}

export const TIER_CONFIG: Record<
  GraphicsTier,
  { bgStars: number; dpr: [number, number]; nebulae: number; bloom: boolean }
> = {
  low: { bgStars: 1500, dpr: [1, 1], nebulae: 0, bloom: false },
  medium: { bgStars: 4000, dpr: [1, 1.5], nebulae: 4, bloom: false },
  high: { bgStars: 8000, dpr: [1, 2], nebulae: 8, bloom: true },
};
