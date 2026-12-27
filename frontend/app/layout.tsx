import type { Metadata, Viewport } from "next";
import { Bricolage_Grotesque, Spline_Sans_Mono } from "next/font/google";

import "./globals.css";

const display = Bricolage_Grotesque({
  subsets: ["latin"],
  variable: "--font-display",
  display: "swap",
});

const mono = Spline_Sans_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "MusicDNA — Your taste, mapped.",
    template: "%s · MusicDNA",
  },
  description:
    "MusicDNA turns your listening life into an explorable universe: artists as stars, genres as constellations, and a musical identity computed from everything you love.",
};

export const viewport: Viewport = {
  themeColor: "#040506",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${display.variable} ${mono.variable}`}>
      <body className="min-h-dvh font-sans">
        {/* Atmosphere sits behind everything, fixed, and never takes a
            click. Rendered once in the root layout rather than per page
            so it does not flash or re-composite on navigation. All of
            it is generated CSS — no image request. */}
        <div className="atmosphere" aria-hidden />
        <div className="grid-field" aria-hidden />
        <div className="vignette" aria-hidden />
        <div className="relative" style={{ zIndex: 1 }}>
          {children}
        </div>
      </body>
    </html>
  );
}
