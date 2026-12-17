from __future__ import annotations

import argparse
import logging
import sys

from .camera import MockCamera
from .config import MODE_ALIASES, load_config
from .desk import DeskSession, run_desk_once
from .pipeline import SorterPipeline, wait_for_trigger


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Sortownik LEGO — Faza 1 biurko / później divert"
    )
    parser.add_argument("-c", "--config", default=None, help="Ścieżka do config.yaml")
    parser.add_argument(
        "--mode",
        choices=["shape", "color", "shape_groups", "color_only"],
        default=None,
        help="Nadpisz tryb klasyfikacji (divert / --once)",
    )
    parser.add_argument(
        "--desk",
        action="store_true",
        help="Faza 1: podgląd na żywo, kolor+kształt, BEZ serwa",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Jeden cykl (z --desk: kolor+kształt; inaczej wg mode)",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Wymuś MockCamera (+ dry-run serwa jeśli nie desk)",
    )
    parser.add_argument(
        "--scenario",
        default="red_rect",
        help="Scenariusz MockCamera: red_rect|blue_square|yellow_round|green_small",
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    cfg = load_config(args.config)
    if args.mode:
        cfg["mode"] = MODE_ALIASES[args.mode]
    if args.mock:
        cfg.setdefault("camera", {})["backend"] = "mock"
        cfg.setdefault("servo", {})["dry_run"] = True
    if args.desk:
        cfg["desk_mode"] = True
        cfg.setdefault("servo", {})["disabled"] = True

    # Domyślnie desk_mode z configu też uruchamia sesję biurkową (bez --desk)
    use_desk = bool(cfg.get("desk_mode", False)) or args.desk

    if use_desk and args.once:
        return 0 if run_desk_once(cfg, args.scenario if args.mock else None).get("ok") else 2

    if use_desk:
        session = DeskSession(cfg)
        if isinstance(session.camera, MockCamera):
            session.camera.scenario = args.scenario
        try:
            return session.run()
        finally:
            session.close()

    pipe = SorterPipeline(cfg)
    if isinstance(pipe.camera, MockCamera):
        pipe.camera.scenario = args.scenario

    try:
        if args.once:
            result = pipe.run_once()
            print(
                f"wynik: ok={result.get('ok')} label={result.get('label')} bin={result.get('bin')}"
            )
            return 0 if result.get("ok") else 2

        print(f"Sortownik divert | mode={cfg['mode']} | config={cfg.get('_config_path')}")
        print("Połóż klocek, Enter = klasyfikuj + serwo (q = wyjście).")
        while True:
            cmd = wait_for_trigger(cfg)
            if cmd == "quit":
                break
            pipe.run_once()
            print("Zrzut do rynny gdy serwo dojedzie. Następny…")
    finally:
        pipe.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
