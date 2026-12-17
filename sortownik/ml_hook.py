"""Hak pod lokalny model (LiteRT/ONNX) trenowany na PC z RTX 5070.

Na MVP zwraca None → używane są reguły HSV / kształt.
Później: wyeksportuj TFLite, ustaw ml.enabled: true i model_path.
"""

from __future__ import annotations

import logging
from typing import Any

from .vision import Features

log = logging.getLogger(__name__)


def try_ml_classify(feat: Features, cfg: dict[str, Any]) -> str | None:
    ml = cfg.get("ml") or {}
    if not ml.get("enabled"):
        return None
    path = ml.get("model_path")
    if not path:
        log.warning("ml.enabled=true, ale brak model_path")
        return None

    # Placeholder — podmień na interpreter LiteRT / onnxruntime
    # Przykład (Pseudo):
    #   interpreter = tflite.Interpreter(model_path=path)
    #   ... preprocess feat.roi_bgr ...
    #   return labels[argmax(scores)]
    raise NotImplementedError(
        "ML hook: wstaw LiteRT/ONNX tutaj. "
        "Dataset zbieraj z captures/; trenuj na RTX 5070; wrzuć .tflite na Pi."
    )
