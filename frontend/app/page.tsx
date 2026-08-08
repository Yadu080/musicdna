import type { Metadata } from "next";

import Acts from "@/components/landing/Acts";
import DemoGalaxy from "@/components/landing/DemoGalaxy";
import Hero from "@/components/landing/Hero";
import Nav, { Wordmark } from "@/components/landing/Nav";

export const metadata: Metadata = {
  title: "MusicDNA — Your taste, mapped.",
};

export default function LandingPage() {
  return (
    <main>
      <Nav />
      <Hero />
      <Acts />
      <DemoGalaxy />
      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-10">
          <Wordmark className="opacity-80" />
          <p className="text-sm text-muted">
            Built as a multimodal music-intelligence study — vision, language,
            audio, and one very large sky.
          </p>
        </div>
      </footer>
    </main>
  );
}
