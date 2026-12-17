from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2

from .camera import Camera, open_camera
from .classify import classify
from .config import ROOT, resolve_bin
from .servo import ChuteServo, open_servo
from .vision import annotate, detect_part

log = logging.getLogger(__name__)


class SorterPipeline:
    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg
        self.desk_mode = bool(cfg.get("desk_mode", False))
        self.camera: Camera = open_camera(cfg)
        # Faza 1 / desk: bez divertu — nie otwieraj GPIO serwa
        self.servo: ChuteServo | None
        if self.desk_mode or bool((cfg.get("servo") or {}).get("disabled", False)):
            self.servo = None
            log.info("Tryb bez serwa (desk_mode / servo.disabled)")
        else:
            self.servo = open_servo(cfg)
        cap = cfg.get("capture", {})
        self.save = bool(cap.get("save", True))
        self.cap_dir = Path(cap.get("dir", "captures"))
        if not self.cap_dir.is_absolute():
            self.cap_dir = ROOT / self.cap_dir
        if self.save:
            self.cap_dir.mkdir(parents=True, exist_ok=True)

    def close(self) -> None:
        if self.servo is not None:
            try:
                self.servo.park()
            except Exception:
                pass
            self.servo.close()
        self.camera.close()

    def run_once(self) -> dict[str, Any]:
        frame = self.camera.capture()
        feat = detect_part(frame, self.cfg)
        if feat is None:
            log.info("Brak klocka w kadrze")
            annotated = annotate(frame, None, None)
            return {"ok": False, "reason": "no_brick", "frame": annotated}

        label = classify(feat, self.cfg)
        bin_key, _ = resolve_bin(self.cfg, label)
        log.info(
            "Wykryto label=%s → bin=%s (mode=%s, area=%.0f aspect=%.2f circ=%.2f HSV=%.0f/%.0f/%.0f)",
            label,
            bin_key,
            self.cfg.get("mode"),
            feat.area,
            feat.aspect,
            feat.circularity,
            feat.hue,
            feat.sat,
            feat.val,
        )

        if self.servo is not None:
            self.servo.go_bin(bin_key)
        else:
            log.info("Pominięto serwo (desk) — tylko rozpoznanie")

        annotated = annotate(frame, feat, f"{label}->{bin_key}")
        saved = None
        if self.save:
            ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
            saved = self.cap_dir / f"{ts}_{label}.jpg"
            cv2.imwrite(str(saved), annotated)
            log.info("Zapisano %s", saved)

        return {
            "ok": True,
            "label": label,
            "bin": bin_key,
            "features": feat,
            "frame": annotated,
            "saved": str(saved) if saved else None,
            "servo": self.servo is not None,
        }


def wait_for_trigger(cfg: dict[str, Any], prompt: str = "[Enter]=sortuj, q+Enter=wyjście: ") -> str:
    """Klawiatura zawsze; opcjonalnie GPIO button (active-low do GND)."""
    gpio = cfg.get("gpio", {})
    if gpio.get("button_enabled"):
        try:
            from gpiozero import Button

            pin = int(gpio.get("button_pin", 17))
            btn = Button(pin, pull_up=True, bounce_time=0.05)
            log.info("Czekam na przycisk BCM %s lub Enter…", pin)
            while True:
                if btn.is_pressed:
                    time.sleep(0.05)
                    return "go"
                # Non-blocking stdin jest trudny w prostym CLI — Enter nadal działa
                # przez osobny wątek pomijamy; użytkownik może wyłączyć button i użyć Enter
                import select
                import sys

                if select.select([sys.stdin], [], [], 0.05)[0]:
                    line = sys.stdin.readline()
                    if not line or line.strip().lower() in {"q", "quit", "exit"}:
                        return "quit"
                    return "go"
        except Exception as e:
            log.warning("Przycisk GPIO niedostępny (%s) — tylko klawiatura", e)

    line = input(prompt)
    if line.strip().lower() in {"q", "quit", "exit"}:
        return "quit"
    return "go"
