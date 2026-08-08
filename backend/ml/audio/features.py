"""Audio analysis. librosa is the honest rail here — when it isn't
installed we say so rather than inventing numbers."""

import tempfile
from typing import Any


def librosa_available() -> bool:
    try:
        import librosa  # noqa: F401

        return True
    except ImportError:
        return False


def analyze_audio(data: bytes, filename: str) -> dict[str, Any]:
    if not librosa_available():
        return {
            "engine": "unavailable",
            "error": "librosa is not installed. Run: pip install -r requirements-ml.txt",
        }

    import librosa
    import numpy as np

    suffix = "." + (filename.rsplit(".", 1)[-1] if "." in filename else "wav")
    with tempfile.NamedTemporaryFile(suffix=suffix) as tmp:
        tmp.write(data)
        tmp.flush()
        # 60 s mono @ 22.05 kHz keeps peak RAM ~10 MB per request
        y, sr = librosa.load(tmp.name, sr=22050, mono=True, duration=60)

    tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
    rms = librosa.feature.rms(y=y)[0]
    centroid = librosa.feature.spectral_centroid(y=y, sr=sr)[0]
    rolloff = librosa.feature.spectral_rolloff(y=y, sr=sr)[0]
    zcr = librosa.feature.zero_crossing_rate(y)[0]
    onset = librosa.onset.onset_strength(y=y, sr=sr)

    loudness = float(np.mean(rms))
    energy = min(1.0, loudness * 12)
    brightness = float(np.mean(centroid)) / (sr / 2)
    danceability = min(1.0, float(np.std(onset)) / 3 + (0.5 if 90 <= tempo <= 130 else 0.2))

    return {
        "engine": "librosa",
        "tempo_bpm": round(float(tempo), 1),
        "beats_detected": int(len(beats)),
        "energy": round(energy, 3),
        "loudness": round(loudness, 4),
        "brightness": round(brightness, 3),
        "danceability": round(danceability, 3),
        "noisiness": round(float(np.mean(zcr)), 3),
        "rolloff_hz": round(float(np.mean(rolloff)), 1),
        "duration_analyzed_s": round(len(y) / sr, 1),
        # 12-d fingerprint: normalized summary stats, comparable across tracks
        "fingerprint": [
            round(float(v), 4)
            for v in [
                tempo / 220,
                energy,
                brightness,
                danceability,
                float(np.mean(zcr)),
                float(np.std(rms)) * 10,
                float(np.mean(onset)) / 5,
                float(np.std(onset)) / 5,
                float(np.percentile(rms, 90)) * 10,
                float(np.percentile(centroid, 90)) / (sr / 2),
                len(beats) / 200,
                loudness * 10,
            ]
        ],
    }
