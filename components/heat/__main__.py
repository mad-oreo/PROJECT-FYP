"""Heat Engine CLI (brief Section 2).

python -m components.heat --lat 3.1 --lon 101.7 --date 2027-01-10 [--fixture path] [--mode replay] --pretty

Prints hourly temperature, RH, wind, radiation, WBGT and heat level for one day at a rounded
location (E-1). Without --pretty, prints JSON.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Optional

from . import config
from .levels import heat_level, level_label
from .location import make_location
from .models import WeatherUnavailable
from .provider import FixtureProvider, make_provider
from .wbgt import add_wbgt


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m components.heat", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--date", required=True)
    ap.add_argument("--city", default="location")
    ap.add_argument("--fixture", help="a recorded fixture JSON (no network)")
    ap.add_argument("--mode", choices=config.WEATHER_MODES, default=config.WEATHER_MODE)
    ap.add_argument("--pretty", action="store_true")
    args = ap.parse_args(argv)
    d = date.fromisoformat(args.date)
    loc = make_location(args.city, args.lat, args.lon)
    provider = FixtureProvider([Path(args.fixture)]) if args.fixture else make_provider(args.mode)
    try:
        series = add_wbgt(provider.series(loc, d, d))
    except WeatherUnavailable as e:
        print(f"WEATHER_UNAVAILABLE: {e}", file=sys.stderr)
        return 2
    rows = [{"time": h.time.strftime("%H:%M"), "temp_c": h.temp_c, "rh_pct": h.rh_pct, "wind_ms_10m": h.wind_ms,
             "radiation_wm2": h.ghi_wm2, "wbgt_c": round(h.wbgt_c, 1), "level": heat_level(h.wbgt_c)}
            for h in series.hours]
    if not args.pretty:
        print(json.dumps({"location": loc.__dict__, "date": d.isoformat(), "source": series.source,
                          "replayed_from": series.replayed_from, "hours": rows}, indent=1))
        return 0
    src = series.source + (f" (replayed weather from {series.replayed_from[d.isoformat()]})"
                           if d.isoformat() in series.replayed_from else "")
    print(f"{loc.city} ({loc.lat}, {loc.lon}) on {d}, source: {src}")
    print(f"{'time':>5} {'temp':>6} {'RH':>5} {'wind':>5} {'rad':>5} {'WBGT':>5}  level")
    for r in rows:
        print(f"{r['time']:>5} {r['temp_c']:6.1f} {r['rh_pct']:5.0f} {r['wind_ms_10m']:5.1f} {r['radiation_wm2']:5.0f} "
              f"{r['wbgt_c']:5.1f}  L{r['level']} {level_label(r['level'])}")
    print(config.ATTRIBUTION)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
