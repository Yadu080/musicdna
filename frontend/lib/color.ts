/**
 * OKLCH → sRGB, for the WebGL scenes.
 *
 * The design system is authored in OKLCH and the backend emits genre
 * colours as `oklch(L C H)` strings, but Three.js has no OKLCH parser.
 * The previous workaround mapped the hue angle onto HSL and multiplied
 * the chroma by a fudge factor — which is wrong in a specific and
 * visible way: HSL and OKLCH disagree most at the hues the galaxy leans
 * on hardest, so a genre tagged hue 120 (folk, a soft green) and one
 * tagged hue 78 (jazz, warm gold) came out closer together than they
 * should, while perceptually-even hue steps rendered as uneven jumps in
 * brightness. Stars in different constellations are supposed to be
 * distinguishable at a glance; that is the whole encoding.
 *
 * This is the real conversion: OKLCH → OKLab → LMS → linear sRGB →
 * gamma-encoded sRGB, per Björn Ottosson's definition. Out-of-gamut
 * values are clamped per channel after conversion, which desaturates
 * slightly rather than hue-shifting — the right trade for a point sprite.
 */

export type Rgb = { r: number; g: number; b: number };

/** Linear-light sRGB from OKLCH. Channels may fall outside [0, 1]. */
export function oklchToLinearSrgb(L: number, C: number, hDeg: number): Rgb {
  const h = (hDeg * Math.PI) / 180;
  const a = C * Math.cos(h);
  const bb = C * Math.sin(h);

  const l_ = L + 0.3963377774 * a + 0.2158037573 * bb;
  const m_ = L - 0.1055613458 * a - 0.0638541728 * bb;
  const s_ = L - 0.0894841775 * a - 1.291485548 * bb;

  const l = l_ * l_ * l_;
  const m = m_ * m_ * m_;
  const s = s_ * s_ * s_;

  return {
    r: 4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    g: -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    b: -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  };
}

const clamp01 = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x);
const encode = (c: number) =>
  c > 0.0031308 ? 1.055 * Math.pow(c, 1 / 2.4) - 0.055 : 12.92 * c;

/** Gamma-encoded sRGB in 0..1, clamped to gamut. */
export function oklchToSrgb(L: number, C: number, hDeg: number): Rgb {
  const lin = oklchToLinearSrgb(L, C, hDeg);
  return {
    r: clamp01(encode(clamp01(lin.r))),
    g: clamp01(encode(clamp01(lin.g))),
    b: clamp01(encode(clamp01(lin.b))),
  };
}

export function oklchToHex(L: number, C: number, hDeg: number): string {
  const { r, g, b } = oklchToSrgb(L, C, hDeg);
  const to = (v: number) =>
    Math.round(v * 255)
      .toString(16)
      .padStart(2, "0");
  return `#${to(r)}${to(g)}${to(b)}`;
}

/** Parse `oklch(L C H)` — the shape the backend emits. Null if unparseable. */
export function parseOklch(
  value: string,
): { L: number; C: number; h: number } | null {
  const m = value.match(
    /oklch\(\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)(?:\s*\/\s*[\d.%]+)?\s*\)/i,
  );
  if (!m) return null;
  const [L, C, h] = [parseFloat(m[1]!), parseFloat(m[2]!), parseFloat(m[3]!)];
  return Number.isFinite(L) && Number.isFinite(C) && Number.isFinite(h)
    ? { L, C, h }
    : null;
}
