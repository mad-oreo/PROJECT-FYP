"""W1: location resolver and E-1 rounding. No network here (geocoding is in provider.py)."""
from __future__ import annotations

from typing import Any, Optional

from . import config as default_config
from .models import Location


def round_coord(x: float, cfg: Any = default_config) -> float:
    """E-1: round to COORD_DECIMALS (1 decimal, ~11 km) before storing or sending."""
    return round(float(x), cfg.COORD_DECIMALS)


def make_location(city: str, lat: float, lon: float, cfg: Any = default_config) -> Location:
    return Location(city=city, lat=round_coord(lat, cfg), lon=round_coord(lon, cfg))


def resolve(home: Location, log_lat: Optional[float] = None, log_lon: Optional[float] = None,
            cfg: Any = default_config) -> Location:
    """W1: session/log location first, then home. Always rounded (E-1)."""
    if log_lat is not None and log_lon is not None:
        return make_location(home.city if (round_coord(log_lat, cfg), round_coord(log_lon, cfg))
                             == (home.lat, home.lon) else "workout location", log_lat, log_lon, cfg)
    return home
