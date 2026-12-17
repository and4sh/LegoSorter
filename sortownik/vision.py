from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np


@dataclass
class Features:
    contour: np.ndarray
    area: float
    aspect: float
    circularity: float
    hue: float
    sat: float
    val: float
    bbox: tuple[int, int, int, int]
    roi_bgr: np.ndarray


def detect_part(frame_bgr: np.ndarray, cfg: dict[str, Any]) -> Features | None:
    """Największy kontur na jasnym tle → cechy koloru i kształtu."""
    vcfg = cfg.get("vision", {})
    min_area = float(vcfg.get("min_contour_area", 500))
    thr = int(vcfg.get("bg_threshold", 200))

    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(gray, thr, 255, cv2.THRESH_BINARY_INV)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    largest = max(contours, key=cv2.contourArea)
    area = float(cv2.contourArea(largest))
    if area < min_area:
        return None

    x, y, w, h = cv2.boundingRect(largest)
    roi = frame_bgr[y : y + h, x : x + w].copy()
    local = largest - np.array([[x, y]])
    roi_mask = np.zeros(roi.shape[:2], dtype=np.uint8)
    cv2.drawContours(roi_mask, [local], -1, 255, -1)

    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    mean = cv2.mean(hsv, mask=roi_mask)
    hue, sat, val = float(mean[0]), float(mean[1]), float(mean[2])

    rect = cv2.minAreaRect(largest)
    (rw, rh) = rect[1]
    long_side, short_side = max(rw, rh), min(rw, rh)
    aspect = float(long_side / short_side) if short_side > 1e-3 else 0.0

    peri = cv2.arcLength(largest, True)
    circularity = float(4.0 * np.pi * area / (peri * peri)) if peri > 1e-3 else 0.0

    return Features(
        contour=largest,
        area=area,
        aspect=aspect,
        circularity=circularity,
        hue=hue,
        sat=sat,
        val=val,
        bbox=(x, y, w, h),
        roi_bgr=roi,
    )


def annotate(frame_bgr: np.ndarray, feat: Features | None, label: str | None) -> np.ndarray:
    out = frame_bgr.copy()
    if feat is None:
        cv2.putText(out, "brak klocka", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)
        return out
    cv2.drawContours(out, [feat.contour], -1, (0, 255, 0), 2)
    x, y, w, h = feat.bbox
    cv2.rectangle(out, (x, y), (x + w, y + h), (255, 128, 0), 1)
    text = label or "?"
    cv2.putText(
        out,
        f"{text} a={feat.aspect:.2f} c={feat.circularity:.2f}",
        (x, max(20, y - 8)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (0, 200, 0),
        2,
    )
    return out
