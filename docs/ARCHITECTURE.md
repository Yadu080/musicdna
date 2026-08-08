# MusicDNA — System Design

> "Spotify Wrapped meets Interstellar meets a cutting-edge AI research lab."

This document contains the nine pre-implementation deliverables:
architecture, database schema, API design, auth flow, wireframes, 3D scene
structure, folder structure, AI pipeline, and deployment plan.

Target dev machine: **MacBook Air M1, 8 GB RAM** — every decision below is
made under that constraint.

---

## 1. System architecture

```
┌────────────────────────────────────────────────────────────────────┐
│                          BROWSER (client)                          │
│                                                                    │
│  Next.js 15 App Router · React 19 · TypeScript strict              │
│  ┌──────────────┐ ┌───────────────┐ ┌───────────────────────────┐  │
│  │ Landing      │ │ Auth screens  │ │ App shell (protected)     │  │
│  │ R3F hero     │ │ NextAuth      │ │ Dashboard · Galaxy ·      │  │
│  │ particles    │ │ credentials   │ │ Profile · Settings        │  │
│  └──────┬───────┘ │ + OAuth       │ └────────────┬──────────────┘  │
│         │         └───────┬───────┘              │                 │
│  ┌──────▼───────────────────────────────────────▼───────────────┐  │
│  │  Graphics tier manager (low / medium / high)                 │  │
│  │  R3F + Three.js: instanced stars, custom GLSL shaders        │  │
│  └──────────────────────────────────────────────────────────────┘  │
└───────────────┬───────────────────────────────┬────────────────────┘
                │  NextAuth JWT (httpOnly)      │  REST + bearer JWT
                ▼                               ▼
┌───────────────────────────┐   ┌───────────────────────────────────┐
│  Next.js server runtime   │   │  FastAPI backend (uvicorn)        │
│  · NextAuth route handler │   │  /api/v1: auth · users · analysis │
│  · route protection       │   │  · galaxy · social                │
│  · OAuth token exchange   │   │  ┌─────────────────────────────┐  │
└───────────────────────────┘   │  │ ML services (lazy singletons)│ │
                                │  │ cv · nlp · audio · vectors   │  │
                                │  └─────────────────────────────┘  │
                                │  SQLAlchemy ORM                   │
                                └───────┬──────────────┬────────────┘
                                        ▼              ▼
                                ┌──────────────┐ ┌──────────────────┐
                                │ SQLite (dev) │ │ FAISS (CPU, flat)│
                                │ Postgres     │ │ on-disk index    │
                                │ (prod)       │ └──────────────────┘
                                └──────────────┘
```

Key decisions (and why, given 8 GB RAM):

- **Two processes only** in dev: `next dev` and `uvicorn`. No Docker, no
  Redis, no Neo4j, no Postgres locally. Each of those is 200 MB–1 GB of
  resident memory the machine doesn't have.
- **Graph data** (artist↔genre↔user relationships) is modeled as plain
  relational edge tables + an in-memory NetworkX-style adjacency built at
  request time. Neo4j is a production-scaling option, not a dev dependency.
- **Redis roles** (session cache, rate limiting) are served in dev by an
  in-process TTL cache. Same interface, swappable in prod.
- **ML models are lazy singletons**: nothing loads at boot; each model
  loads on first use and only one heavyweight model may be resident at a
  time (an LRU of size 1 for anything > 300 MB). Every ML feature has a
  deterministic classical fallback so the product works with zero models
  installed.
- **JWTs are the single auth currency.** NextAuth manages the browser
  session; the FastAPI backend mints and verifies its own access tokens.
  The NextAuth JWT carries the backend token so server components can call
  FastAPI on the user's behalf.

## 2. Database schema

SQLite in dev, Postgres in prod — schema written in SQLAlchemy with
dialect-neutral types. UUIDs stored as 36-char strings.

```
users
  id            TEXT PK (uuid)
  email         TEXT UNIQUE NOT NULL
  username      TEXT UNIQUE NOT NULL
  password_hash TEXT NULL          -- null for OAuth-only accounts
  avatar_seed   TEXT NOT NULL      -- deterministic generated avatar
  display_name  TEXT
  bio           TEXT
  is_public     BOOLEAN DEFAULT 1
  created_at    DATETIME
  updated_at    DATETIME

oauth_accounts
  id            TEXT PK
  user_id       TEXT FK → users.id
  provider      TEXT   -- google | github | spotify
  provider_uid  TEXT
  UNIQUE(provider, provider_uid)

sessions                      -- device/session history
  id            TEXT PK
  user_id       TEXT FK
  refresh_hash  TEXT          -- sha256 of refresh token
  user_agent    TEXT
  ip            TEXT
  created_at    DATETIME
  last_seen_at  DATETIME
  revoked_at    DATETIME NULL

password_resets
  id            TEXT PK
  user_id       TEXT FK
  token_hash    TEXT
  expires_at    DATETIME
  used_at       DATETIME NULL

artists
  id            TEXT PK
  name          TEXT
  genres        JSON          -- ["dream pop", ...]
  popularity    REAL          -- 0..1
  color         TEXT          -- oklch string, star tint
  position      JSON          -- [x, y, z] precomputed galaxy coords
  embedding_id  INTEGER NULL  -- row in FAISS index

genres
  id            TEXT PK
  name          TEXT
  parent_id     TEXT NULL
  position      JSON          -- constellation centroid

artist_relations              -- edge table (the "graph database" in dev)
  from_id       TEXT FK → artists.id
  to_id         TEXT FK → artists.id
  weight        REAL          -- similarity 0..1
  PRIMARY KEY(from_id, to_id)

user_music_profiles           -- one per user, the "Music DNA"
  user_id       TEXT PK FK
  favorite_artists JSON
  favorite_genres  JSON
  free_text        TEXT       -- user-written taste description
  audio_features   JSON       -- {energy, valence, danceability, ...}
  personality      JSON       -- computed archetype + trait scores
  taste_vector     JSON       -- 22-d fused vector (mirrored into FAISS)
  timeline         JSON       -- [{era, genres, note}]
  source           TEXT       -- manual | spotify
  insights         JSON       -- Spotify extras: affinities, obscurity,
                              -- drift, eras, palette, top artists
  updated_at       DATETIME

spotify_connections           -- a DATA connection, not an identity
  user_id       TEXT PK FK
  spotify_id    TEXT
  display_name  TEXT
  access_token  TEXT          -- Fernet-encrypted at rest
  refresh_token TEXT          -- Fernet-encrypted at rest
  expires_at    DATETIME
  scopes        TEXT
  connected_at  DATETIME
  last_import_at DATETIME NULL

analyses                      -- saved analysis runs
  id            TEXT PK
  user_id       TEXT FK
  kind          TEXT          -- lyrics | image | audio | playlist
  input_meta    JSON
  result        JSON
  created_at    DATETIME

follows
  follower_id   TEXT FK
  followee_id   TEXT FK
  created_at    DATETIME
  PRIMARY KEY(follower_id, followee_id)
```

## 3. API design

FastAPI, versioned under `/api/v1`. All responses
`{ "data": ..., "error": null }` envelopes; errors are RFC-7807-shaped.

```
POST   /auth/register            {email, username, password} → tokens + user
POST   /auth/login               {email, password}           → tokens + user
POST   /auth/oauth               {provider, provider_uid, email, name, avatar}
                                 (called by NextAuth after provider verify)
POST   /auth/refresh             {refresh_token} → new access token
POST   /auth/logout              revoke current session
POST   /auth/forgot-password     {email}      → always 202
POST   /auth/reset-password      {token, new_password}
GET    /auth/sessions            device/session history
DELETE /auth/sessions/{id}       revoke one device

GET    /users/me                 profile + music profile
PATCH  /users/me                 update profile fields
GET    /users/{username}         public profile
POST   /users/me/follow/{id}     follow / DELETE to unfollow
GET    /users/me/matches         similar-user matching (vector search)
GET    /users/{a}/compat/{b}     compatibility score 0..100

PUT    /profile/music            favorite artists/genres/free text
GET    /profile/music/personality  computed Music DNA report

POST   /analyze/lyrics           {text} → emotions, sentiment, topics
POST   /analyze/image            multipart → palette, mood, style, embedding
POST   /analyze/audio            multipart → tempo, energy, fingerprint
POST   /analyze/playlist         {titles[]} → aesthetic clusters

GET    /galaxy                   full scene graph: artists, genres, edges,
                                 positions (cached, ~50 KB gzipped)
GET    /galaxy/artist/{id}       star detail + neighbors
GET    /recommendations          taste-vector KNN over artists

GET    /spotify/status           connected? last import?
POST   /spotify/link             store tokens (called by the Next.js
                                 OAuth callback after code exchange)
POST   /spotify/import           read listening history → rebuild DNA
POST   /spotify/import/demo      same pipeline over the sample library;
                                 flagged demo, never persisted
DELETE /spotify                  disconnect + delete stored tokens
```

### Spotify connection flow

Signing in *with* Spotify (identity) and connecting Spotify (data access)
are separate acts, so they use separate routes and separate scopes.

```
 /import ──▶ GET /api/spotify/connect  (Next.js)
              └─ HMAC-signed state + httpOnly nonce cookie
              └─ 302 to accounts.spotify.com/authorize (read-only scopes)
 user consents
 Spotify ──▶ GET /api/spotify/callback (Next.js)
              └─ verify state vs cookie (timing-safe)
              └─ exchange code → access + refresh tokens
              └─ GET /v1/me to identify the account
              └─ POST fastapi /spotify/link  (bearer = session's backend
                 JWT) → Fernet-encrypt and store
              └─ 302 /import?connected=1
 /import ──▶ POST /spotify/import
              └─ refresh access token if expired (rotates stored token)
              └─ parallel: top artists ×3 ranges, top tracks, playlists
              └─ build_summary() → profile + insights + taste vector
```

## 4. Authentication flow

```
Credentials:
 browser ── email/pw ──▶ NextAuth authorize()
                          └─▶ POST fastapi /auth/login
                               └─ verify bcrypt hash
                               └─ mint access JWT (15 min) + refresh (30 d)
                               └─ insert sessions row (device history)
                          ◀── {user, tokens}
 NextAuth encodes {user, backendAccessToken, backendRefreshToken}
 into its own encrypted JWT cookie (httpOnly, SameSite=Lax).

OAuth (Google / GitHub / Spotify):
 browser ─▶ NextAuth provider redirect ─▶ provider consent
 provider ─▶ callback with profile
 NextAuth signIn() ─▶ POST fastapi /auth/oauth (server-to-server, shared
 secret) ─ find-or-create user + oauth_accounts row ─▶ tokens as above.

Requests:
 Server components / route handlers read the NextAuth JWT, attach
 `Authorization: Bearer <backendAccessToken>` to FastAPI calls.
 On 401, NextAuth's jwt() callback rotates via /auth/refresh.

Protection:
 middleware.ts guards /dashboard, /galaxy, /profile, /settings.
 FastAPI guards everything except /auth/* and /galaxy with a JWT
 dependency.

Reset:
 forgot-password issues a one-time token (hashed at rest, 30 min TTL);
 in dev the reset link is printed to the backend console (no SMTP).
```

## 5. UI wireframes

```
LANDING (/)                              AUTH (/login, /signup)
┌──────────────────────────────┐         ┌──────────────────────────┐
│ nav: logo ··· login [enter]  │         │  starfield (dim, slow)   │
│                              │         │   ┌──────────────────┐   │
│   ███ WebGL particle nebula  │         │   │ glass panel      │   │
│   MusicDNA                   │         │   │ email            │   │
│   "Your taste, mapped."      │         │   │ password         │   │
│   [Map my universe] [demo]   │         │   │ [continue]       │   │
│                              │         │   │ ─── or ───       │   │
│ (scroll) ── how it works ──  │         │   │ G · GH · Spotify │   │
│ three feature acts, each a   │         │   └──────────────────┘   │
│ full viewport w/ shader bg   │         └──────────────────────────┘
│ (scroll) ── live galaxy ──   │
│ embedded mini-galaxy, auto-  │         DASHBOARD (/dashboard)
│ rotating, "explore yours"    │         ┌──────────────────────────┐
│ footer: minimal              │         │ topbar: logo, cmd-k, me  │
└──────────────────────────────┘         │ ┌────────┐ ┌───────────┐ │
                                         │ │ DNA    │ │ radar     │ │
GALAXY (/galaxy)                         │ │ helix  │ │ features  │ │
┌──────────────────────────────┐         │ │ card   │ └───────────┘ │
│ full-viewport WebGL          │         │ │        │ ┌───────────┐ │
│ · artists = stars            │         │ └────────┘ │ timeline  │ │
│ · genres = constellations    │         │ ┌──────────┴─────────┐  │
│ · drag orbit, wheel zoom     │         │ │ top artists strip  │  │
│ · click star → side panel    │         │ └────────────────────┘  │
│ ┌─────────┐        ┌───────┐ │         └──────────────────────────┘
│ │ legend  │        │ star  │ │
│ │ + tier  │        │ panel │ │
│ └─────────┘        └───────┘ │
└──────────────────────────────┘
```

## 6. 3D scene structure

```
<GalaxyCanvas>                       # R3F Canvas, dpr clamped by tier
 ├─ <AdaptiveRenderer>               # frameloop="demand" when idle
 ├─ <CameraRig>                      # lerped orbit + fly-to on select
 ├─ <Starfield count={tier}>        # background: 1 instanced Points
 │    shader: size attenuation, twinkle via time uniform
 ├─ <ArtistStars>                    # InstancedMesh, one draw call
 │    per-instance: position, color (genre hue), scale (popularity)
 │    raycast → hover glow, click → select
 ├─ <ConstellationLines>             # LineSegments, genre edges
 ├─ <GenreNebulae>                   # 6-10 billboarded shader sprites
 │    (fbm noise fog, cheap — no volumetrics on M1)
 ├─ <SelectionHalo>                  # ring shader around selected star
 └─ <Postprocessing>                 # bloom only, half-res, high tier only
```

Performance budget (M1 Air, 60 fps):
| tier   | bg stars | artist stars | nebulae | bloom | dpr  |
|--------|----------|--------------|---------|-------|------|
| low    | 1 500    | ≤ 200        | 0       | off   | 1    |
| medium | 4 000    | ≤ 400        | 4       | off   | 1.5  |
| high   | 8 000    | ≤ 800        | 8       | half-res | 2 |

Tier detection: `navigator.deviceMemory`, `hardwareConcurrency`, WebGL
renderer string, and a 1-second rolling FPS probe that downgrades live.
Everything is instanced; zero per-star React components.

## 7. Folder structure

```
musicrecom/
├─ docs/                    # this file + auth/deploy details
├─ frontend/
│  ├─ app/
│  │  ├─ (marketing)/page.tsx          # landing
│  │  ├─ (auth)/login|signup|forgot-password|reset-password/
│  │  ├─ (app)/dashboard|galaxy|profile|settings/
│  │  └─ api/auth/[...nextauth]/route.ts
│  ├─ components/
│  │  ├─ ui/                # button, input, card, dialog … (shadcn-style)
│  │  ├─ landing/           # hero, feature acts, marquee
│  │  ├─ three/             # GalaxyCanvas, Starfield, shaders/
│  │  ├─ auth/              # forms
│  │  └─ dashboard/         # DNA card, radar, timeline
│  ├─ hooks/                # useGraphicsTier, usePointer, useReducedMotion
│  ├─ lib/                  # auth.ts, api.ts, utils.ts, types.ts
│  └─ middleware.ts
└─ backend/
   ├─ main.py
   ├─ api/                  # auth users profile analyze galaxy spotify
   ├─ core/                 # config, security, crypto, deps
   ├─ database/             # engine, models, seed, migrate
   ├─ tests/                # api, spotify import, genre mapping
   ├─ services/             # spotify_client (HTTP) · spotify_import (pure)
   │                        # · history_import · genre_resolver
   │                        # · sample_library
   └─ ml/
      ├─ registry.py        # lazy singleton loader + memory guard
      ├─ taste.py           # genre priors, vectors, archetypes, drift
      ├─ spotify_map.py     # Spotify micro-genres → canonical space
      ├─ cv/                # palette extraction, CLIP (optional)
      ├─ nlp/               # emotion lexicon, playlist read, MiniLM
      ├─ audio/             # librosa features (optional import)
      ├─ vector_store/      # FAISS wrapper w/ numpy fallback
      └─ graph/             # artist relation builder
```

## 8. AI pipeline

Every pipeline has two rails: a **classical rail** (always available, pure
Python/NumPy, < 50 MB RAM) and a **model rail** (opt-in, lazy-loaded,
quantized where possible). The API response shape is identical on both
rails; a `"engine"` field reports which rail ran.

```
SPOTIFY LIBRARY        top artists ×3 time ranges → micro-genres mapped to
                       the 16 canonical genres (longest-needle match,
                       per-rule confidence), weighted by rank decay and
                       range recency → affinity distribution
                       · features: priors blended BY WEIGHT, not by set
                       · adventurousness: normalized Shannon entropy of the
                         affinity distribution (a raw genre count saturates)
                       · obscurity: 1 − mean(popularity)/100
                       · drift: 1 − cosine(long_term, short_term) + the
                         rising/receding genre deltas
                       · eras: a narrative per time range → timeline
IMAGE (album art)      classical: k-means palette (Pillow) + HSV mood
                       model:     CLIP ViT-B/32 (~350 MB) → embedding,
                                  zero-shot style labels
LYRICS / TEXT          classical: NRC-style emotion lexicon + heuristics
                       model:     all-MiniLM-L6-v2 (~90 MB) sentence
                                  embeddings → topic clusters
AUDIO                  classical: librosa tempo/onset/spectral features
                       model:     YAMNet-class tagging (optional)
TASTE VECTOR           genre one-hot ⊕ audio-feature vector ⊕ text
                       embedding → 128-d fused vector → FAISS (IndexFlatIP)
PERSONALITY            taste vector → rule-based archetype mapping
                       (8 archetypes, e.g. "Nocturnal Cartographer")
RECOMMENDATIONS        KNN over artist embeddings, re-ranked by genre
                       overlap + popularity prior
COMPATIBILITY          cosine(userA, userB) blended with Jaccard of
                       favorite sets → 0-100 score
```

Memory guard: `ml/registry.py` refuses to load a second >300 MB model;
the least-recently-used one is evicted first. `MUSICDNA_ML=off` env var
forces classical rails everywhere (default in dev).

## 9. Deployment plan

| stage | frontend | backend | data |
|-------|----------|---------|------|
| dev (M1 Air) | `npm run dev` | `uvicorn main:app --reload` | SQLite file, FAISS on disk |
| production | Vercel (frontend project root) | Railway or Render (Dockerfile provided, optional) | Railway Postgres + persistent volume for FAISS |

- Env promotion: `.env.local` (frontend) / `.env` (backend) → Vercel and
  Railway dashboards. `AUTH_SECRET`, `BACKEND_JWT_SECRET`,
  `INTERNAL_API_KEY` and OAuth client secrets are the only required
  secrets.
- CORS: backend allows the Vercel domain + localhost:3000.
- The backend Dockerfile targets `linux/amd64` slim Python, installs only
  the classical rail by default; model rail added via build arg.
- Monitoring hooks (MLflow / W&B) are wired behind `MUSICDNA_TRACKING`
  env — no-ops unless configured, so dev machines never pay for them.
