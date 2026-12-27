<div align="center">

# MusicDNA

### Your taste, mapped.

Your music taste isn't a top-five list. It's a shape — and this turns it into
one you can actually fly through.

<br>

![Next.js](https://img.shields.io/badge/Next.js_16-000000?style=for-the-badge&logo=nextdotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white)
![Three.js](https://img.shields.io/badge/Three.js-000000?style=for-the-badge&logo=threedotjs&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Tailwind](https://img.shields.io/badge/Tailwind-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white)

**166 tests · strict TypeScript · deterministic, seeded ML · 60 fps on 8 GB of RAM, no GPU**

<br>

<img src="docs/screenshots/01-landing.png" alt="MusicDNA landing page: the headline 'Your taste, mapped.' in oversized white type over a near-black field scattered with faint coloured stars" width="100%">

</div>

<br>

---

## The short version

Most music recommenders optimise one number — did the user click it — and
report one family of metrics to match. That hides two failures that matter:

1. **Mis-calibration.** If you listen 70% ambient and 30% techno, a pure
   similarity ranker will happily hand you ten ambient artists. It is
   "accurate" and it has quietly deleted a third of your taste.
2. **Popularity bias.** Recommenders concentrate exposure on a small head of
   already-popular artists, and almost nobody measures it.

MusicDNA implements [Steck-style calibrated recommendation][steck] and ships a
**beyond-accuracy evaluation harness** that reports catalogue coverage, APLT,
ACLT, Gini and miscalibration next to precision and nDCG — then puts the
trade-off on a slider the user can actually move.

[steck]: https://dl.acm.org/doi/10.1145/3240323.3240372

<br>

---

## The gap this fills

A 2026 systematic literature review of audio-aware music recommendation found
that **none of the surveyed systems report catalogue coverage, APLT, ACLT or a
Gini index.** Popularity bias is widely discussed and rarely measured.

Separately, Spotify withdrew the `/audio-features` endpoint on **27 November
2024** for new and development-mode apps, with no official replacement. A large
amount of published music-IR work depends on those fields and is no longer
reproducible against the live API.

MusicDNA responds to both:

- Every recommendation run emits the full exposure panel, not just accuracy.
- Audio features are **derived from genre priors** rather than fetched, so the
  pipeline still runs end-to-end post-withdrawal. This is a real limitation and
  is stated as one — see [Honest limitations](#honest-limitations).
- A **minority-genre holdout** protocol was added to break the circularity of
  evaluating a genre-derived taste vector on genre-sampled holdouts.

**Reference reading**

| Source | Used for |
|---|---|
| [Audio-Aware Music Recommendation: A Systematic Literature Review](https://www.researchgate.net/publication/417929716_Audio-Aware_Music_Recommendation_A_Systematic_Literature_Review_on_Semantic_Consistency_and_Popularity_Bias) | The measurement gap |
| [Calibrated Recommendations (Steck, RecSys '18)](https://dl.acm.org/doi/10.1145/3240323.3240372) | The greedy calibration objective |
| [Calibrated Recommendations: Survey and Future Directions](https://dl.acm.org/doi/full/10.1145/3789266) | KL vs JS miscalibration |
| [A Survey on Popularity Bias in Recommender Systems](https://arxiv.org/pdf/2308.01118) | APLT / ACLT / Gini definitions |
| [Leveraging Artist Catalogs for Cold-Start Music Recommendation](https://dl.acm.org/doi/10.1145/3774935.3806178) | Catalogue-side cold start |

<br>

---

## Measured results

Seeded, reproducible, and regenerated with one command:

```bash
cd backend && python -m ml.benchmark
```

**Minority-genre holdout** — held-out artists are drawn from the *lowest*
affinity parts of each listener's taste, the regions a similarity ranker
structurally cannot reach. 300 simulated listeners, 118-artist catalogue, k=10.

| Strategy | P@10 ↑ | nDCG ↑ | MRR ↑ | Calibration ↑ | Gini ↓ | Coverage ↑ | APLT ↑ |
|---|---|---|---|---|---|---|---|
| Random | 0.055 | 0.083 | 0.143 | 0.257 | 0.105 | 1.000 | 0.813 |
| MostPopular | 0.023 | 0.032 | 0.071 | 0.229 | 0.892 | 0.161 | **0.000** |
| GenreKNN | 0.247 | 0.516 | 0.723 | 0.630 | 0.542 | 0.856 | 0.844 |
| Cosine (λ=0) | 0.326 | **0.706** | 0.769 | 0.579 | 0.404 | 0.966 | 0.801 |
| **Calibrated (λ=0.35)** | **0.328** | 0.682 | 0.817 | **0.704** | **0.378** | **1.000** | 0.800 |
| Calibrated + tail (λ=0.35, τ=0.1) | 0.326 | 0.681 | 0.816 | 0.705 | 0.441 | 0.958 | 0.829 |
| Calibrated + tail (λ=0.6, τ=0.2) | 0.323 | 0.663 | **0.823** | **0.710** | 0.447 | 0.958 | **0.841** |

**The headline finding is a nuanced one.** On this harder protocol calibration
**beats** pure cosine on precision *and* MRR while simultaneously improving
calibration by 12 points and reaching full catalogue coverage. It loses on
nDCG, because relevant items end up spread through the list rather than stacked
at the top. Both facts are reported; neither is hidden.

On the easier random holdout the trade is the conventional one — about 7.7%
precision for a ~47% miscalibration reduction. Full tables in
**[docs/BENCHMARK.md](docs/BENCHMARK.md)**.

`MostPopular` scoring **APLT 0.000** is the sanity check working: a
popularity baseline should give the long tail exactly zero exposure.

<br>

---

## It is reproducible on purpose

Non-determinism is the normal state of a recommender and it makes results
unciteable. Three concrete sources were closed:

| Problem | Fix |
|---|---|
| FAISS and `argsort` disagree on ties, and identical vectors are common in a genre-derived space | Scores quantised to 9 dp, then a **total order** with an id tie-break |
| Unseeded RNG across simulation, bootstrap and layout | Named streams derived by `blake2b` from one root seed |
| Float accumulation making `0.1 + 0.2 ≠ 0.3` change a ranking | All vector maths in float64, comparisons on quantised values |

Every response carries `engine_version` and a provenance fingerprint. Shuffling
the candidate list does not change the output — there is a test for it.

<br>

---

## What the interface actually shows

<table>
<tr><td width="50%" valign="top">

### The recommender is a control, not a black box

<img src="docs/screenshots/13-recommender.png" alt="The Tune the recommender panel: two sliders for calibration and discovery, readouts for calibrated percentage, mean cosine similarity and mean popularity, a stacked bar attributing each list slot, and a ranked artist list with a plain-English reason beside each one" width="100%">

Two sliders — **λ** (match my mix) and **τ** (away from the charts) — re-rank
server-side on every change. Every slot says *why* it is there: closest match,
balances your mix, or off the charts. The panel also names any genre you listen
to that failed to win a slot.

</td><td width="50%" valign="top">

### Every reading carries its own confidence

<img src="docs/screenshots/12-dashboard.png" alt="Dashboard showing the archetype Horizon Seeker at 28 percent match, a stacked probability bar across five archetypes, and a close-call notice explaining the top two are three points apart" width="100%">

The archetype is a **softmax over prototypes**, not a first-match `if` cascade,
so it reports a distribution and admits a near-tie instead of asserting a
winner. Obscurity and drift carry a sample size, a seeded bootstrap interval
and a confidence level — and when a reading cannot be computed, it says what
would fix it rather than rendering an em dash.

</td></tr>
</table>

<br>

---

## The landing page is a scroll film

Eight stages, one pinned viewport, one draw call. The whole sequence is a
`mix()` between precomputed vertex attributes in a GLSL shader, so nothing
per-star touches the CPU and scrolling costs **eight React re-renders in
total** rather than several hundred.

<table>
<tr>
<td width="33%"><img src="docs/screenshots/02-assembly.png" alt="Scroll stage two: the galaxy gathering out of darkness beneath the heading 'Every artist becomes a star'" width="100%"><br><sub><b>002</b> — the field assembles</sub></td>
<td width="33%"><img src="docs/screenshots/03-exploded-view.png" alt="Scroll stage four: genre constellations separated outward beneath the heading 'Pull it apart and it's an instrument'" width="100%"><br><sub><b>004</b> — exploded view</sub></td>
<td width="33%"><img src="docs/screenshots/05-driver.png" alt="Scroll stage six: a single bright star isolated in darkness with a thin leader line labelling the resolved artist" width="100%"><br><sub><b>006</b> — resolve one star</sub></td>
</tr>
</table>

<img src="docs/screenshots/04-annotation.png" alt="Scroll stage five: thin leader lines running from the galaxy out to right-aligned labels reading indie rock 17, dream pop 8, electronic 18, techno 7, hip-hop 12 and jazz 11" width="100%">

<sub><b>005</b> — annotations, with counts read from the live catalogue rather than written into the page.</sub>

Constellations separate along their own bearings the way an engineering drawing
separates assemblies, thin leader lines annotate them with **real genre counts
from the live catalogue**, and the camera dives into a single resolved artist.

<img src="docs/screenshots/07-configurator.png" alt="The configuration section: three preset cards named Mirror, Balanced and Expedition with their lambda and tau values, and a four-metric readout showing precision, calibration, first hit and long-tail share" width="100%">

The closing section lets a visitor pick an engine configuration and see its
**real measured numbers** — transcribed from the committed benchmark, not
invented for the page.

### Accessibility

`prefers-reduced-motion` is honoured by default and the fallback is **not a
truncated page**: all eight stages render as a stacked editorial layout with
the same copy and the same live data. A visitor whose OS has reduce-motion on
can still opt into the sequence with an explicit control, and the choice
persists.

<br>

---

## Design system

Obsidian ground, titanium type, exactly one chromatic accent that marks live
data and nothing decorative.

```css
--field:    oklch(0.115 0.004 210);  /* the void          */
--panel:    oklch(0.175 0.006 210);  /* machined slab     */
--ink:      oklch(0.930 0.004 210);  /* titanium, 16.60:1 */
--muted:    oklch(0.700 0.008 210);  /* steel,     7.65:1 */
--faint:    oklch(0.580 0.008 210);  /* graphite,  4.77:1 */
--edge:     oklch(0.500 0.008 210);  /* border,    3.41:1 */
--jade:     oklch(0.780 0.145 172);  /* the accent 10.84:1 */
```

Neutrals carry 0.004–0.008 chroma at hue 210 — far too little to read as blue,
enough to read as cool metal. Every pair was **solved numerically, not
estimated**; two failed a first pass and were corrected (annotation text needed
4.5:1 and measured 3.71; control borders needed 3:1 and measured 2.22).

On black, depth is light rather than shadow — a drop shadow is invisible
against the ground, so elevation is a lit top edge plus an ambient halo. The
background is three generated layers (key lights, film grain, a faint
engineering grid) with **no image file and no network request**; the grain is
load-bearing, because wide dark gradients band visibly on 8-bit displays and
noise dithers the rings away.

Full rationale in **[DESIGN.md](DESIGN.md)**.

<br>

---

## Honest limitations

Stated plainly, because a project that hides these is not a research artifact.

- **Audio features are derived from genre priors, not measured from audio.**
  Spotify withdrew `/audio-features`; nothing in this repo analyses waveforms
  to produce the six acoustic dimensions. They are a genre-conditioned
  estimate.
- **The benchmark cohort is simulated.** 300 Dirichlet-sampled listeners show
  how strategies compare *to each other*. They are not evidence of the accuracy
  a real user should expect.
- **The real-listener cohort is tiny.** It is reported and explicitly labelled
  "indicative only" — below ~10 listeners the exposure metrics are dominated by
  cohort size, which is why every strategy shows an identical Gini there.
- **The catalogue is 118 seed artists** plus whatever imports add. Coverage and
  Gini on a catalogue this small are not comparable to published figures on
  Last.fm-1K or MSD.
- **No offline/online gap is measured.** There is no A/B test and no live user
  feedback loop.

<br>

---

## Getting your music in

<img src="docs/screenshots/10-import.png" alt="The import page showing two side-by-side options — connect Spotify instantly, or upload your Spotify data export with four numbered steps" width="100%">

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

## How the engine works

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

### Calibrated re-ranking

Recommendations are not a sorted cosine list. The engine builds the list one
slot at a time, and at each step picks the candidate maximising

```
(1 − λ) · mean_relevance(L)  −  λ · C_KL(p ‖ q(L))  +  τ · novelty(L)
```

where `p` is your genre distribution, `q(L)` is the distribution of the list so
far, and `C_KL` is Steck's α-smoothed KL divergence (α = 0.01, so a genre you
listen to that is missing from the list is penalised rather than being an
infinity).

- **λ** trades raw similarity for matching your actual genre mix.
- **τ** leans the list away from the most-played artists.

Both are live query parameters, both are on sliders in the dashboard, and the
response reports **why each slot was filled** — by comparing against the
highest-relevance candidate that was passed over and attributing the gap to
whichever term, calibration or novelty, actually won it.

> **Two bugs worth recording**, because both produced plausible-looking output.
>
> `MostPopular` originally ranked by the catalogue's `popularity` field, which
> made it a *content* baseline wearing a collaborative baseline's name and gave
> it a flattering APLT of 0.83. Ranking by observed training interactions
> dropped it to 0.000, which is the correct answer.
>
> The novelty term was initially long-tail *set membership*. In a catalogue
> where nearly every candidate is long-tail, that term is identical for every
> possible list and drops out of the argmax — τ was mathematically inert and
> mean popularity never moved off 0.666 at any setting. It is now a continuous
> `1 − mean(popularity)`.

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

<br>

---

## Run it locally

**Requirements:** **Node 20.9+** (Next 16 refuses to start on 18), Python 3.11+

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
cd backend && ./.venv/bin/python -m pytest tests -q   # 166 tests
cd frontend && npx tsc --noEmit                        # strict typecheck
cd frontend && npm run build                           # production build
```

Covers the auth lifecycle and session revocation, the genre mapper against
Spotify's real vocabulary, both streaming-history export formats, every import
aggregator against recorded API payloads, token encryption at rest,
refresh-on-expiry, and graceful degradation when a provider returns nothing.

The 65 tests added with the v2 engine cover the parts that are easy to get
quietly wrong:

- **Determinism** — seeds stable across runs, named streams independent, ties
  broken alphabetically, and ranking unchanged when the candidate list is
  shuffled.
- **Metric correctness against hand-computed values**, not against the
  implementation's own output. nDCG@3 is asserted equal to
  `(1/log₂3 + 1/log₂4) / (1 + 1/log₂3)`; Jensen–Shannon is 0 for identical
  distributions and 1 for disjoint ones; Gini is 0 for even exposure and 0.75
  for a four-item monopoly.
- **Recommender behaviour** — raising λ measurably raises calibration, raising
  τ measurably lowers mean popularity.
- **Catalogue ingestion is idempotent** — re-importing the same artists adds
  nothing and does not downgrade popularity.

> **A note on running the backend tests.** Use the venv's interpreter
> explicitly. A system or Anaconda Python will import a different
> `pydantic-settings` and fail at collection with
> `cannot import name 'NoDecode'`.

Screenshots in this README regenerate with `npm run screenshots`, which drives
headless Chrome and seeks each scroll stage by name rather than by a scroll
offset.

<br>

---

## The rest of the product

<table>
<tr>
<td width="50%"><img src="docs/screenshots/15-galaxy.png" alt="The full galaxy view: coloured artist stars scattered in 3D space with genre constellation labels such as hip-hop, electronic, metal and r&b" width="100%"><br><sub><b>The galaxy</b> — drag to orbit, scroll to zoom, click a star.</sub></td>
<td width="50%"><img src="docs/screenshots/11-dna-report.png" alt="The DNA report produced after an import, showing the computed archetype, genre breakdown and listening statistics" width="100%"><br><sub><b>The report</b> — generated the moment an import lands.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/14-lab.png" alt="The lab page with a lyrics textarea and an emotion analysis readout showing bars for distinct emotions" width="100%"><br><sub><b>The lab</b> — paste lyrics, read the emotional weather.</sub></td>
<td width="50%"><img src="docs/screenshots/10-import.png" alt="The import page offering a Spotify connection and a data-export upload path side by side" width="100%"><br><sub><b>Import</b> — connect, or upload the export when the API will not cooperate.</sub></td>
</tr>
</table>

<br>

---

## Documentation

| document | contents |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Architecture, database schema, API design, auth flow, 3D scene structure |
| [`PRODUCT.md`](PRODUCT.md) | Product strategy, audience, voice, design principles |
| [`DESIGN.md`](DESIGN.md) | The visual system — OKLCH colour, typography, motion |
| [`docs/BENCHMARK.md`](docs/BENCHMARK.md) | Full evaluation tables, all three cohorts and both holdout protocols |

<br>

---

## Design

One committed idea: **a machined instrument lit dramatically in darkness.**
The background is near-black because the product is a night sky, used in a dim
room, and the WebGL scenes need real darkness to exist. A single jade accent
marks live data and nothing decorative — if it is coloured, it is a number
that came out of the engine.

Colour is OKLCH throughout and every contrast pair was verified numerically.
Glass is rationed to one surface type — panels over the live galaxy, where the
blur genuinely separates UI from a moving scene. Motion is expo-out, never
bouncy: the landing page performs, the app gets out of the way.

> An earlier light-first "Jade Laboratory" palette was built, contrast-checked
> and then thrown away. It was legible and it was wrong — a bone-and-graphite
> paper surface turns an instrument that renders a galaxy into a report about
> one. The token *architecture* survived that swap untouched, which is the
> whole argument for naming tokens by role (`--field`, `--panel`, `--ink`)
> rather than by colour.

<br>

<div align="center">

<img src="docs/screenshots/06-signature.png" alt="Scroll stage seven: the taste vector drawn as twenty-two bars in a bordered panel, sixteen genre weights in jade and six acoustic features in grey" width="100%">

<br><br>

Built by [**Yadu080**](https://github.com/Yadu080)

</div>
