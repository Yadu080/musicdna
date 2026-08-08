import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // The floating dev badge overlaps the UI and appears in every capture.
  devIndicators: false,
  // Spotify requires the loopback IP for http redirect URIs, so the app is
  // browsed at 127.0.0.1 during Spotify work and localhost otherwise.
  // Next.js warns about the cross-origin dev asset requests without this.
  allowedDevOrigins: ["127.0.0.1", "localhost"],
  images: {
    remotePatterns: [
      { protocol: "https", hostname: "i.scdn.co" },
      { protocol: "https", hostname: "mosaic.scdn.co" },
      { protocol: "https", hostname: "image-cdn-ak.spotifycdn.com" },
      { protocol: "https", hostname: "image-cdn-fa.spotifycdn.com" },
    ],
  },
};

export default nextConfig;
