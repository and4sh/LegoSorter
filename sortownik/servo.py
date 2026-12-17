from __future__ import annotations

import logging
import time
from typing import Any, Protocol

log = logging.getLogger(__name__)


class ChuteServo(Protocol):
    def set_angle(self, angle: float) -> None:
        ...

    def go_bin(self, bin_key: int | str) -> None:
        ...

    def park(self) -> None:
        ...

    def close(self) -> None:
        ...


class MockServo:
    """Dry-run: loguje kąty, bez GPIO — do testów na PC."""

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg.get("servo", {})
        self.angles: dict[Any, float] = {
            _key(k): float(v) for k, v in self.cfg.get("bin_angles", {}).items()
        }
        self.park_angle = float(self.cfg.get("park_angle", 45))
        self.min_a = float(self.cfg.get("min_angle", 0))
        self.max_a = float(self.cfg.get("max_angle", 180))
        self.settle_s = float(self.cfg.get("settle_s", 0.35))
        self.current = self.park_angle
        log.info("MockServo gotowy (dry-run)")

    def set_angle(self, angle: float) -> None:
        angle = max(self.min_a, min(self.max_a, float(angle)))
        log.info("SERVO → %.1f° (było %.1f°)", angle, self.current)
        self.current = angle
        time.sleep(self.settle_s)

    def go_bin(self, bin_key: int | str) -> None:
        key = _key(bin_key)
        if key not in self.angles:
            log.warning("Brak kąta dla bin=%r — park", bin_key)
            self.park()
            return
        target = self.angles[key]
        # Serwa 180°: zawiń 270→135 jako placeholder jeśli poza zakresem
        if target > self.max_a:
            log.warning(
                "Kąt %.1f poza max_angle=%.1f — przytnij / skalibruj mechanikę",
                target,
                self.max_a,
            )
            target = self.max_a
        self.set_angle(target)

    def park(self) -> None:
        self.set_angle(self.park_angle)

    def close(self) -> None:
        log.info("MockServo close @ %.1f°", self.current)


class GpioZeroServo:
    """gpiozero AngularServo — na Raspberry Pi."""

    def __init__(self, cfg: dict[str, Any], pin: int):
        from gpiozero import AngularServo
        from gpiozero.pins.lgpio import LGPIOFactory
        from gpiozero import Device

        # Preferuj lgpio na Pi 5; fallback domyślny
        try:
            Device.pin_factory = LGPIOFactory()
        except Exception:
            pass

        scfg = cfg.get("servo", {})
        self.min_a = float(scfg.get("min_angle", 0))
        self.max_a = float(scfg.get("max_angle", 180))
        self.settle_s = float(scfg.get("settle_s", 0.35))
        self.park_angle = float(scfg.get("park_angle", 45))
        self.angles = {_key(k): float(v) for k, v in scfg.get("bin_angles", {}).items()}
        self.servo = AngularServo(
            pin,
            min_angle=self.min_a,
            max_angle=self.max_a,
            min_pulse_width=0.0005,
            max_pulse_width=0.0025,
        )
        log.info("GpioZeroServo na BCM %s", pin)
        self.park()

    def set_angle(self, angle: float) -> None:
        angle = max(self.min_a, min(self.max_a, float(angle)))
        self.servo.angle = angle
        time.sleep(self.settle_s)

    def go_bin(self, bin_key: int | str) -> None:
        key = _key(bin_key)
        if key not in self.angles:
            self.park()
            return
        target = self.angles[key]
        if target > self.max_a:
            target = self.max_a
        self.set_angle(target)

    def park(self) -> None:
        self.set_angle(self.park_angle)

    def close(self) -> None:
        try:
            self.servo.detach()
        except Exception:
            pass
        self.servo.close()


def open_servo(cfg: dict[str, Any]) -> ChuteServo:
    scfg = cfg.get("servo", {})
    dry = bool(scfg.get("dry_run", True))
    pin = int(cfg.get("gpio", {}).get("servo_pin", 18))
    if dry:
        return MockServo(cfg)
    try:
        return GpioZeroServo(cfg, pin)
    except Exception as e:
        log.error("GPIO servo niedostępne (%s) — MockServo", e)
        return MockServo(cfg)


def _key(k: Any) -> int | str:
    if isinstance(k, bool):
        return k
    if k == "reject" or k == "park":
        return str(k)
    try:
        return int(k)
    except (TypeError, ValueError):
        return str(k)
