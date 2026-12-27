import type { Metadata } from "next";

import Configure from "@/components/landing/Configure";
import Nav, { Wordmark } from "@/components/landing/Nav";
import Sequence from "@/components/landing/Sequence";
import { publicGalaxy } from "@/lib/api";
import type { GalaxyData } from "@/lib/types";

export const metadata: Metadata = {
  title: "MusicDNA — Your taste, mapped.",
  description:
    "Your listening history, measured: a 22-dimensional taste vector, an explorable galaxy, and a recommender that shows its working.",
};

export default async function LandingPage() {
  // Server-fetched so the sequence has stars on first paint. A null
  // result renders the copy without the scene rather than an error —
  // the page still says what the product is.
  const galaxy = await publicGalaxy<GalaxyData>();

  return (
    <main>
      <Nav />
      <Sequence data={galaxy} />
      <Configure />
      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-[92rem] flex-wrap items-end justify-between gap-6 px-6 py-12 md:px-12">
          <div>
            <Wordmark />
            <p className="mt-3 max-w-md text-sm leading-relaxed text-muted">
              A multimodal music-intelligence study — vision, language, audio,
              and an evaluation harness that reports who gets recommended, not
              only how accurately.
            </p>
          </div>
          <p className="annotation">
            engine v2 · deterministic · seeded
          </p>
        </div>
      </footer>
    </main>
  );
}
