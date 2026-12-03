"""Record Open-Meteo responses as test/evaluation fixtures (Heat Engine brief, Section 8).

Run once from the project root:   python scripts/record_weather_fixtures.py [--end 2026-11-20]

Calls the real Open-Meteo Historical (archive) API and saves the raw responses, with location, dates and retrieval date, to
tests/fixtures/weather/. These files are committed; tests and the evaluation never call the
network. Re-running on another day gives different data, so do not re-run casually.

Why the archive API, not the forecast API with past_days: on 21 Nov 2026 the forecast API's
stored past for Kuala Lumpur started on 7 Sep 2026 (417 empty hours at the start of a 92-day
request), so it could not give the 92 days the brief asks for. The archive API returned all 92
days complete, and it is also the source the replay mode uses for demo-clock dates.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.heat import config as cfg  # noqa: E402
from components.heat.location import make_location  # noqa: E402
from components.heat.provider import http_get_json, request_params  # noqa: E402

# (file name, city label, lat, lon, days back). Locations rounded to 1 decimal (E-1).
FIXTURES = (
    ("kuala_lumpur_92d.json", "Kuala Lumpur, Malaysia", 3.1, 101.7, 92),
    ("cameron_highlands_30d.json", "Cameron Highlands, Malaysia", 4.5, 101.4, 30),  # cooler highland contrast
)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", default=(date.today() - timedelta(days=1)).isoformat(),
                    help="last day to record (default: yesterday, the last complete day)")
    args = ap.parse_args(argv)
    end = date.fromisoformat(args.end)
    cfg.FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    for name, city, lat, lon, n in FIXTURES:
        loc = make_location(city, lat, lon, cfg)
        start = end - timedelta(days=n - 1)
        params = request_params(loc, start, end, cfg)
        data = http_get_json(cfg.ARCHIVE_URL, params, cfg.HTTP_TIMEOUT_S)
        out = {"meta": {"city": city, "lat": loc.lat, "lon": loc.lon, "start_date": start.isoformat(),
                        "end_date": end.isoformat(), "retrieved_on": date.today().isoformat(),
                        "api": cfg.ARCHIVE_URL, "params": params, "attribution": cfg.ATTRIBUTION},
               "response": data}
        (cfg.FIXTURE_DIR / name).write_text(json.dumps(out, indent=0) + "\n", encoding="utf-8")
        nulls = sum(v is None for v in data["hourly"]["temperature_2m"])
        print(f"wrote {name} ({nulls} empty hours): {start} to {end}, {len(data['hourly']['time'])} hours")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
