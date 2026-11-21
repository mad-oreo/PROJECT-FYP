"""W4: heat level from WBGT (lower bound inclusive)."""
from __future__ import annotations

from typing import Any

from . import config as default_config


def heat_level(wbgt_c: float, cfg: Any = default_config) -> int:
    """W4: L1 < 21; L2 21-<25; L3 25-<28; L4 28-<31; L5 >= 31."""
    return 1 + sum(1 for b in cfg.LEVEL_BOUNDS if wbgt_c >= b)


def level_label(level: int, cfg: Any = default_config) -> str:
    return cfg.LEVEL_LABELS[level]
