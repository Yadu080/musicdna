<div align="center">

# MusicDNA

### Your taste, mapped.

Your music taste isn't a top-five list. It's a shape — and this turns it into
one you can actually fly through.

<br>

![Next.js](https://img.shields.io/badge/Next.js_15-000000?style=for-the-badge&logo=nextdotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white)
![Three.js](https://img.shields.io/badge/Three.js-000000?style=for-the-badge&logo=threedotjs&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Tailwind](https://img.shields.io/badge/Tailwind-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white)

**118 tests · strict TypeScript · 60fps on 8 GB of RAM · no GPU**

<br>

<img src="docs/screenshots/01-landing.png" alt="MusicDNA landing page — a spiral nebula of ember-coloured particles rendered in WebGL behind the headline 'Your taste, mapped.'" width="100%">

</div>

<br>

---

## What you get

Connect Spotify, upload your listening history, or just tell it what you like.
A minute later you have:

<table>
<tr>
<td width="50%" valign="top">

**A musical archetype**
One of eight, computed from the acoustic shape of everything you play —
*Nocturnal Cartographer*, *Circuit Dreamer*, *Solar Anthemist*.

**Genre gravity**
Not a list. A weighted distribution: 51% pop reads completely differently
from 5% pop.

**How far from the charts you live**
Measured against how widely known your artists actually are.

</td>
<td width="50%" valign="top">

**How your taste is drifting**
Your all-time self against your recent self, with the genres rising and
receding between them.

**Your listening eras**
A narrative timeline built from real dates, not vibes.

**A galaxy you can fly through**
Every artist a star, every genre a constellation.

</td>
</tr>
</table>

<br>

---

## The galaxy

<img src="docs/screenshots/09-galaxy.png" alt="The 3D music galaxy — over a hundred artists rendered as glowing coloured stars grouped into labelled genre constellations, joined by faint similarity lines" width="100%">

Drag to orbit. Scroll to zoom. Click any star and the camera flies to it,
opening the artists nearest it in taste-space — then "travel" between them and
walk your own graph. Your favourites glow brighter than the rest.

**It runs at 60fps on a MacBook Air** because every star is one GPU draw call
with the glow computed in a shader — no per-star objects, no postprocessing.
Quality scales itself to your device, and there's a full list view for anyone
who'd rather read than fly.

<br>

---

## Your report

<img src="docs/screenshots/07-dashboard.png" alt="The dashboard showing the archetype 'Horizon Seeker' with animated trait meters, an audio-feature radar chart, charted genres and artists, and scored recommendations" width="100%">

<img src="docs/screenshots/06-dna-report.png" alt="The import reveal — archetype, per-source record counts, genre gravity bars, distance from the charts, taste drift with rising and receding genres, brightest stars, and listening eras" width="100%">

Every import shows **what it read** next to **what it concluded** — how many
artists, tracks and playlists went in, and exactly which genres came out. No
black box.

<br>

---

## The lab

<img src="docs/screenshots/08-lab.png" alt="The analysis lab — a pasted lyric analysed into a dominant emotion of melancholy, with a sentiment score and a ranked emotion distribution" width="100%">

Four analyzers you can point at anything, no account connection needed:

- **Paste a lyric** → its emotional weather, sentiment and themes
- **Upload album art** → the palette, mood and visual style it's built from
- **Paste playlist names** → what your naming habits say about you
- **Upload a track** → tempo, energy, brightness, danceability

<br>

---

## Getting your music in

<img src="docs/screenshots/05-import.png" alt="The import page showing two side-by-side options — connect Spotify instantly, or upload your Spotify data export with four numbered steps" width="100%">

Two routes, both honest about their trade-offs.

### Connect Spotify — instant

One click, reads your top artists and tracks across three time ranges, saved
songs and albums, followed artists, recent plays and playlist names.

> **Heads up:** Spotify restricts new apps to accounts the developer has added
> by hand. If you're running your own copy, add people under *User Management*
> in your Spotify app dashboard (up to 25). If Spotify refuses someone, the
> upload below works for anyone.

### Upload your Spotify data — complete

Spotify's API will only ever show your last 50 plays. Your **data export**
contains every song you have ever played, often going back years — which makes
for a far sharper result.

1. Open [Spotify → Account → Privacy](https://www.spotify.com/account/privacy/)
2. Tick **Extended streaming history** and request the download
3. Confirm the email Spotify sends, then wait — usually a few days
4. Upload the `.zip` exactly as it arrived

MusicDNA reads it, ranks your artists by **listening time** rather than play
count, counts anything under 30 seconds as a skip, and builds per-year eras.
The file is read and discarded; only the analysis is kept.

### No Spotify at all?

Run it on a sample library to see exactly what it produces, or fill in a short
taste survey by hand. Both work with zero setup.

<br>

---

## How it actually works

Everything — a Spotify library, a history export, a hand-filled survey —
collapses into the same **22-dimensional taste vector**. That's why one
dashboard serves every source, why recommendations are a nearest-neighbour
search, and why comparing two people is a single cosine similarity.

Each analysis module has **two rails**: a classical implementation that always
works with no model downloads, and an optional model rail. Every response says
which one ran, so a result is never ambiguous.

| module | classical rail (default) | model rail (opt-in) |
|---|---|---|
| **Text** | Weighted emotion lexicon → emotions, sentiment, topics | `all-MiniLM-L6-v2` embeddings |
| **Vision** | k-means over pixels → palette, mood, style | CLIP ViT-B/32 zero-shot |
| **Audio** | `librosa` → tempo, energy, brightness | YAMNet-class tagging |
| **Taste** | Genre priors → feature profile → vector → archetype | — |

### The genre problem

Two hard problems sit under all of this.

**Spotify's vocabulary is enormous** — thousands of micro-genres like `nu gaze`,
`german post-minimalism`, `escape room`. MusicDNA resolves them by
longest-needle match with per-rule confidence across ~150 rules, so `jazz rap`
becomes hip-hop rather than jazz and `baroque pop` doesn't land in classical.

**Spotify has since stopped providing genres entirely** to apps without
extended quota — the fields are simply absent, and the batch artist endpoint
returns 403. So genres are resolved independently, keyed on artist name, in
layers, with every answer cached forever:

| layer | speed | notes |
|---|---|---|
| Local cache | instant | one lookup per artist, ever |
| Curated seed data | instant | the 118 artists shipped with the app |
| **Last.fm** | fast | optional free key; also gives listener counts |
| **MusicBrainz** | ~1 req/sec | keyless fallback, bounded per import |

> Spotify also withdrew `/audio-features`, `/recommendations` and
> `/related-artists` from apps registered after November 2024. Energy and
> valence are derived from weighted genre priors instead — nothing here rests
> on a route that has already been taken away.

<br>

---

## Architecture

```
┌──────────────────────────── BROWSER ─────────────────────────────┐
│  Next.js 15 · React 19 · TypeScript strict · Tailwind            │
│  ┌───────────┐ ┌────────────┐ ┌──────────┐ ┌─────────────────┐   │
│  │ Landing   │ │ Auth       │ │ Galaxy   │ │ Dashboard · Lab │   │
│  │ WebGL     │ │ NextAuth   │ │ R3F+GLSL │ │ Import · Profile│   │
│  └───────────┘ └────────────┘ └──────────┘ └─────────────────┘   │
│         Graphics tier manager · low / medium / high              │
└───────────────┬──────────────────────────────┬───────────────────┘
                │ NextAuth JWT (httpOnly)      │ REST + bearer JWT
                ▼                              ▼
┌──────────────────────────┐   ┌──────────────────────────────────┐
│ Next.js server runtime   │   │ FastAPI (uvicorn)                │
│ · NextAuth handler       │   │ /api/v1  auth · users · profile  │
│ · Spotify OAuth routes   │   │          analyze · galaxy        │
│ · authenticated proxy    │   │          spotify                 │
└──────────────────────────┘   │ ┌──────────────────────────────┐ │
                               │ │ ML services (lazy singletons)│ │
                               │ │ cv · nlp · audio · vectors   │ │
                               │ └──────────────────────────────┘ │
                               └────────┬───────────────┬─────────┘
                                        ▼               ▼
                                ┌──────────────┐ ┌────────────────┐
                                │ SQLite (dev) │ │ FAISS / NumPy  │
                                │ Postgres(prod)│ │ vector index   │
                                └──────────────┘ └────────────────┘
```

- **Two processes in development.** No Docker, no Redis, no Postgres needed
  locally — this was built to run on 8 GB of RAM.
- **Provider-agnostic contract.** Every import emits an identical summary
  shape, so the UI never knows which source ran. Adding one is a new importer,
  not a new system.
- **The vector index is disposable.** It rebuilds from the database at boot, so
  ephemeral container disks can't silently break recommendations.
- **Pure aggregators.** Every importer is a pure function of its arguments,
  which is why they're tested against recorded API payloads.

<br>

---

## Run it locally

**Requirements:** Node 18+, Python 3.11+

```bash
git clone https://github.com/Yadu080/musicdna.git
cd musicdna
```

**Terminal 1 — backend**
```bash
cd backend
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt
cp .env.example .env
./.venv/bin/uvicorn main:app --reload --port 8000
```

**Terminal 2 — frontend**
```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open **http://localhost:3000** — or `http://127.0.0.1:3000`, both work.

The database seeds itself on first boot: 118 artists, 16 genre constellations,
similarity edges and the vector index. No migrations, no fixtures.

<details>
<summary><b>Optional: connect a real Spotify account</b></summary>

Everything except the Spotify connection works with no keys at all.

1. Create an app at [developer.spotify.com](https://developer.spotify.com/dashboard)
2. Add redirect URI `http://127.0.0.1:3000/api/spotify/callback`
3. Under **User Management**, add the Spotify email of anyone who should be
   able to connect (Spotify allows up to 25 for unreviewed apps)
4. Put the credentials in **both** environments:
   - `frontend/.env.local` → `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`
   - `backend/.env` → `MUSICDNA_SPOTIFY_CLIENT_ID`, `MUSICDNA_SPOTIFY_CLIENT_SECRET`
5. Restart both servers

Spotify only accepts the numeric loopback address for sign-in, so use
`127.0.0.1` rather than `localhost` when connecting. The app redirects that one
route for you.
</details>

<details>
<summary><b>Optional: a Last.fm key for sharper genres</b></summary>

Free and instant, no review: [last.fm/api/account/create](https://www.last.fm/api/account/create).
Set `MUSICDNA_LASTFM_API_KEY` in `backend/.env`. Without it the app falls back
to keyless MusicBrainz lookups — slower, and without listener counts, so the
obscurity reading is unavailable.
</details>

<br>

---

## Publishing to GitHub

<details open>
<summary><b>Step by step</b></summary>

**1 — Check nothing secret is staged.** `.gitignore` already excludes `.env`,
`.env.local`, the database and the vector index. Confirm:

```bash
git status --ignored --short | grep '^!!'
```

**2 — Commit.**

```bash
git add -A
git commit -m "Initial commit: MusicDNA"
```

**3 — Create the repo and push.** With the [GitHub CLI](https://cli.github.com):

```bash
gh repo create musicdna --public --source=. --remote=origin --push
```

Or manually — create an empty repo on github.com, then:

```bash
git remote add origin https://github.com/<you>/musicdna.git
git branch -M main
git push -u origin main
```

**4 — Make it look good on GitHub.** Add a description and topics
(`nextjs`, `fastapi`, `threejs`, `webgl`, `music`, `machine-learning`) in the
repo's About panel. The screenshots in this README render automatically.

</details>

<br>

---

## Deploying it

Free on every tier. Two services: the API on **Render**, the web app on
**Vercel**. Takes about ten minutes.

<details open>
<summary><b>1 — Deploy the API (one click)</b></summary>

This repo ships a `render.yaml` blueprint, so Render creates the web
service *and* the database for you.

1. Push the repo to GitHub (see above)
2. Go to [render.com](https://render.com) → **New → Blueprint**
3. Pick your repository — Render reads `render.yaml` and shows you the plan
4. It will ask for three values:

   | prompt | what to paste |
   |---|---|
   | `MUSICDNA_CORS_ORIGINS` | leave blank for now, you'll set it in step 3 |
   | `MUSICDNA_SPOTIFY_CLIENT_ID` | from developer.spotify.com (or blank) |
   | `MUSICDNA_SPOTIFY_CLIENT_SECRET` | from developer.spotify.com (or blank) |

5. Click **Apply** and wait for the build

Secrets like the JWT key are generated by Render automatically — you never
have to invent them. When it's live, check:

```
https://<your-service>.onrender.com/api/v1/health
```

It should return `{"status":"ok","ml":"off"}`. The database seeds itself on
first boot.

> Render's free Postgres expires after 30 days. To keep it permanently,
> create a free database at [neon.tech](https://neon.tech) instead and paste
> its connection string into `MUSICDNA_DATABASE_URL` — any
> `postgres://`, `postgresql://` or `postgresql+psycopg://` form works.

</details>

<details open>
<summary><b>2 — Deploy the web app</b></summary>

1. Go to [vercel.com](https://vercel.com) → **Add New → Project** → import the repo
2. Set **Root Directory** to `frontend` (this is the only setting that matters)
3. Add these environment variables:

```
AUTH_SECRET=<run: openssl rand -base64 48>
AUTH_URL=https://your-app.vercel.app
NEXT_PUBLIC_APP_URL=https://your-app.vercel.app
BACKEND_URL=https://your-service.onrender.com
INTERNAL_API_KEY=<copy from Render → musicdna-api → Environment>
SPOTIFY_CLIENT_ID=<same as Render>
SPOTIFY_CLIENT_SECRET=<same as Render>
SPOTIFY_REDIRECT_URI=https://your-app.vercel.app/api/spotify/callback
```

4. Deploy

`INTERNAL_API_KEY` **must be identical** on both services — it's how the
web app proves itself to the API.

</details>

<details open>
<summary><b>3 — Connect the two</b></summary>

1. In Render → `musicdna-api` → **Environment**, set
   `MUSICDNA_CORS_ORIGINS` to your Vercel URL
   (e.g. `https://musicdna.vercel.app`) and save — it redeploys itself
2. In your [Spotify app dashboard](https://developer.spotify.com/dashboard),
   add the redirect URI
   `https://your-app.vercel.app/api/spotify/callback`
3. Still in the Spotify dashboard, under **User Management**, add the
   Spotify email of anyone who should be able to connect an account

Open your Vercel URL. Production is HTTPS on a real domain, so the local
`127.0.0.1` requirement disappears entirely.

</details>

<details>
<summary><b>If something goes wrong</b></summary>

| symptom | cause |
|---|---|
| Everything 500s on first load | Render free instances sleep after 15 min — the first request takes ~30s to wake it |
| CORS errors in the browser console | `MUSICDNA_CORS_ORIGINS` doesn't match your Vercel URL exactly (no trailing slash) |
| Signed in, but every API call 401s | `INTERNAL_API_KEY` differs between Render and Vercel |
| Recommendations are empty | Vector index rebuild didn't run — check the backend boot logs |
| Data disappears after a redeploy | Still on SQLite; set `MUSICDNA_DATABASE_URL` to a Postgres URL |
| Spotify rejects the redirect | The URI must match the dashboard byte for byte, including `https` |
| Sign-in fails right after deploy | `AUTH_URL` and `NEXT_PUBLIC_APP_URL` must be your real Vercel URL |

**Three things were designed for free hosting:** imports are page-capped to
fit a serverless request budget, the vector index rebuilds from the database
at boot because free disks are ephemeral, and the classical ML rail keeps the
backend inside a 512 MB instance.

</details>

## Testing

```bash
cd backend && ./.venv/bin/python -m pytest tests -q   # 118 tests
cd frontend && npx tsc --noEmit                        # strict typecheck
cd frontend && npm run build                           # production build
```

Covers the auth lifecycle and session revocation, the genre mapper against
Spotify's real vocabulary, both streaming-history export formats, every import
aggregator against recorded API payloads, token encryption at rest,
refresh-on-expiry, and graceful degradation when a provider returns nothing.

Screenshots in this README regenerate with `npm run screenshots`.

<br>

---

## Documentation

| document | contents |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Architecture, database schema, API design, auth flow, 3D scene structure |
| [`PRODUCT.md`](PRODUCT.md) | Product strategy, audience, voice, design principles |
| [`DESIGN.md`](DESIGN.md) | The visual system — OKLCH colour, typography, motion |

<br>

---

## Design

One committed idea: **an ember signal against a true void.** The background is
pure black because the product is a night sky, used in a dim room, and the
WebGL scenes need real darkness to exist. One warm crimson carries every
meaningful action; a gold "starlight" marks selection everywhere, including
inside the galaxy.

Colour is OKLCH throughout. Glass is rationed to exactly two surfaces in the
whole product rather than sprayed across every card. Motion is expo-out, never
bouncy — the landing page performs, the app gets out of the way.

<br>

<div align="center">

<img src="docs/screenshots/03-signup.png" alt="The sign-up panel — a single frosted-glass card floating over a dim starfield" width="70%">

<br><br>

Built by [**Yadu080**](https://github.com/Yadu080)

</div>
