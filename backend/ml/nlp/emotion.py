"""Text intelligence: emotion, sentiment, topics, persona signals.

Classical rail: lexicon scoring (NRC-style, compact curated lexicon).
Model rail: all-MiniLM-L6-v2 sentence embeddings via the registry, used
for semantic topic grouping when available.
"""

import math
import re
from collections import Counter
from typing import Any

from ml.registry import registry

# emotion -> weighted cue words (compact lexicon, lowercase stems)
_LEXICON: dict[str, dict[str, float]] = {
    "joy": {
        "love": 1, "light": .6, "dance": .9, "sun": .8, "gold": .6, "smile": 1,
        "alive": .9, "free": .8, "shine": .8, "sweet": .7, "heaven": .8,
        "laugh": 1, "happy": 1, "glow": .7, "summer": .7, "fly": .6, "warm": .6,
    },
    "melancholy": {
        "rain": .8, "grey": .7, "gone": .8, "miss": .9, "empty": .9, "cold": .7,
        "fade": .8, "alone": 1, "tears": 1, "goodbye": .9, "winter": .6,
        "ghost": .8, "memory": .7, "lost": .9, "blue": .6, "sorrow": 1, "ache": .9,
    },
    "rage": {
        "fire": .7, "burn": .8, "fight": .9, "scream": 1, "break": .7, "war": .9,
        "blood": .8, "hate": 1, "rage": 1, "storm": .6, "smash": .9, "enemy": .8,
    },
    "longing": {
        "want": .7, "need": .7, "wish": .9, "dream": .8, "far": .6, "home": .7,
        "stay": .6, "wait": .7, "someday": .9, "forever": .7, "yearn": 1,
        "return": .6, "distance": .8, "call": .5,
    },
    "fear": {
        "dark": .7, "shadow": .8, "afraid": 1, "run": .5, "hide": .8, "night": .5,
        "falling": .7, "danger": .9, "haunted": .9, "trembl": .9, "drown": .8,
    },
    "hope": {
        "rise": .8, "morning": .7, "believe": .9, "tomorrow": .8, "hold": .5,
        "faith": .9, "stars": .6, "begin": .7, "open": .5, "heal": .9, "grow": .7,
    },
    "desire": {
        "touch": .8, "skin": .8, "close": .6, "kiss": 1, "body": .7, "heat": .7,
        "slow": .5, "whisper": .7, "tonight": .7, "crave": 1,
    },
    "defiance": {
        "never": .6, "won't": .7, "rules": .7, "own": .5, "crown": .7, "loud": .7,
        "rebel": 1, "refuse": .9, "stand": .6, "unbreakable": 1, "throne": .7,
    },
}

_TOPIC_SEEDS = {
    "love & attachment": ["love", "heart", "kiss", "baby", "hold", "touch"],
    "night & city": ["night", "city", "lights", "street", "midnight", "neon"],
    "escape & motion": ["run", "drive", "road", "fly", "away", "leave"],
    "time & memory": ["remember", "young", "old", "yesterday", "memory", "time"],
    "self & becoming": ["i'm", "myself", "change", "become", "grow", "learn"],
    "nature & cosmos": ["moon", "stars", "ocean", "sky", "sun", "river"],
}

_word_re = re.compile(r"[a-z']+")


def _tokens(text: str) -> list[str]:
    return _word_re.findall(text.lower())


def analyze_text(text: str) -> dict[str, Any]:
    toks = _tokens(text)
    n = max(len(toks), 1)

    emotions: dict[str, float] = {}
    for emotion, cues in _LEXICON.items():
        score = 0.0
        for tok in toks:
            for cue, w in cues.items():
                if tok.startswith(cue):
                    score += w
                    break
        emotions[emotion] = score / math.sqrt(n)

    total = sum(emotions.values()) or 1.0
    emotions = {k: round(v / total, 3) for k, v in emotions.items()}
    ranked = sorted(emotions.items(), key=lambda kv: -kv[1])

    positive = emotions["joy"] + emotions["hope"] + emotions["desire"]
    negative = emotions["melancholy"] + emotions["rage"] + emotions["fear"]
    sentiment = round((positive - negative), 3)

    topic_scores = {
        topic: sum(toks.count(seed) for seed in seeds)
        for topic, seeds in _TOPIC_SEEDS.items()
    }
    topics = [t for t, s in sorted(topic_scores.items(), key=lambda kv: -kv[1]) if s > 0][:3]

    freq = Counter(t for t in toks if len(t) > 3)
    keywords = [w for w, _ in freq.most_common(8)]

    engine = "classical:lexicon"
    embedding = embed_text(text)
    if embedding is not None:
        engine = "minilm+lexicon"

    return {
        "engine": engine,
        "emotions": emotions,
        "dominant_emotion": ranked[0][0] if ranked else "neutral",
        "sentiment": sentiment,
        "topics": topics or ["abstract"],
        "keywords": keywords,
        "word_count": len(toks),
        "embedding": embedding,
    }


def embed_text(text: str) -> list[float] | None:
    """384-d MiniLM embedding when the model rail is on; None otherwise."""

    def _load():
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer("all-MiniLM-L6-v2", device="cpu")

    model = registry.get("minilm", _load, approx_mb=120)
    if model is None:
        return None
    vec = model.encode([text], normalize_embeddings=True)[0]
    return [round(float(x), 5) for x in vec]
