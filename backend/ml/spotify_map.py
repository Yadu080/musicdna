"""Map Spotify's granular genre vocabulary onto MusicDNA's canonical space.

Spotify tags artists with thousands of micro-genres ("nu gaze", "escape
room", "alternative hip hop", "compositional ambient"). Every one of them
has to land somewhere in our 16 canonical genres, or the taste vector is
garbage.

Strategy: longest-needle-wins substring matching. "neo soul" (8 chars)
beats "soul" (4); "indie rock" beats "indie"; "jazz rap" beats "jazz".
Each rule carries a confidence so a generic fallback ("rock") contributes
less to the affinity weights than a precise hit ("shoegaze").
"""

from collections import defaultdict

from ml.taste import GENRES

# (needle, canonical_genre, confidence)
# Order is irrelevant — resolution is by needle length, then confidence.
RULES: list[tuple[str, str, float]] = [
    # --- shoegaze -----------------------------------------------------
    ("shoegaze", "shoegaze", 1.0),
    ("nu gaze", "shoegaze", 1.0),
    ("blackgaze", "shoegaze", 0.8),
    # --- dream pop ----------------------------------------------------
    ("dream pop", "dream pop", 1.0),
    ("hypnagogic pop", "dream pop", 0.9),
    ("chillwave", "dream pop", 0.85),
    ("ethereal wave", "dream pop", 0.85),
    ("slowcore", "dream pop", 0.75),
    # --- indie rock ---------------------------------------------------
    ("indie rock", "indie rock", 1.0),
    ("alternative rock", "indie rock", 0.95),
    ("garage rock", "indie rock", 0.95),
    ("psychedelic rock", "indie rock", 0.9),
    ("progressive rock", "indie rock", 0.85),
    ("post-rock", "indie rock", 0.9),
    ("post rock", "indie rock", 0.9),
    ("math rock", "indie rock", 0.9),
    ("noise rock", "indie rock", 0.85),
    ("art rock", "indie rock", 0.85),
    ("gothic rock", "indie rock", 0.8),
    ("classic rock", "indie rock", 0.7),
    ("britpop", "indie rock", 0.9),
    ("grunge", "indie rock", 0.9),
    ("jangle pop", "indie rock", 0.85),
    ("new wave", "indie rock", 0.8),
    ("rock", "indie rock", 0.6),
    ("indie", "indie rock", 0.6),
    ("alternative", "indie rock", 0.55),
    # --- electronic ---------------------------------------------------
    ("electronica", "electronic", 1.0),
    ("electronic", "electronic", 1.0),
    ("intelligent dance", "electronic", 0.95),
    ("idm", "electronic", 0.95),
    ("downtempo", "electronic", 0.9),
    ("trip hop", "electronic", 0.9),
    ("glitch", "electronic", 0.9),
    ("breakbeat", "electronic", 0.9),
    ("drum and bass", "electronic", 0.9),
    ("future garage", "electronic", 0.9),
    ("uk garage", "electronic", 0.85),
    ("synthwave", "electronic", 0.85),
    ("dubstep", "electronic", 0.85),
    ("leftfield", "electronic", 0.85),
    ("edm", "electronic", 0.8),
    ("electro", "electronic", 0.7),
    # --- techno -------------------------------------------------------
    ("techno", "techno", 1.0),
    ("acid techno", "techno", 1.0),
    ("minimal techno", "techno", 1.0),
    ("industrial", "techno", 0.7),
    ("minimal", "techno", 0.65),
    # --- house --------------------------------------------------------
    ("deep house", "house", 1.0),
    ("tech house", "house", 1.0),
    ("french house", "house", 1.0),
    ("progressive house", "house", 0.95),
    ("afro house", "house", 0.95),
    ("house", "house", 0.95),
    ("nu-disco", "house", 0.85),
    ("disco", "house", 0.8),
    # --- hip-hop ------------------------------------------------------
    ("alternative hip hop", "hip-hop", 1.0),
    ("conscious hip hop", "hip-hop", 1.0),
    ("hip hop", "hip-hop", 1.0),
    ("hip-hop", "hip-hop", 1.0),
    ("jazz rap", "hip-hop", 1.0),
    ("boom bap", "hip-hop", 0.95),
    ("cloud rap", "hip-hop", 0.95),
    ("rap", "hip-hop", 0.85),
    ("trap", "hip-hop", 0.85),
    ("drill", "hip-hop", 0.85),
    ("grime", "hip-hop", 0.8),
    # --- jazz ---------------------------------------------------------
    ("spiritual jazz", "jazz", 1.0),
    ("jazz fusion", "jazz", 1.0),
    ("soul jazz", "jazz", 1.0),
    ("free jazz", "jazz", 1.0),
    ("cool jazz", "jazz", 1.0),
    ("hard bop", "jazz", 1.0),
    ("jazz", "jazz", 1.0),
    ("bebop", "jazz", 0.95),
    ("bossa nova", "jazz", 0.85),
    ("big band", "jazz", 0.85),
    ("swing", "jazz", 0.8),
    # --- classical ----------------------------------------------------
    ("contemporary classical", "classical", 1.0),
    ("modern classical", "classical", 1.0),
    ("neoclassical", "classical", 0.95),
    ("classical", "classical", 1.0),
    ("baroque pop", "pop", 0.9),  # override: not classical
    ("baroque", "classical", 0.95),
    ("romantic era", "classical", 0.95),
    ("chamber music", "classical", 0.95),
    ("orchestra", "classical", 0.9),
    ("opera", "classical", 0.9),
    ("choral", "classical", 0.85),
    ("post-minimalism", "classical", 0.85),
    # --- metal --------------------------------------------------------
    ("progressive metal", "metal", 1.0),
    ("death metal", "metal", 1.0),
    ("black metal", "metal", 1.0),
    ("doom metal", "metal", 1.0),
    ("metalcore", "metal", 1.0),
    ("metal", "metal", 1.0),
    ("djent", "metal", 0.95),
    ("grindcore", "metal", 0.9),
    ("sludge", "metal", 0.9),
    ("stoner", "metal", 0.85),
    # --- folk ---------------------------------------------------------
    ("folk rock", "folk", 0.95),
    ("freak folk", "folk", 0.95),
    ("chamber folk", "folk", 0.95),
    ("folk", "folk", 1.0),
    ("singer-songwriter", "folk", 0.9),
    ("americana", "folk", 0.9),
    ("bluegrass", "folk", 0.9),
    ("country", "folk", 0.8),
    ("acoustic", "folk", 0.8),
    # --- r&b ----------------------------------------------------------
    ("alternative r&b", "r&b", 1.0),
    ("contemporary r&b", "r&b", 1.0),
    ("r&b", "r&b", 1.0),
    ("rnb", "r&b", 1.0),
    ("new jack swing", "r&b", 0.85),
    # --- soul ---------------------------------------------------------
    ("neo soul", "soul", 1.0),
    ("southern soul", "soul", 1.0),
    ("northern soul", "soul", 1.0),
    ("soul", "soul", 1.0),
    ("motown", "soul", 0.95),
    ("funk", "soul", 0.85),
    ("gospel", "soul", 0.8),
    # --- pop ----------------------------------------------------------
    ("art pop", "pop", 0.9),
    ("indie pop", "pop", 0.85),
    ("dance pop", "pop", 1.0),
    ("electropop", "pop", 0.95),
    ("synthpop", "pop", 0.95),
    ("synth pop", "pop", 0.95),
    ("hyperpop", "pop", 0.9),
    ("k-pop", "pop", 0.95),
    ("bedroom pop", "pop", 0.85),
    ("chamber pop", "pop", 0.85),
    ("pop", "pop", 0.8),
    # --- ambient ------------------------------------------------------
    ("dark ambient", "ambient", 1.0),
    ("compositional ambient", "ambient", 1.0),
    ("ambient", "ambient", 1.0),
    ("drone", "ambient", 0.9),
    ("new age", "ambient", 0.85),
    ("field recording", "ambient", 0.85),
    # --- punk ---------------------------------------------------------
    ("hardcore punk", "punk", 1.0),
    ("post-punk", "punk", 1.0),
    ("post punk", "punk", 1.0),
    ("pop punk", "punk", 0.95),
    ("punk", "punk", 1.0),
    ("emo", "punk", 0.8),
    ("screamo", "punk", 0.85),
    ("riot grrrl", "punk", 0.9),
    ("ska", "punk", 0.75),
]

# Precompute: longest needles first so the first match wins.
_SORTED_RULES = sorted(RULES, key=lambda r: (-len(r[0]), -r[2]))


def map_genre(spotify_genre: str) -> tuple[str, float] | None:
    """Resolve one Spotify genre string to (canonical_genre, confidence)."""
    g = spotify_genre.lower().strip()
    for needle, canonical, confidence in _SORTED_RULES:
        if needle in g:
            return canonical, confidence
    return None


def rank_weight(index: int, total: int) -> float:
    """Position decay across a ranked list. Rank 1 counts ~3x rank 50."""
    if total <= 1:
        return 1.0
    return 1.0 / (1.0 + 2.0 * (index / total))


def genre_affinities(
    artists: list[dict], range_weight: float = 1.0
) -> dict[str, float]:
    """Accumulate canonical-genre weight from a ranked list of Spotify
    artist objects. Each artist splits its rank weight across its own
    genres, so a 5-genre artist doesn't outvote a focused one."""
    weights: dict[str, float] = defaultdict(float)
    total = len(artists)
    for i, artist in enumerate(artists):
        raw_genres = artist.get("genres") or []
        mapped = [m for m in (map_genre(g) for g in raw_genres) if m is not None]
        if not mapped:
            continue
        share = rank_weight(i, total) * range_weight / len(mapped)
        for canonical, confidence in mapped:
            weights[canonical] += share * confidence
    return dict(weights)


def normalize(weights: dict[str, float]) -> dict[str, float]:
    total = sum(weights.values())
    if total <= 0:
        return {}
    return {
        g: round(w / total, 4)
        for g, w in sorted(weights.items(), key=lambda kv: -kv[1])
        if g in GENRES
    }


def merge(*weight_maps: dict[str, float]) -> dict[str, float]:
    merged: dict[str, float] = defaultdict(float)
    for wm in weight_maps:
        for genre, weight in wm.items():
            merged[genre] += weight
    return dict(merged)


def coverage(artists: list[dict]) -> float:
    """Share of artists whose genres we could map at all — an honesty
    metric surfaced in the import summary."""
    if not artists:
        return 0.0
    mapped = sum(
        1
        for a in artists
        if any(map_genre(g) for g in (a.get("genres") or []))
    )
    return round(mapped / len(artists), 3)
