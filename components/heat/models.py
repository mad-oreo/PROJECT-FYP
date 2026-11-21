"""Heat Engine data model (brief Section 6). Times are local (Asia/Kuala_Lumpur), naive."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time
from typing import Any, Optional

from components.component2.models import Message

LIVE, REPLAY, FIXTURE = "live", "replay", "fixture"


@dataclass(frozen=True)
class Location:
    """A rounded location (E-1). Never holds raw GPS."""

    city: str
    lat: float
    lon: float


@dataclass
class HourlyWeather:
    """One Open-Meteo hour (brief 3.3). ``time`` is the local hour start used by W5."""

    time: datetime
    temp_c: float
    rh_pct: float
    dew_c: float
    wind_ms: float  # at 10 m
    ghi_wm2: float  # shortwave (global horizontal) radiation, mean of the preceding hour
    pressure_hpa: float
    wet_bulb_c: Optional[float] = None  # reference only
    wbgt_c: Optional[float] = None  # filled by wbgt.add_wbgt (W3)


@dataclass
class WeatherSeries:
    location: Location
    hours: list[HourlyWeather]
    source: str  # live | replay | fixture
    replayed_from: dict[str, str] = field(default_factory=dict)  # requested date -> real date (replay)

    def day(self, d: date) -> list[HourlyWeather]:
        return [h for h in self.hours if h.time.date() == d]


@dataclass
class WeatherSnapshot:
    """Weather attached to a logged outdoor run (W12)."""

    wbgt_mean: float
    level: int
    temp_c: float
    rh_pct: float
    source: str
    start_time: str  # HH:MM used for the window
    minutes: float
    city: str
    replayed_from: Optional[str] = None
    notes: list[str] = field(default_factory=list)  # e.g. WEATHER_TIME_ASSUMED

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HeatAdvice:
    """Advice for one planned outdoor session (brief Section 6)."""

    session_ref: str
    date: date
    planned_start: time
    location_city: str
    weather_source: Optional[str]
    wbgt_mean: Optional[float] = None
    wbgt_max: Optional[float] = None
    heat_level: Optional[int] = None
    heat_label: Optional[str] = None
    baseline_wbgt: Optional[float] = None
    pace_target_original: Optional[float] = None  # s/km of the session's main zone
    pace_target_adjusted: Optional[float] = None  # None in effort mode
    paces_adjusted: dict[str, float] = field(default_factory=dict)  # zone -> adjusted s/km (W7, every pace)
    effort_mode: bool = False
    rpe_range: Optional[tuple[int, int]] = None
    hr_range: Optional[tuple[Optional[int], Optional[int]]] = None
    best_start: Optional[time] = None
    best_wbgt_mean: Optional[float] = None
    best_level: Optional[int] = None
    swap_options: list[str] = field(default_factory=list)
    rules_fired: list[str] = field(default_factory=list)
    notes: list[Message] = field(default_factory=list)
    advisories: list[Message] = field(default_factory=list)
    replayed_from: Optional[str] = None
    user_message: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["date"] = self.date.isoformat()
        for k in ("planned_start", "best_start"):
            d[k] = getattr(self, k).isoformat(timespec="minutes") if getattr(self, k) else None
        d["notes"] = [{"code": m.code, "message": m.message} for m in self.notes]
        d["advisories"] = [{"code": m.code, "message": m.message} for m in self.advisories]
        return d


class WeatherUnavailable(Exception):
    """W2: no weather for this request (network failure, outside the data, no fixture)."""
