from __future__ import annotations

import logging
from typing import Protocol

import cv2
import numpy as np

log = logging.getLogger(__name__)


class Camera(Protocol):
    def capture(self) -> np.ndarray:
        """BGR uint8 HxWx3."""
        ...

    def close(self) -> None:
        ...


class MockCamera:
    """Syntetyczny klocek na białym tle — test bez kamery."""

    def __init__(self, width: int = 640, height: int = 480, scenario: str = "red_rect"):
        self.width = width
        self.height = height
        self.scenario = scenario

    def capture(self) -> np.ndarray:
        img = np.full((self.height, self.width, 3), 245, dtype=np.uint8)
        cx, cy = self.width // 2, self.height // 2
        if self.scenario == "red_rect":
            cv2.rectangle(img, (cx - 70, cy - 30), (cx + 70, cy + 30), (40, 40, 200), -1)
        elif self.scenario == "blue_square":
            cv2.rectangle(img, (cx - 40, cy - 40), (cx + 40, cy + 40), (200, 80, 40), -1)
        elif self.scenario == "yellow_round":
            cv2.circle(img, (cx, cy), 45, (40, 220, 220), -1)
        elif self.scenario == "green_small":
            cv2.rectangle(img, (cx - 15, cy - 12), (cx + 15, cy + 12), (40, 180, 40), -1)
        else:
            cv2.rectangle(img, (cx - 50, cy - 25), (cx + 50, cy + 25), (80, 80, 80), -1)
        return img

    def close(self) -> None:
        pass


class OpenCVCamera:
    def __init__(self, index: int = 0, width: int = 640, height: int = 480):
        self.cap = cv2.VideoCapture(index)
        if not self.cap.isOpened():
            raise RuntimeError(f"Nie otwarto kamery OpenCV index={index}")
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)

    def capture(self) -> np.ndarray:
        ok, frame = self.cap.read()
        if not ok or frame is None:
            raise RuntimeError("OpenCV: pustą klatkę")
        return frame

    def close(self) -> None:
        self.cap.release()


class Picamera2Camera:
    def __init__(self, width: int = 640, height: int = 480):
        try:
            from picamera2 import Picamera2
        except ImportError as e:
            raise RuntimeError(
                "Picamera2 niedostępne — zainstaluj python3-picamera2 na Pi "
                "albo ustaw camera.backend: opencv|mock"
            ) from e
        self.picam = Picamera2()
        config = self.picam.create_still_configuration(
            main={"size": (width, height), "format": "RGB888"}
        )
        self.picam.configure(config)
        self.picam.start()

    def capture(self) -> np.ndarray:
        rgb = self.picam.capture_array()
        # Picamera2 RGB888 → OpenCV BGR
        return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

    def close(self) -> None:
        self.picam.stop()


def open_camera(cfg: dict) -> Camera:
    cam_cfg = cfg.get("camera", {})
    backend = str(cam_cfg.get("backend", "auto")).lower()
    w = int(cam_cfg.get("width", 640))
    h = int(cam_cfg.get("height", 480))

    if backend == "mock":
        return MockCamera(w, h)
    if backend == "opencv":
        return OpenCVCamera(int(cam_cfg.get("opencv_index", 0)), w, h)
    if backend == "picamera2":
        return Picamera2Camera(w, h)

    # auto: Picamera2 → OpenCV → mock
    try:
        return Picamera2Camera(w, h)
    except Exception as e:
        log.info("Picamera2 niedostępne (%s), próbuję OpenCV…", e)
    try:
        return OpenCVCamera(int(cam_cfg.get("opencv_index", 0)), w, h)
    except Exception as e:
        log.warning("OpenCV kamera niedostępna (%s) — MockCamera", e)
        return MockCamera(w, h)
