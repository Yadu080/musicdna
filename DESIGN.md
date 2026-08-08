# Design

## Theme

"Deep-space observatory at night — an ember signal glowing against a true
void." Dark is not an aesthetic choice here; it is the physical premise:
the product is a night sky, used in a dim room, and the WebGL galaxy
needs blackness to exist. There is no light mode.

## Color

Strategy: **Committed** on brand surfaces (the ember carries the hero and
all meaning-bearing light), **Restrained** inside the app. The void is
chroma-zero — warmth lives only in the brand colors and starlight.

```css
:root {
  --void:      oklch(0.09 0 0);          /* page ground — pure, untinted */
  --surface:   oklch(0.145 0.004 31);    /* raised panels */
  --surface-2: oklch(0.19 0.006 31);     /* inputs, hover */
  --ink:       oklch(0.95 0.006 31);     /* body text, ≥7:1 on void */
  --muted:     oklch(0.68 0.012 31);     /* secondary text, ≥4.5:1 */
  --faint:     oklch(0.45 0.01 31);      /* hairlines, disabled */
  --ember:     oklch(0.62 0.185 29);     /* primary — signal crimson */
  --ember-hot: oklch(0.72 0.17 35);      /* hover / glow core */
  --starlight: oklch(0.84 0.115 78);     /* accent — warm gold */
  --border:    oklch(0.26 0.008 31);
}
```

Semantic: success `oklch(0.72 0.14 155)`, danger reuses ember family,
info `oklch(0.75 0.10 230)` (used sparingly — cool light is foreign
here). White text on all ember fills.

## Typography

- Display: **Bricolage Grotesque** (variable; opsz + width axes). Set
  tight but ≥ -0.03em, weight 500–800. Carries the landing and the DNA
  report headlines.
- UI / body: system stack `-apple-system, "SF Pro Text", "Segoe UI",
  sans-serif` — the app register earns the native default.
- Data / coordinates: **Spline Sans Mono** for numbers, vectors, axis
  labels — earned, this is literally an instrument readout.
- Scale: landing fluid `clamp()`, ratio ~1.33, display ceiling 5.5rem.
  App fixed rem scale, ratio 1.2. `text-wrap: balance` on headings.

## Motion

- Library: Framer Motion for DOM, useFrame/GSAP for canvas.
- Curves: `cubic-bezier(0.22, 1, 0.36, 1)` (expo-out family). No bounce.
- Landing: one orchestrated hero sequence (nebula fade-up, title tracking
  in, CTA rise) ~1.2 s total; scroll acts reveal once, generously.
- App: 150–220 ms state transitions only. No entrance choreography.
- Canvas idle cost: `frameloop` drops to demand when tab blurred;
  starfield twinkle is one time uniform, not per-star JS.
- `prefers-reduced-motion`: all DOM animation becomes opacity-only ≤150 ms;
  galaxy autorotation stops; hero renders its final frame statically.

## Components

shadcn-style primitives in `components/ui`: Button (solid ember / ghost /
outline), Input, Label, Card, Dialog, Tabs, Badge, Skeleton, Toast. Every
interactive component ships default/hover/focus-visible/active/disabled/
loading. Focus rings: 2px `--starlight` offset ring — starlight means
"you are here" everywhere (selection halo in the galaxy uses it too).

Glass is rationed: exactly two glass surfaces exist in the product — the
auth panel floating over the starfield and the galaxy's star detail
panel. Nowhere else. Cards elsewhere are opaque `--surface` with 1px
`--border`.

## Layout

- Landing: full-viewport acts, one idea per fold, asymmetric text blocks
  over full-bleed canvas. Max content width 72rem.
- App: top bar (56px) + content max 80rem; no sidebar — the app has four
  destinations and a top nav carries them.
- Radii: 8px controls, 14px cards, 20px glass panels. Spacing on a 4px
  grid with deliberate rhythm breaks between landing acts.

## Z-index scale

`--z-nav: 40; --z-dropdown: 50; --z-modal-backdrop: 60; --z-modal: 70;
--z-toast: 80; --z-tooltip: 90;`
