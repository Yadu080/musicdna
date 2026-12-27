"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import MagneticButton from "@/components/landing/MagneticButton";
import type { GalaxyData } from "@/lib/types";

const SequenceScene = dynamic(
  () => import("@/components/three/SequenceScene"),
  { ssr: false },
);

/**
 * The scroll sequence: one pinned viewport, eight stages, one 3D scene.
 *
 * Two deliberate choices about how this is driven.
 *
 * Pinning is CSS `position: sticky`, not GSAP's `pin: true`. GSAP pins
 * by injecting a spacer element and rewriting layout, which fights
 * Next's hydration and breaks when the viewport resizes mid-scroll.
 * Sticky is one line, is handled by the compositor, and cannot desync.
 * ScrollTrigger is used for the thing it is genuinely best at: mapping
 * scroll position onto a scrubbed 0–1 progress value.
 *
 * Progress goes to a *ref* for the WebGL scene and to React state only
 * when the stage index changes. Scrolling the whole sequence therefore
 * costs eight re-renders rather than several hundred, and the canvas
 * never waits on React at all.
 */

type Stage = {
  id: string;
  at: number;
  kicker: string;
  title: string;
  body: string;
};

const STAGES: Stage[] = [
  {
    id: "ignition",
    at: 0,
    kicker: "001 — ignition",
    title: "Your taste,\nmapped.",
    body: "Not a chart you scroll past. A world you fly through.",
  },
  {
    id: "assembly",
    at: 0.14,
    kicker: "002 — assembly",
    title: "Every artist\nbecomes a star.",
    body: "Position from genre. Brightness from how far off the charts they live.",
  },
  {
    id: "orbit",
    at: 0.3,
    kicker: "003 — survey",
    title: "Sixteen\nconstellations.",
    body: "Lines trace measured similarity in a 22-dimensional space — not chart adjacency.",
  },
  {
    id: "explode",
    at: 0.44,
    kicker: "004 — exploded view",
    title: "Pull it apart\nand it's an instrument.",
    body: "Each constellation separates along its own bearing, the way a drawing separates assemblies.",
  },
  {
    id: "annotate",
    at: 0.57,
    kicker: "005 — annotation",
    title: "Every number\nis measured.",
    body: "Nothing here is decorative. Each reading carries its sample size and its confidence.",
  },
  {
    id: "driver",
    at: 0.69,
    kicker: "006 — the driver",
    title: "Down to\na single star.",
    body: "One artist, resolved against open music databases when the streaming API withholds its tags.",
  },
  {
    id: "vector",
    at: 0.8,
    kicker: "007 — signature",
    title: "Twenty-two\ndimensions.",
    body: "Sixteen genre weights and six acoustic features. This vector is the whole of you, to the engine.",
  },
  {
    id: "reassemble",
    at: 0.91,
    kicker: "008 — reassembly",
    title: "Put back\ntogether, it's you.",
    body: "Then the recommender has to earn its place — and show its working.",
  },
];

type MotionChoice = "auto" | "on" | "off";
const MOTION_KEY = "musicdna:motion";

const VECTOR_DIMS = [
  "indie rock", "dream pop", "electronic", "techno", "hip-hop", "jazz",
  "classical", "metal", "folk", "r&b", "pop", "ambient", "punk", "soul",
  "house", "shoegaze", "energy", "valence", "danceability", "acousticness",
  "intensity", "tempo",
];

export default function Sequence({ data }: { data: GalaxyData | null }) {
  const wrap = useRef<HTMLDivElement>(null);
  const progress = useRef({ value: 0 });
  const focusName = useRef<string | null>(null);
  const keyLight = useRef<HTMLDivElement>(null);
  const [stage, setStage] = useState(0);
  const [focus, setFocus] = useState<string | null>(null);
  const [reduced, setReduced] = useState(false);
  const [choice, setChoice] = useState<MotionChoice>("auto");
  const staticProgress = useRef({ value: 0.3 });

  // Motion preference: the OS setting is the default, and an explicit
  // choice here overrides it.
  //
  // Honouring `prefers-reduced-motion` is not negotiable as a *default*,
  // but treating it as an unappealable verdict is its own failure — a
  // visitor who turned the OS setting on years ago for dock animations
  // is told the sequence does not exist, with no way to ask for it.
  // Default to the system, let the person override, remember the
  // choice.
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const apply = () => {
      const saved =
        typeof localStorage !== "undefined"
          ? localStorage.getItem(MOTION_KEY)
          : null;
      if (saved === "on") setReduced(false);
      else if (saved === "off") setReduced(true);
      else setReduced(mq.matches);
    };
    apply();
    setChoice(
      (typeof localStorage !== "undefined"
        ? (localStorage.getItem(MOTION_KEY) as MotionChoice | null)
        : null) ?? "auto",
    );
    mq.addEventListener("change", apply);
    return () => mq.removeEventListener("change", apply);
  }, []);

  const setMotion = (next: MotionChoice) => {
    localStorage.setItem(MOTION_KEY, next);
    setChoice(next);
    if (next === "auto") {
      setReduced(window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    } else {
      setReduced(next === "off");
    }
  };

  useEffect(() => {
    if (!wrap.current || reduced) return;
    let trigger: { kill: () => void } | null = null;
    let cancelled = false;

    // GSAP is imported here rather than at module scope: it touches
    // `document` on import, and the landing page is statically
    // prerendered.
    void (async () => {
      const [{ default: gsap }, { ScrollTrigger }] = await Promise.all([
        import("gsap"),
        import("gsap/ScrollTrigger"),
      ]);
      if (cancelled || !wrap.current) return;
      gsap.registerPlugin(ScrollTrigger);

      trigger = ScrollTrigger.create({
        trigger: wrap.current,
        start: "top top",
        end: "bottom bottom",
        scrub: true,
        onUpdate: (self) => {
          progress.current.value = self.progress;
          // Only the stage index crosses into React.
          let next = 0;
          for (let i = 0; i < STAGES.length; i++) {
            if (self.progress >= STAGES[i]!.at) next = i;
          }
          setStage((cur) => (cur === next ? cur : next));
          if (focusName.current !== focus) setFocus(focusName.current);
        },
      });
    })();

    return () => {
      cancelled = true;
      trigger?.kill();
    };
  }, [reduced, focus]);

  useEffect(() => {
    const onMove = (e: PointerEvent) => {
      // Written straight to CSS custom properties rather than through
      // state: the key light tracks the cursor at pointer-event rate,
      // which must not re-render React.
      const el = keyLight.current;
      if (el) {
        el.style.setProperty("--kx", `${(e.clientX / window.innerWidth) * 100}%`);
        el.style.setProperty("--ky", `${(e.clientY / window.innerHeight) * 100}%`);
      }
    };
    window.addEventListener("pointermove", onMove, { passive: true });
    return () => window.removeEventListener("pointermove", onMove);
  }, []);

  const current = STAGES[stage]!;

  // Reduced motion gets the same eight stages as a stacked editorial
  // page, not a truncated one. Collapsing the scroll sequence to a
  // single pinned screen would make seven stages of copy unreachable —
  // the animation is the delivery mechanism, not the content, and
  // turning it off must not cost anyone the content.
  if (reduced) {
    return (
      <div className="relative">
        <div className="pointer-events-none fixed inset-0 opacity-50">
          {data ? (
            <SequenceScene
              data={data}
              progress={staticProgress}
              focusName={focusName}
            />
          ) : null}
          <div
            className="absolute inset-0"
            style={{
              background:
                "linear-gradient(to bottom, oklch(0.115 0.004 210 / 0.35), oklch(0.115 0.004 210 / 0.9))",
            }}
          />
        </div>

        <div className="relative mx-auto max-w-[92rem] px-6 md:px-12">
          {STAGES.map((s, i) => (
            <section
              key={s.id}
              className={
                i === 0
                  ? "flex min-h-[86dvh] flex-col justify-center py-16"
                  : "border-t border-line py-20"
              }
            >
              <p className="annotation" data-side="right">
                {s.kicker}
              </p>
              <h2
                className={`${i === 0 ? "display-xl" : "display-lg"} mt-5 max-w-[16ch] whitespace-pre-line`}
              >
                {s.title}
              </h2>
              <p className="mt-6 max-w-[52ch] text-[15px] leading-relaxed text-muted">
                {s.body}
              </p>

              {i === 0 ? (
                <div className="mt-10 flex flex-wrap items-center gap-3">
                  <MagneticButton href="/signup">
                    Map my universe
                  </MagneticButton>
                  <Link
                    href="#configure"
                    className="rounded-[2px] border border-edge px-5 py-3 text-sm text-ink transition-colors hover:border-ink/50 hover:bg-panel"
                  >
                    See the engine
                  </Link>
                </div>
              ) : null}
              {i === 0 ? (
                <div className="mt-8">
                  <MotionToggle
                    choice={choice}
                    reduced={reduced}
                    onChange={setMotion}
                  />
                </div>
              ) : null}

              {i === 4 && data ? (
                <ul className="mt-8 grid max-w-3xl grid-cols-2 gap-x-10 gap-y-2 sm:grid-cols-3">
                  {data.genres.slice(0, 6).map((g) => (
                    <li
                      key={g.id}
                      className="flex items-baseline justify-between border-b border-line py-2"
                    >
                      <span className="annotation">{g.name}</span>
                      <span data-metric className="font-mono text-xs text-ink">
                        {
                          data.artists.filter((a) => a.genres.includes(g.name))
                            .length
                        }
                      </span>
                    </li>
                  ))}
                </ul>
              ) : null}

              {i === 6 ? <VectorReadout animate={false} /> : null}
            </section>
          ))}
        </div>
      </div>
    );
  }


  return (
    <div
      ref={wrap}
      className="relative"
      // Each stage gets a viewport of scroll to breathe. Reduced motion
      // collapses the whole thing to one screen — there is no sequence
      // to scrub, so there is no reason to make someone scroll eight
      // screens past a static image.
      style={{ height: reduced ? "100dvh" : `${STAGES.length * 100}dvh` }}
    >
      <div className="sticky top-0 h-dvh w-full overflow-hidden">
        {data ? (
          <div className="absolute inset-0">
            <SequenceScene
              data={data}
              progress={progress}
              focusName={focusName}
            />
          </div>
        ) : null}

        {/* Directional key light. A dark product shot needs a light
            source or it reads as an unlit black rectangle. */}
        <div
          ref={keyLight}
          aria-hidden
          className="pointer-events-none absolute inset-0 transition-[background-position] duration-700 ease-out"
          style={{
            background:
              "radial-gradient(45rem 32rem at var(--kx, 24%) var(--ky, 12%), oklch(0.93 0.004 210 / 0.075), transparent 70%)",
          }}
        />
        {/* Floor falloff, so type at the bottom always has ground. */}
        <div
          aria-hidden
          className="pointer-events-none absolute inset-x-0 bottom-0 h-1/2"
          style={{
            background:
              "linear-gradient(to top, oklch(0.115 0.004 210) 4%, transparent 100%)",
          }}
        />

        {/* ── Stage copy ────────────────────────────────────────────── */}
        <div className="pointer-events-none absolute inset-0 mx-auto flex max-w-[92rem] flex-col justify-end px-6 pb-24 md:px-12 md:pb-32">
          <p
            key={`${current.id}-k`}
            // Stable hook for the screenshot tooling to seek a stage by
            // name instead of by a guessed scroll fraction.
            data-stage-kicker
            className="annotation animate-[fade_600ms_ease-out]"
            data-side="right"
            style={{ ["--leader" as string]: "72px", marginLeft: "0" }}
          >
            {current.kicker}
          </p>

          <h2
            key={current.id}
            className={[
              stage === 0 ? "display-xl" : "display-lg",
              "mt-5 max-w-[16ch] whitespace-pre-line",
              "animate-[rise_700ms_cubic-bezier(0.22,1,0.36,1)]",
            ].join(" ")}
          >
            {current.title}
          </h2>

          <p
            key={`${current.id}-b`}
            className="mt-6 max-w-[46ch] text-[15px] leading-relaxed text-muted animate-[fade_800ms_ease-out]"
          >
            {current.body}
          </p>

          {stage === 0 ? (
            <div className="pointer-events-auto mt-10 flex flex-wrap items-center gap-3">
              <MagneticButton href="/signup">Map my universe</MagneticButton>
              <Link
                href="#configure"
                className="rounded-[2px] border border-edge px-5 py-3 text-sm text-ink transition-colors hover:border-ink/50 hover:bg-panel"
              >
                See the engine
              </Link>
              <MotionToggle
                choice={choice}
                reduced={reduced}
                onChange={setMotion}
              />
            </div>
          ) : null}
        </div>

        {/* ── Technical annotations, stage 005 ──────────────────────── */}
        {stage === 4 && data ? (
          <ul className="pointer-events-none absolute inset-0 hidden md:block">
            {data.genres.slice(0, 6).map((g, i) => (
              <li
                key={g.id}
                className="absolute animate-[fade_700ms_ease-out]"
                style={{
                  top: `${16 + i * 11}%`,
                  right: "8%",
                  animationDelay: `${i * 90}ms`,
                  animationFillMode: "backwards",
                }}
              >
                <span
                  className="annotation"
                  data-side="left"
                  style={{ ["--leader" as string]: `${90 + i * 26}px` }}
                >
                  {g.name}
                  <span className="ml-3 text-ink">
                    {
                      data.artists.filter((a) => a.genres.includes(g.name))
                        .length
                    }
                  </span>
                </span>
              </li>
            ))}
          </ul>
        ) : null}

        {/* ── The driver, stage 006 ─────────────────────────────────── */}
        {stage === 5 && focus ? (
          <div className="pointer-events-none absolute left-1/2 top-[38%] hidden -translate-x-1/2 md:block">
            <span
              className="annotation"
              data-side="left"
              style={{ ["--leader" as string]: "120px" }}
            >
              resolved artist
              <span className="ml-3 text-ink">{focus}</span>
            </span>
          </div>
        ) : null}

        {/* ── The signature, stage 007 ──────────────────────────────── */}
        {stage === 6 ? (
          <div className="pointer-events-none absolute right-6 top-1/2 hidden w-[min(34rem,40vw)] -translate-y-1/2 md:block">
            <VectorReadout animate />
          </div>
        ) : null}
        {/* Progress rail — the "almost invisible navigation". */}
        <div className="pointer-events-none absolute inset-x-6 bottom-7 hidden items-center gap-1.5 md:flex md:inset-x-12">
          {STAGES.map((s, i) => (
            <span
              key={s.id}
              className="h-[2px] flex-1 transition-colors duration-500"
              style={{
                background: i <= stage ? "var(--jade)" : "var(--hairline)",
                opacity: i <= stage ? 1 : 0.7,
              }}
            />
          ))}
          <span className="ml-3 font-mono text-[10px] tracking-widest text-faint">
            {String(stage + 1).padStart(2, "0")}/{String(STAGES.length).padStart(2, "0")}
          </span>
        </div>
      </div>
    </div>
  );
}

/** Almost-invisible motion control. Lives in the corner, states the
 *  current source of truth, and never shouts. */
function MotionToggle({
  choice,
  reduced,
  onChange,
}: {
  choice: MotionChoice;
  reduced: boolean;
  onChange: (c: MotionChoice) => void;
}) {
  return (
    <div className="pointer-events-auto flex items-center gap-2">
      <span className="annotation">
        motion {reduced ? "off" : "on"}
        {choice === "auto" ? " · following your system" : ""}
      </span>
      <button
        type="button"
        onClick={() => onChange(reduced ? "on" : "off")}
        className="rounded-[2px] border border-edge px-2.5 py-1 font-mono text-[10px] uppercase tracking-widest text-muted transition-colors hover:border-ink/50 hover:text-ink"
      >
        {reduced ? "play the sequence" : "reduce"}
      </button>
    </div>
  );
}

/**
 * The taste vector, drawn as 22 bars.
 *
 * The silhouette is deterministic rather than random. Random bar
 * heights read as a loading skeleton, and a visitor cannot tell a
 * placeholder from a measurement — which is the exact impression this
 * product cannot afford to give. This is a fixed, plausible signature
 * standing in for the real one you get after importing.
 */
function VectorReadout({ animate }: { animate: boolean }) {
  return (
    <div className="milled border border-line bg-panel/70 p-5 backdrop-blur-sm">
      <p className="annotation mb-4">taste vector · 22 dimensions</p>
      <div className="flex h-24 items-end gap-[3px]" aria-hidden>
        {VECTOR_DIMS.map((d, i) => {
          const h = 18 + Math.abs(Math.sin(i * 1.7) * Math.cos(i * 0.6)) * 80;
          return (
            <span
              key={d}
              title={d}
              className="flex-1 rounded-[1px]"
              style={{
                height: `${h}%`,
                background: i < 16 ? "var(--jade)" : "var(--muted)",
                opacity: 0.35 + (h / 100) * 0.65,
                animation: animate
                  ? `grow 600ms cubic-bezier(0.22,1,0.36,1) ${i * 22}ms backwards`
                  : undefined,
              }}
            />
          );
        })}
      </div>
      <div className="mt-3 flex justify-between">
        <span className="annotation">16 genre weights</span>
        <span className="annotation">6 acoustic features</span>
      </div>
    </div>
  );
}
