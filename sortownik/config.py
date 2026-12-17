from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config.yaml"

MODE_ALIASES = {
    "shape": "shape",
    "shape_groups": "shape",
    "color": "color",
    "color_only": "color",
}


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    cfg_path = Path(path) if path else DEFAULT_CONFIG
    with cfg_path.open(encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    raw_mode = str(cfg.get("mode", "shape")).lower()
    if raw_mode not in MODE_ALIASES:
        raise ValueError(f"Nieznany mode={raw_mode!r}; użyj shape|color")
    cfg["mode"] = MODE_ALIASES[raw_mode]
    cfg["_config_path"] = str(cfg_path)
    return cfg


def resolve_bin(cfg: dict[str, Any], label: str) -> tuple[str, int | str]:
    """Zwraca (klucz_kąta, etykieta) — klucz to int 0..3 lub 'reject'."""
    mode = cfg["mode"]
    mapping = cfg["bins"][mode]
    target = mapping.get(label, mapping.get("other", "reject"))
    return target, label
