"""Lazy model registry with a hard memory guard.

Nothing imports torch/transformers at module scope anywhere in this
codebase. Models are loaded on first use, at most ONE heavyweight
(>300 MB) model stays resident, and MUSICDNA_ML=off short-circuits every
loader so the classical rails run instead.
"""

import logging
import threading
from collections import OrderedDict
from collections.abc import Callable
from typing import Any

from core.config import get_settings

logger = logging.getLogger(__name__)

_HEAVY_MB = 300


class ModelRegistry:
    def __init__(self) -> None:
        self._models: OrderedDict[str, tuple[Any, int]] = OrderedDict()
        self._lock = threading.Lock()

    def enabled(self) -> bool:
        return get_settings().ml.lower() in {"on", "1", "true"}

    def get(self, name: str, loader: Callable[[], Any], approx_mb: int) -> Any | None:
        """Return the model, loading it lazily. None when the model rail is
        disabled or the load fails (callers fall back to classical)."""
        if not self.enabled():
            return None
        with self._lock:
            if name in self._models:
                self._models.move_to_end(name)
                return self._models[name][0]
            if approx_mb > _HEAVY_MB:
                self._evict_heavy()
            try:
                model = loader()
            except Exception:  # missing package, download failure, OOM
                logger.exception("model %s failed to load; using classical rail", name)
                return None
            self._models[name] = (model, approx_mb)
            return model

    def _evict_heavy(self) -> None:
        for key in list(self._models):
            if self._models[key][1] > _HEAVY_MB:
                logger.info("evicting %s to stay under memory budget", key)
                del self._models[key]


registry = ModelRegistry()
