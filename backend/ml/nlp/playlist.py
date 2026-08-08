"""How someone names their playlists is a personality signal.

Shared by the manual /analyze/playlist endpoint and the Spotify import,
so both read a playlist library the same way.
"""

from collections import Counter
from typing import Any

from ml.nlp.emotion import analyze_text

_STOPWORDS = {
    "the", "and", "for", "with", "this", "that", "your", "mine", "from",
    "when", "what", "songs", "music", "playlist", "mix", "vol", "part",
}


def analyze_playlist_titles(titles: list[str]) -> dict[str, Any]:
    clean = [t.strip() for t in titles if t and t.strip()]
    if not clean:
        return {
            "engine": "classical:lexicon",
            "count": 0,
            "naming_style": "no playlists to read",
            "emotions": {},
            "dominant_emotion": None,
            "topics": [],
            "recurring_words": [],
        }

    text_result = analyze_text(". ".join(clean))
    text_result.pop("embedding", None)

    n = len(clean)
    lengths = [len(t) for t in clean]
    lowercase = sum(1 for t in clean if t == t.lower() and any(c.isalpha() for c in t))
    emoji = sum(1 for t in clean if any(ord(c) > 0x1F000 for c in t))
    one_word = sum(1 for t in clean if len(t.split()) == 1)

    if emoji / n > 0.3:
        naming_style = "emoji maximalist"
    elif lowercase / n > 0.6:
        naming_style = "lowercase intimacy"
    elif sum(lengths) / n > 25:
        naming_style = "long-form storyteller"
    elif one_word / n > 0.6:
        naming_style = "one-word minimalist"
    else:
        naming_style = "classic curator"

    words = Counter(
        w.lower().strip(".,!?()[]")
        for t in clean
        for w in t.split()
        if len(w) > 3 and w.lower() not in _STOPWORDS
    )

    return {
        "engine": text_result["engine"],
        "count": n,
        "naming_style": naming_style,
        "emotions": text_result["emotions"],
        "dominant_emotion": text_result["dominant_emotion"],
        "topics": text_result["topics"],
        "recurring_words": [w for w, _ in words.most_common(6)],
        "avg_title_length": round(sum(lengths) / n, 1),
    }
