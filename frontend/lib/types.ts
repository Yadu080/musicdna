export interface ApiUser {
  id: string;
  email: string;
  username: string;
  display_name: string | null;
  avatar_seed: string;
  bio: string | null;
  is_public: boolean;
  created_at: string;
}

export interface AudioFeatures {
  energy: number;
  valence: number;
  danceability: number;
  acousticness: number;
  intensity: number;
  tempo: number;
}

export interface Personality {
  archetype: string;
  tagline: string;
  traits: Record<string, number>;
  dominant_emotion: string | null;
  genre_breadth: number;
}

export interface MusicProfile {
  favorite_artists: string[];
  favorite_genres: string[];
  free_text: string | null;
  audio_features: AudioFeatures;
  personality: Personality;
  timeline: TimelineEntry[];
  source: "manual" | "spotify";
  insights: SpotifyInsights | null;
  updated_at: string;
}

export interface GenreAffinity {
  genre: string;
  weight: number;
}

/** Every reading the engine produces carries how much to trust it.
 *
 * `value` is null when the engine could not compute it at all, which is
 * distinct from a computed value it has low confidence in — the UI must
 * not render those two states the same way. `needs` says what would
 * improve the reading, so a thin result reads as "feed me more" rather
 * than as a broken product. The legacy `score` and `label` keys are
 * still emitted by the backend for older consumers. */
export interface ConfidenceRead {
  value: number | null;
  /** 0–1 sufficiency, from the sample size relative to what the metric
   *  needs. Not a statistical confidence level. */
  confidence: number;
  level: "none" | "low" | "moderate" | "high";
  /** Observations the reading is based on. */
  n: number;
  /** What it was computed from: "spotify popularity", "listener counts",
   *  or "unavailable" when no source exists. */
  basis: string;
  label: string;
  /** Seeded percentile bootstrap, absent below three observations. */
  interval?: [number, number];
  needs?: string;
  score: number;
}

export interface ObscurityRead extends ConfidenceRead {
  mean_popularity: number | null;
}

export interface DriftRead extends ConfidenceRead {
  emerging: string[];
  fading: string[];
}

export interface Era {
  era: string;
  range: string;
  genres: string[];
  note: string;
  artists: string[];
}

export interface SpotifyArtist {
  id: string | null;
  name: string;
  genres: string[];
  popularity: number;
  image: string | null;
  url: string | null;
}

export interface PlaylistRead {
  count: number;
  naming_style: string;
  dominant_emotion: string | null;
  recurring_words: string[];
  topics: string[];
}

export interface Swatch {
  hex: string;
  share: number;
  mood: string;
}

export interface SourceCounts {
  top_artists: number;
  top_tracks: number;
  saved_tracks: number;
  followed_artists: number;
  recently_played: number;
  playlists: number;
  artists_resolved: number;
}

export interface SpotifyInsights {
  sources?: SourceCounts;
  genre_affinities: GenreAffinity[];
  genre_coverage: number;
  obscurity: ObscurityRead;
  drift: DriftRead;
  eras: Era[];
  top_artists: SpotifyArtist[];
  top_tracks: { name: string; artist: string; album: string | null }[];
  playlist_read: PlaylistRead;
  palette: Swatch[];
  counts: { artists: number; tracks: number; playlists: number };
  spotify: {
    id: string | null;
    display_name: string | null;
    followers: number | null;
    country: string | null;
  };
}

export interface ImportSummary extends SpotifyInsights {
  audio_features: AudioFeatures;
  personality: Personality;
  favorite_artists: string[];
  favorite_genres: string[];
  timeline: TimelineEntry[];
  /** True when this came from the sample library rather than a real
   * Spotify account. Nothing was written to the user's profile. */
  demo?: boolean;
  /** Scopes granted before they existed — reconnecting reads more. */
  missing_scopes?: string[];
}

export interface LyricsAnalysis {
  analysis_id: string;
  engine: string;
  emotions: Record<string, number>;
  dominant_emotion: string;
  sentiment: number;
  topics: string[];
  keywords: string[];
  word_count: number;
}

export interface ImageAnalysis {
  analysis_id: string;
  engine: string;
  palette: { hex: string; share: number; hsv: [number, number, number] }[];
  mood: string;
  style: string;
  brightness: number;
  saturation: number;
  contrast: number;
}

export interface PlaylistAnalysis {
  analysis_id: string;
  engine: string;
  count: number;
  naming_style: string;
  emotions: Record<string, number>;
  dominant_emotion: string | null;
  topics: string[];
  recurring_words: string[];
  avg_title_length?: number;
}

export interface AudioAnalysis {
  analysis_id: string;
  engine: string;
  tempo_bpm: number;
  beats_detected: number;
  energy: number;
  loudness: number;
  brightness: number;
  danceability: number;
  noisiness: number;
  duration_analyzed_s: number;
}

export interface SavedAnalysis {
  id: string;
  kind: "lyrics" | "image" | "audio" | "playlist";
  input_meta: Record<string, unknown>;
  result: Record<string, unknown>;
  created_at: string;
}

export interface SpotifyStatus {
  connected: boolean;
  display_name?: string | null;
  spotify_id?: string;
  connected_at?: string;
  last_import_at?: string | null;
}

export interface TimelineEntry {
  era: string;
  genres: string[];
  note: string;
}

export interface GalaxyArtist {
  id: string;
  name: string;
  genres: string[];
  popularity: number;
  color: string;
  position: [number, number, number];
}

export interface GalaxyGenre {
  id: string;
  name: string;
  position: [number, number, number];
  hue: number;
}

export interface GalaxyData {
  artists: GalaxyArtist[];
  genres: GalaxyGenre[];
  edges: [string, string, number][];
}

export interface DeviceSession {
  id: string;
  user_agent: string | null;
  ip: string | null;
  created_at: string;
  last_seen_at: string;
  current: boolean;
}

export interface Recommendation {
  id: string;
  name: string;
  genres: string[];
  color: string;
  score: number;
  because: string;
}

export type GraphicsTier = "low" | "medium" | "high";
