from __future__ import annotations

from typing import Any

from .ml_hook import try_ml_classify
from .vision import Features


def classify_color(feat: Features, cfg: dict[str, Any]) -> str:
    c = cfg.get("vision", {}).get("color", {})
    sat_gray = float(c.get("sat_gray_max", 50))
    val_white = float(c.get("val_white_min", 200))
    val_black = float(c.get("val_black_max", 60))
    h, s, v = feat.hue, feat.sat, feat.val

    if s < sat_gray:
        if v > val_white:
            return "white"
        if v < val_black:
            return "black"
        return "gray"
    if h < 10 or h >= 170:
        return "red"
    if h < 25:
        return "orange"
    if h < 35:
        return "yellow"
    if h < 85:
        return "green"
    if h < 130:
        return "blue"
    return "other"


def classify_shape(feat: Features, cfg: dict[str, Any]) -> str:
    v = cfg.get("vision", {})
    small_area = float(v.get("small_area", 2500))
    square_max = float(v.get("square_aspect_max", 1.25))
    rect_min = float(v.get("rect_aspect_min", 1.45))
    round_min = float(v.get("round_circularity_min", 0.75))

    if feat.area < small_area:
        return "small"
    # Najpierw aspect (prostokąt), potem koło vs kwadrat (oba ~aspect 1)
    if feat.aspect >= rect_min:
        return "rectangle"
    if feat.circularity >= round_min and feat.aspect <= square_max:
        return "round"
    if feat.aspect <= square_max:
        return "square"
    return "other"


def classify(feat: Features, cfg: dict[str, Any]) -> str:
    """Główny klasyfikator — najpierw opcjonalny ML, potem reguły HSV/kształt."""
    ml = try_ml_classify(feat, cfg)
    if ml is not None:
        return ml
    mode = cfg.get("mode", "shape")
    if mode == "color":
        return classify_color(feat, cfg)
    return classify_shape(feat, cfg)
