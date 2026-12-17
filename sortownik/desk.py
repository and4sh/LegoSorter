"""Faza 1 — biurko: podgląd na żywo, kolor + kształt, bez serwa."""

from __future__ import annotations

import logging
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from .camera import Camera, MockCamera, open_camera
from .classify import classify_color, classify_shape
from .config import ROOT
from .vision import Features, annotate, detect_part

log = logging.getLogger(__name__)


class DeskSession:
    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg
        desk = cfg.get("desk") or {}
        self.preview = bool(desk.get("preview", True))
        self.auto = bool(desk.get("auto_stable", True))
        self.stable_frames = int(desk.get("stable_frames", 8))
        self.stable_area_tol = float(desk.get("stable_area_tol", 0.08))
        self.cooldown_s = float(desk.get("cooldown_s", 1.2))
        self.show_both = bool(desk.get("show_both", True))

        cap = cfg.get("capture", {})
        self.save = bool(cap.get("save", True))
        self.cap_dir = Path(cap.get("dir", "captures"))
        if not self.cap_dir.is_absolute():
            self.cap_dir = ROOT / self.cap_dir
        if self.save:
            self.cap_dir.mkdir(parents=True, exist_ok=True)

        self.camera: Camera = open_camera(cfg)
        self._areas: deque[float] = deque(maxlen=max(3, self.stable_frames))
        self._last_snap = 0.0
        self._window = "Sortownik — biurko (q=wyjście, spacja=zapisz)"
        self._gui_ok = True

    def close(self) -> None:
        try:
            if self._gui_ok:
                cv2.destroyAllWindows()
        except Exception:
            pass
        self.camera.close()

    def _labels(self, feat: Features | None) -> tuple[str | None, str | None]:
        if feat is None:
            return None, None
        return classify_color(feat, self.cfg), classify_shape(feat, self.cfg)

    def _overlay(self, frame: np.ndarray, feat: Features | None) -> np.ndarray:
        color_l, shape_l = self._labels(feat)
        if self.show_both and feat is not None:
            label = f"kolor={color_l}  ksztalt={shape_l}"
        elif feat is not None:
            # jeden tryb z config.mode
            mode = self.cfg.get("mode", "shape")
            label = color_l if mode == "color" else shape_l
        else:
            label = None
        out = annotate(frame, feat, label)
        hud = "DESK | spacja=snap  a=auto on/off  q=quit"
        if self.auto:
            hud += " | AUTO"
        cv2.putText(out, hud, (10, out.shape[0] - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (40, 40, 40), 1)
        if feat is not None:
            line2 = f"area={feat.area:.0f} aspect={feat.aspect:.2f} circ={feat.circularity:.2f} HSV={feat.hue:.0f}/{feat.sat:.0f}/{feat.val:.0f}"
            cv2.putText(out, line2, (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (20, 20, 20), 1)
        return out

    def _is_stable(self, feat: Features | None) -> bool:
        if feat is None:
            self._areas.clear()
            return False
        self._areas.append(feat.area)
        if len(self._areas) < self.stable_frames:
            return False
        arr = np.array(self._areas, dtype=float)
        mean = float(arr.mean())
        if mean < 1:
            return False
        return float(arr.std() / mean) <= self.stable_area_tol

    def _snap(self, frame: np.ndarray, feat: Features, color_l: str, shape_l: str) -> Path | None:
        annotated = self._overlay(frame, feat)
        if not self.save:
            log.info("SNAP kolor=%s ksztalt=%s (bez zapisu)", color_l, shape_l)
            return None
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        path = self.cap_dir / f"{ts}_c-{color_l}_s-{shape_l}.jpg"
        cv2.imwrite(str(path), annotated)
        log.info("Zapisano %s  (kolor=%s kształt=%s)", path.name, color_l, shape_l)
        print(f"→ {color_l} | {shape_l}  ({path.name})")
        return path

    def run(self) -> int:
        print("Faza 1 — biurko: połóż klocek na białym papierze pod kamerą.")
        print("Podgląd: okno OpenCV (jeśli jest DISPLAY) albo logi w terminalu.")
        print("Spacja = zapisz rozpoznanie · a = auto stabilność · q = wyjście")
        if isinstance(self.camera, MockCamera):
            print(f"(MockCamera scenario={self.camera.scenario})")

        try:
            while True:
                frame = self.camera.capture()
                feat = detect_part(frame, self.cfg)
                color_l, shape_l = self._labels(feat)
                annotated = self._overlay(frame, feat)

                # Terminal overlay (co klatka to za dużo — tylko gdy jest klocek)
                if feat is not None:
                    print(
                        f"\r  kolor={color_l:8s} kształt={shape_l:10s} area={feat.area:7.0f}   ",
                        end="",
                        flush=True,
                    )
                else:
                    print("\r  (brak klocka)                    ", end="", flush=True)

                key = -1
                if self.preview and self._gui_ok:
                    try:
                        cv2.imshow(self._window, annotated)
                        key = cv2.waitKey(1) & 0xFF
                    except cv2.error:
                        self._gui_ok = False
                        log.warning("Brak GUI OpenCV — tylko terminal (SSH bez X). Spacja przez Enter nie działa; użyj --once lub lokalny display.")

                # Auto-snap gdy stabilny
                now = time.time()
                if (
                    self.auto
                    and feat is not None
                    and color_l
                    and shape_l
                    and self._is_stable(feat)
                    and now - self._last_snap >= self.cooldown_s
                ):
                    print()
                    self._snap(frame, feat, color_l, shape_l)
                    self._last_snap = now
                    self._areas.clear()

                if key == ord("q") or key == 27:
                    print()
                    break
                if key == ord(" "):
                    print()
                    if feat is not None and color_l and shape_l:
                        self._snap(frame, feat, color_l, shape_l)
                        self._last_snap = now
                    else:
                        print("Brak klocka — nie zapisano")
                if key == ord("a"):
                    self.auto = not self.auto
                    print(f"\nauto_stable = {self.auto}")

                # Mock bez GUI: jedna „klatka” + krótki sleep; wyjdź po Ctrl+C
                if not self._gui_ok and isinstance(self.camera, MockCamera):
                    time.sleep(0.05)
        except KeyboardInterrupt:
            print("\nPrzerwano.")
        return 0


def run_desk_once(cfg: dict[str, Any], scenario: str | None = None) -> dict[str, Any]:
    """Jednorazowe rozpoznanie (kolor + kształt), bez serwa — do testów."""
    cam = open_camera(cfg)
    if scenario and isinstance(cam, MockCamera):
        cam.scenario = scenario
    try:
        frame = cam.capture()
        feat = detect_part(frame, cfg)
        if feat is None:
            return {"ok": False, "reason": "no_brick"}
        color_l = classify_color(feat, cfg)
        shape_l = classify_shape(feat, cfg)
        print(f"wynik: kolor={color_l} kształt={shape_l}")
        return {"ok": True, "color": color_l, "shape": shape_l, "features": feat}
    finally:
        cam.close()
