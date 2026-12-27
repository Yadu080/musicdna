"use client";

import { AnimatePresence, motion } from "framer-motion";
import { useCallback, useEffect, useRef, useState } from "react";

const ease = [0.22, 1, 0.36, 1] as const;

type Rec = {
  id: string;
  name: string;
  genres: string[];
  similarity: number;
  popularity: number;
  long_tail: boolean;
  selected_for: "relevance" | "calibration" | "discovery";
  because: string;
};

type Diagnostics = {
  calibration: number;
  mean_similarity: number;
  mean_popularity: number;
  slots: { relevance: number; calibration: number; discovery: number };
  your_mix: Record<string, number>;
  list_mix: Record<string, number>;
};

const SLOT_COPY: Record<Rec["selected_for"], string> = {
  relevance: "closest match",
  calibration: "balances your mix",
  discovery: "off the charts",
};

function Slider({
  id,
  label,
  help,
  value,
  onChange,
}: {
  id: string;
  label: string;
  help: string;
  value: number;
  onChange: (v: number) => void;
}) {
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <label htmlFor={id} className="text-sm font-medium text-ink">
          {label}
        </label>
        <span data-metric className="font-mono text-xs text-muted">
          {value.toFixed(2)}
        </span>
      </div>
      <input
        id={id}
        type="range"
        min={0}
        max={1}
        step={0.05}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        // The help text states the trade-off the slider makes. Without
        // this, a screen-reader user hears the name and the number and
        // has no way to know what moving it costs them.
        aria-describedby={`${id}-help`}
        className="mt-2 h-1.5 w-full cursor-pointer appearance-none rounded-full bg-sunken accent-jade"
      />
      <p id={`${id}-help`} className="mt-1.5 text-xs leading-relaxed text-muted">
        {help}
      </p>
    </div>
  );
}

function Stat({
  label,
  value,
  note,
}: {
  label: string;
  value: string;
  note?: string;
}) {
  return (
    <div>
      <p className="font-mono text-[10px] uppercase tracking-widest text-faint">
        {label}
      </p>
      <p
        data-metric
        className="mt-1 font-display text-2xl font-semibold leading-none text-ink"
      >
        {value}
      </p>
      {note ? <p className="mt-1 text-[11px] text-muted">{note}</p> : null}
    </div>
  );
}

/**
 * The recommender's two controls, wired to the live engine.
 *
 * This exists because the argument the engine makes is a trade-off, and
 * a trade-off is far more convincing moved than described. Drag
 * calibration from 0 and watch a genre you actually listen to appear in
 * a list that had none of it, while mean similarity barely moves. That
 * is the whole Steck result, on your own data, in about a second.
 *
 * Both knobs are server-side query parameters rather than client-side
 * filtering — the list is genuinely re-ranked by the same code path the
 * offline benchmark measures, so what you see here is what the numbers
 * in docs/BENCHMARK.md describe.
 */
export default function DiscoveryDial({
  initialLambda = 0.35,
  initialTau = 0.1,
}: {
  initialLambda?: number;
  initialTau?: number;
}) {
  const [lambda, setLambda] = useState(initialLambda);
  const [tau, setTau] = useState(initialTau);
  const [recs, setRecs] = useState<Rec[] | null>(null);
  const [diag, setDiag] = useState<Diagnostics | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const inflight = useRef<AbortController | null>(null);

  const load = useCallback(async (l: number, t: number) => {
    // Dragging a slider fires many changes; abort the previous request so
    // a slow early response can't land after a fast later one and show a
    // list that doesn't match the knobs.
    inflight.current?.abort();
    const ctrl = new AbortController();
    inflight.current = ctrl;
    setPending(true);
    try {
      const res = await fetch(
        `/api/backend/recommendations?k=9&calibration=${l}&discovery=${t}`,
        { signal: ctrl.signal },
      );
      if (!res.ok) {
        setError(
          res.status === 409
            ? "Build your music profile first — then this comes alive."
            : "Couldn't reach the engine.",
        );
        return;
      }
      const body = await res.json();
      setRecs(body.recommendations);
      setDiag(body.diagnostics);
      setError(null);
    } catch (e) {
      if ((e as Error).name !== "AbortError") setError("Couldn't reach the engine.");
    } finally {
      if (inflight.current === ctrl) setPending(false);
    }
  }, []);

  useEffect(() => {
    const id = setTimeout(() => void load(lambda, tau), 180);
    return () => clearTimeout(id);
  }, [lambda, tau, load]);

  const missing = diag
    ? Object.entries(diag.your_mix)
        .filter(([g, w]) => w >= 0.05 && (diag.list_mix[g] ?? 0) <= 0)
        .map(([g]) => g)
    : [];

  return (
    <section className="panel overflow-hidden">
      <div className="grid gap-8 border-b border-line p-6 md:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
        <div className="space-y-6">
          <div>
            <h2 className="font-display text-xl font-bold text-ink">
              Tune the recommender
            </h2>
            <p className="mt-1.5 text-sm leading-relaxed text-muted">
              Two knobs, re-ranked server-side on every change. Pull
              calibration to zero and watch the minority genres in your taste
              disappear from the list.
            </p>
          </div>

          <Slider
            id="calibration"
            label="Match my mix"
            help="Pushes the list's genre balance toward yours. At zero the list is pure similarity, which quietly drops anything you listen to less."
            value={lambda}
            onChange={setLambda}
          />
          <Slider
            id="discovery"
            label="Away from the charts"
            help="Leans toward less-played artists. Costs a little similarity for a lot more of the catalogue."
            value={tau}
            onChange={setTau}
          />
        </div>

        <div
          aria-live="polite"
          className={[
            "rounded-card bg-sunken p-5 transition-opacity duration-200",
            pending ? "opacity-60" : "opacity-100",
          ].join(" ")}
        >
          {error ? (
            <p className="text-sm text-muted">{error}</p>
          ) : diag ? (
            <>
              <div className="grid grid-cols-3 gap-4">
                <Stat
                  label="calibrated"
                  value={`${Math.round(diag.calibration * 100)}%`}
                  note="list mix vs yours"
                />
                <Stat
                  label="similarity"
                  value={diag.mean_similarity.toFixed(2)}
                  note="mean cosine"
                />
                <Stat
                  label="popularity"
                  value={diag.mean_popularity.toFixed(2)}
                  note="lower = deeper cuts"
                />
              </div>

              <div className="mt-5">
                <p className="font-mono text-[10px] uppercase tracking-widest text-faint">
                  why each slot was filled
                </p>
                <div className="mt-2 flex h-2 overflow-hidden rounded-full bg-panel">
                  {(
                    [
                      ["relevance", "var(--jade)"],
                      ["calibration", "var(--signal)"],
                      ["discovery", "var(--amber)"],
                    ] as const
                  ).map(([key, color]) => {
                    const n = diag.slots[key];
                    const total =
                      diag.slots.relevance +
                      diag.slots.calibration +
                      diag.slots.discovery || 1;
                    return n > 0 ? (
                      <motion.span
                        key={key}
                        layout
                        transition={{ duration: 0.4, ease }}
                        title={`${n} × ${SLOT_COPY[key]}`}
                        style={{
                          width: `${(n / total) * 100}%`,
                          background: color,
                        }}
                      />
                    ) : null;
                  })}
                </div>
                <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1">
                  {(["relevance", "calibration", "discovery"] as const).map(
                    (key) => (
                      <li
                        key={key}
                        className="flex items-center gap-1.5 text-[11px] text-muted"
                      >
                        <span
                          aria-hidden
                          className="h-2 w-2 rounded-[2px]"
                          style={{
                            background:
                              key === "relevance"
                                ? "var(--jade)"
                                : key === "calibration"
                                  ? "var(--signal)"
                                  : "var(--amber)",
                          }}
                        />
                        {SLOT_COPY[key]}
                        <span data-metric className="font-mono text-faint">
                          {diag.slots[key]}
                        </span>
                      </li>
                    ),
                  )}
                </ul>
              </div>

              <AnimatePresence mode="wait">
                {missing.length > 0 ? (
                  <motion.p
                    key={missing.join()}
                    initial={{ opacity: 0, y: -4 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.25, ease }}
                    className="mt-4 border-t border-line pt-3 text-xs leading-relaxed text-ink"
                  >
                    <span className="font-medium">Missing from this list:</span>{" "}
                    {missing.join(", ")} — genres you listen to that no slot
                    went to. Raise &ldquo;match my mix&rdquo; to pull them in.
                  </motion.p>
                ) : (
                  <motion.p
                    key="balanced"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    className="mt-4 border-t border-line pt-3 text-xs text-muted"
                  >
                    Every genre you listen to has at least one slot.
                  </motion.p>
                )}
              </AnimatePresence>
            </>
          ) : (
            <p className="text-sm text-muted">Reading the engine…</p>
          )}
        </div>
      </div>

      {recs && recs.length > 0 ? (
        <ul className="divide-y divide-line">
          {recs.map((r, i) => (
            <motion.li
              key={r.id}
              layout
              transition={{ duration: 0.35, ease, delay: i * 0.015 }}
              className="flex flex-wrap items-center gap-x-4 gap-y-1 px-6 py-3"
            >
              <span
                aria-hidden
                className="h-2 w-2 shrink-0 rounded-[2px]"
                style={{
                  background:
                    r.selected_for === "relevance"
                      ? "var(--jade)"
                      : r.selected_for === "calibration"
                        ? "var(--signal)"
                        : "var(--amber)",
                }}
              />
              <span className="min-w-0 flex-1 truncate text-sm font-medium text-ink">
                {r.name}
              </span>
              <span className="min-w-0 flex-[2] truncate text-xs text-muted">
                {r.because}
              </span>
              <span
                data-metric
                className="shrink-0 font-mono text-xs text-faint"
              >
                {r.similarity.toFixed(2)}
              </span>
            </motion.li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
