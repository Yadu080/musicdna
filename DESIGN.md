# Design

## Theme

"A machined instrument lit dramatically in darkness." The reference is
luxury industrial product film, not a dashboard: a precision object on an
obsidian ground, oversized editorial type, thin technical annotation
lines, generous negative space, navigation you barely notice.

Dark is the physical premise rather than a preference — the product is a
night sky, used in a dim room, and the WebGL galaxy needs blackness to
exist. There is no light mode.

> A light-first "Jade Laboratory" system was built and then replaced. It
> was legible and well-formed, and it was also wrong: a bone-and-graphite
> paper surface turns an instrument that renders a galaxy into a report
> about one. The light tokens are gone, but the token *architecture*
> survived the swap unchanged, which is the argument for naming tokens
> semantically rather than by colour.

## Color

Strategy: **Restrained**. Neutrals carry everything; one chromatic accent
marks live data and nothing decorative.

Neutrals hold 0.004–0.008 chroma at hue 210. That is far too little to
read as blue — it reads as cool metal, which is the point. True
chroma-zero grey looks like unstyled default on a black ground, and
anything above ~0.012 starts to look like a blue theme.

```css
:root {
  --field:    oklch(0.115 0.004 210);  /* the void — page ground */
  --panel:    oklch(0.175 0.006 210);  /* raised machined slab */
  --sunken:   oklch(0.145 0.005 210);  /* recessed wells, slider tracks */
  --ink:      oklch(0.930 0.004 210);  /* titanium — 16.60:1 on field */
  --muted:    oklch(0.700 0.008 210);  /* steel — 7.65:1 */
  --faint:    oklch(0.580 0.008 210);  /* graphite, annotations — 4.77:1 */
  --hairline: oklch(0.290 0.006 210);  /* technical lines — decorative */
  --edge:     oklch(0.500 0.008 210);  /* control border — 3.41:1 */
  --jade:     oklch(0.780 0.145 172);  /* the one accent — 10.84:1 */
  --amber:    oklch(0.800 0.120 78);
  --rose:     oklch(0.680 0.170 22);
}
```

Every pair was solved numerically, not estimated. Two that are easy to
get wrong and did fail a first pass:

- `--faint` carries annotation **text**, so it needs 4.5:1, not the 3:1 a
  decorative line needs. At L 0.52 it measured 3.71 and was raised.
- `--edge` bounds controls (WCAG 1.4.11, 3:1). At L 0.40 it measured 2.22
  — a hairline that looks right until someone needs to find the edge of
  an input.

`--hairline` is the genuinely decorative line: leader lines and grid
marks, no contrast floor, deliberately almost invisible.

### Elevation

On black, depth is **light, not shadow** — a drop shadow is invisible
against the ground. What reads is a lit top edge plus a wide ambient
halo, the way a machined part catches a key light:

```css
--lift-2: inset 0 1px 0 oklch(0.93 0.004 210 / 0.06),
          0 24px 64px oklch(0 0 0 / 0.6);
```

### Glass

Rationed to exactly one surface: panels floating over the live galaxy,
where the blur is doing real work separating UI from a moving scene.
Nowhere else.

## Typography

- Display: **Bricolage Grotesque** (variable; opsz + width axes). Set
  tight but ≥ -0.03em, weight 500–800. Carries the landing and the DNA
  report headlines.
- UI / body: system stack `-apple-system, "SF Pro Text", "Segoe UI",
  sans-serif` — the app register earns the native default.
- Data / coordinates: **Spline Sans Mono** for numbers, vectors, axis
  labels — earned, this is literally an instrument readout.
- Scale: landing fluid `clamp()`, ratio ~1.33, display ceiling 8.5rem
  (`clamp(2.75rem, 11vw, 8.5rem)`) — deliberately above the usual 6rem
  guidance, because the landing is a product film and the type is the
  set. Verified not to overflow at 375px, where it resolves to 44px.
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

shadcn-style primitives in `components/ui`: Button (solid / ghost /
outline), Input, Label, Card, Dialog, Tabs, Badge, Skeleton, Toast. Every
interactive component ships default/hover/focus-visible/active/disabled/
loading states.

Badge tones are named by **role**, not by colour — `neutral`, `solid`,
`accent`, `caution`. A tone called `ember` had to be renamed in every
call site when the palette changed; a tone called `accent` did not.

Focus rings: 2px `--jade` offset ring. Jade means "live data" and "you
are here" throughout, including the galaxy's selection halo.

Glass is rationed to one surface type: panels floating over the live
galaxy, where the blur genuinely separates UI from a moving scene.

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
