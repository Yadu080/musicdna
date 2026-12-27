"""The reproducibility contract for every prediction MusicDNA makes.

Three guarantees, and every other module in `ml/` is written to keep them:

1. **Identical input produces identical output** — byte for byte, across
   processes, across machines, and crucially whether or not FAISS is
   installed. Float jitter is quantized away before anything is ordered,
   and every ordering has an explicit tie-break on a stable key.
2. **Every prediction is stamped** with the engine version that produced
   it, so a profile computed six months ago can be told apart from one
   computed now without guessing.
3. **All randomness flows through a named, seeded stream.** There is no
   bare `np.random` call anywhere in the engine. Two different callers
   asking for randomness get independent streams that are nonetheless
   identical on every run.

Why this file exists: the first version of the recommender ordered ties by
NumPy array insertion order, which meant the same taste vector returned a
different top-10 depending on the order artists happened to be written to
disk — and a *different* order again when FAISS was installed, because
`IndexFlatIP` and `argsort` disagree about equal scores. That is the exact
failure mode that makes a demo look broken and an evaluation unpublishable.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterable, Sequence
from typing import Any, TypeVar

import numpy as np

# Bump MINOR when scores change shape, PATCH when they change value.
# Stored predictions carry this, so a mismatch is detectable, not silent.
ENGINE_VERSION = "2.0.0"

# The one root seed. Everything else is derived from it by name, so adding
# a new random consumer never shifts the streams the existing ones get.
ROOT_SEED = 0x4D44_4E41  # "MDNA"

# Scores are compared at this precision. Anything finer is float noise from
# summation order and must never be allowed to decide a ranking.
SCORE_PLACES = 9

T = TypeVar("T")


def seed_for(name: str) -> int:
    """A stable 64-bit seed derived from a name and the root seed.

    Deterministic across processes and Python versions — `hash()` is not,
    because PYTHONHASHSEED randomises it, so blake2b does the work.
    """
    digest = hashlib.blake2b(
        name.encode("utf-8"), digest_size=8, key=ROOT_SEED.to_bytes(4, "big")
    ).digest()
    return int.from_bytes(digest, "big")


def rng(name: str) -> np.random.Generator:
    """A named, seeded generator. `rng("cohort")` is the same sequence on
    every run and every machine, and is independent of `rng("jitter")`."""
    return np.random.default_rng(seed_for(name))


def quantize(value: float, places: int = SCORE_PLACES) -> float:
    """Round a score to the comparison precision.

    `0.1 + 0.2 != 0.3` and dot products over reordered arrays differ in the
    last bits. Quantizing before sorting turns "almost equal" into "equal",
    which the tie-break then resolves the same way every time.
    """
    if not np.isfinite(value):
        return 0.0
    return round(float(value), places)


def rank(
    items: Iterable[T],
    score: Callable[[T], float],
    tiebreak: Callable[[T], str],
    *,
    descending: bool = True,
) -> list[T]:
    """Order by score, then break ties on a stable string key.

    This is the only ordering primitive the engine uses. Passing an id (or
    any other value unique per item) as `tiebreak` makes the result total,
    so there is no dependence on input order at all.
    """
    sign = -1.0 if descending else 1.0
    return sorted(items, key=lambda it: (sign * quantize(score(it)), tiebreak(it)))


def fingerprint(payload: Any) -> str:
    """A short, stable content hash — for cache keys and provenance.

    `sort_keys` makes dict ordering irrelevant; `default=str` keeps it from
    throwing on dates and Paths, which only ever appear in provenance
    blocks where their string form is exactly what is wanted.
    """
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.blake2b(blob.encode("utf-8"), digest_size=8).hexdigest()


def provenance(inputs: Any, *, engine: str) -> dict[str, Any]:
    """The stamp attached to every prediction the API returns."""
    return {
        "engine": engine,
        "engine_version": ENGINE_VERSION,
        "input_fingerprint": fingerprint(inputs),
        "seed": ROOT_SEED,
    }


def l2_normalize(vec: Sequence[float] | np.ndarray) -> np.ndarray:
    """Unit-length in float64, so inner product is cosine similarity.

    Always float64: the store persists float32, and normalizing in float32
    loses enough precision that two mathematically identical vectors can
    land on different sides of a tie-break.
    """
    arr = np.asarray(vec, dtype=np.float64).ravel()
    norm = float(np.linalg.norm(arr))
    return arr / norm if norm > 0 else arr
