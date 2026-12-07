"""One runner's saved state, the demo clock and the weekly loop.

What is saved is only what the runner entered: profile, prediction, Component 2 inputs,
session logs, weekly check-ins and the days the plan was resumed. Every plan shown is
recomputed: Component 2 regenerates the original plan from the saved inputs and Component 3
replays all logs from it (``components.component3.replay``), like the Component 3 CLI.

Demo clock: ``today`` starts on the plan's first day and moves to the day after a week
when that week is submitted, so a whole plan can be run in a few minutes.
"""
from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from components.component2 import PlanResult, generate_plan
from components.component2.models import LONG, Week
from components.component2.serialize import inputs_from_dict, inputs_to_dict
from components.component3.engine import _next_unprocessed
from components.component3.logs import session_ref, validate_log
from components.component3.models import DONE, PAUSED, SKIPPED, SessionLog, UpdateResult, WeeklyCheckIn
from components.component3.replay import replay
from components.component3.serialize import checkins_from_list, checkins_to_list, logs_from_list, logs_to_list
from components.component3.simulation import RpeCounter
from components.component3 import config as c3config
from components.heat.location import round_coord

from . import config
from .handoff import RunnerProfile

PRESETS = ("as_planned", "skip_one", "seventy_percent", "skip_all")
PRESET_NAMES = {"as_planned": "Every session as planned", "skip_one": "Skip one session (not the long run)",
                "seventy_percent": "Every session at 70% of the minutes", "skip_all": "Skip the whole week"}
CLOSE_WEEK_FIRST = "Send the Sunday check-in to close week {label} first."
PAUSED_NO_LOG = "The plan is paused: there is nothing to log until you resume."
SEVENTY = 0.7  # UI DEFAULT for the quick-fill button; mirrors Component 3's SC4_FRACTION scenario


def _rounded(x: Optional[float]) -> Optional[float]:
    """E-1: coordinates are saved rounded (1 decimal), whatever the caller set."""
    return None if x is None else round_coord(x)


@dataclass
class Runner:
    name: str
    profile: Optional[dict[str, Any]] = None
    marathon_min: Optional[float] = None
    plan_inputs: Optional[dict[str, Any]] = None  # Component 2 inputs (inputs_to_dict)
    logs: list[dict[str, Any]] = field(default_factory=list)
    checkins: list[dict[str, Any]] = field(default_factory=list)
    resumed_on: list[str] = field(default_factory=list)
    today: Optional[str] = None  # demo clock, ISO date
    # Heat Engine settings (brief 3.1). PDPA data minimisation: only the city name and
    # coordinates rounded to 1 decimal (E-1) are stored, never raw GPS.
    home_city: Optional[str] = None
    home_lat: Optional[float] = None
    home_lon: Optional[float] = None
    usual_run_time: Optional[str] = None  # "HH:MM"
    heat_baseline: Optional[dict[str, Any]] = None  # W6: {"key": plan version/start, "wbgt": float or None}

    # --- persistence ------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "profile": self.profile, "marathon_min": self.marathon_min,
                "plan_inputs": self.plan_inputs, "logs": self.logs, "checkins": self.checkins,
                "resumed_on": self.resumed_on, "today": self.today, "home_city": self.home_city,
                "home_lat": _rounded(self.home_lat), "home_lon": _rounded(self.home_lon),
                "usual_run_time": self.usual_run_time,
                "heat_baseline": self.heat_baseline}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Runner":
        return cls(**{k: d.get(k) for k in ("name", "profile", "marathon_min", "plan_inputs", "today", "home_city",
                                            "home_lat", "home_lon", "usual_run_time", "heat_baseline")},
                   logs=list(d.get("logs", [])), checkins=list(d.get("checkins", [])),
                   resumed_on=list(d.get("resumed_on", [])))

    def save(self, data_dir: Optional[Path] = None) -> Path:
        data_dir = data_dir or config.DATA_DIR
        data_dir.mkdir(parents=True, exist_ok=True)
        path = data_dir / f"{slug(self.name)}.json"
        path.write_text(json.dumps(self.to_dict(), indent=1) + "\n", encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: Path) -> "Runner":
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))

    # --- prediction and plan -----------------------------------------------------------

    @property
    def runner_profile(self) -> Optional[RunnerProfile]:
        return RunnerProfile.from_dict(self.profile) if self.profile else None

    def set_plan(self, plan: PlanResult) -> None:
        """Start a new plan: keep its inputs, clear logs, set the clock to its first day."""
        self.plan_inputs = inputs_to_dict(plan.inputs)
        self.logs, self.checkins, self.resumed_on = [], [], []
        self.today = plan.weeks[0].start_date.isoformat() if plan.weeks else None
        self.heat_baseline = None  # W6: recomputed for the new plan

    def original_plan(self) -> Optional[PlanResult]:
        if not self.plan_inputs:
            return None
        return _plan_from_inputs(json.dumps(self.plan_inputs, sort_keys=True))

    @property
    def today_date(self) -> date:
        return date.fromisoformat(self.today) if self.today else date.today()

    # --- the weekly loop ---------------------------------------------------------------

    def update(self) -> UpdateResult:
        """Component 3: replay every log from the original plan up to the demo clock."""
        plan = self.original_plan()
        if plan is None or plan.status != "OK":
            raise ValueError("No usable plan yet.")
        cfg = c3config.with_overrides(HEAT_ENABLED=True) if self.heat_on else c3config  # W13
        return replay(plan, logs_from_list(self.logs), checkins_from_list(self.checkins), self.today_date,
                      [date.fromisoformat(d) for d in self.resumed_on], cfg)

    @property
    def heat_on(self) -> bool:
        """Heat Engine active for this runner: a home location is set (brief 3.1)."""
        return self.home_lat is not None and self.home_lon is not None

    def _week_dicts(self, week: Week) -> list[dict[str, Any]]:
        lo, hi = week.start_date.isoformat(), week.end_date.isoformat()
        return [d for d in self.logs if lo <= d["date"] <= hi]

    def with_saved_details(self, week: Week, logs: list[SessionLog]) -> list[SessionLog]:
        """Merge by ref: a planned log that has no start time, treadmill flag or location keeps the
        ones saved by day for the same session (the week form does not ask for them)."""
        saved = {l.planned_session_ref: l for l in logs_from_list(self._week_dicts(week)) if l.planned_session_ref}
        out = []
        for log in logs:
            old = saved.get(log.planned_session_ref) if log.planned_session_ref else None
            if old is not None and log.status == DONE and log.start_time is None and not log.indoor:
                log = replace(log, start_time=old.start_time, indoor=old.indoor,
                              lat=log.lat if log.lat is not None else old.lat,
                              lon=log.lon if log.lon is not None else old.lon)
            out.append(log)
        return out

    def _close(self, res: UpdateResult, week: Week, week_logs: Optional[list[dict[str, Any]]],
               recovery_answers: tuple[int, int, int], pain: bool) -> UpdateResult:
        """Replace the week's logs with ``week_logs`` (None keeps them), add the check-in, move the
        clock to the day after the week and run Component 3. Rolls everything back on ValueError."""
        ci = WeeklyCheckIn(week.label, tuple(int(a) for a in recovery_answers), bool(pain),
                           plan_version=res.state.plan_version)
        old = (list(self.logs), list(self.checkins), self.today)
        if week_logs is not None:
            lo, hi = week.start_date.isoformat(), week.end_date.isoformat()
            self.logs = [d for d in self.logs if not lo <= d["date"] <= hi] + week_logs
        self.checkins += checkins_to_list([ci])
        self.today = (week.end_date + timedelta(days=1)).isoformat()
        try:
            return self.update()
        except ValueError:
            self.logs, self.checkins, self.today = old
            raise

    def submit_week(self, res: UpdateResult, week: Week, logs: list[SessionLog],
                    recovery_answers: tuple[int, int, int], pain: bool) -> UpdateResult:
        """Save one week's logs and check-in, move the clock to the day after the week and
        run Component 3. Raises ValueError on an invalid log (Section 3.3).

        The planned sessions are rewritten from ``logs`` (keeping the start time and treadmill flag
        saved by day, ``with_saved_details``); extra runs saved by day are kept, plus any in ``logs``."""
        for log in logs:
            validate_log(log, c3config)
            if not week.start_date <= log.date <= week.end_date:
                raise ValueError(f"Log date {log.date} is outside week {week.label}")
        extras = [d for d in self._week_dicts(week) if d.get("planned_session_ref") is None]
        return self._close(res, week, extras + logs_to_list(self.with_saved_details(week, logs)),
                           recovery_answers, pain)

    def close_week(self, res: UpdateResult, recovery_answers: tuple[int, int, int], pain: bool) -> UpdateResult:
        """Close the current week with its check-in, keeping the runs saved by day exactly as they
        are (an unlogged planned session counts as missed). Refused while the plan is paused."""
        week = current_week(res)
        if is_paused(res):
            raise ValueError(PAUSED_NO_LOG)
        if week is None:
            raise ValueError("No week left to close.")
        return self._close(res, week, None, recovery_answers, pain)

    def check_day_log(self, res: UpdateResult, log: SessionLog) -> None:
        """The checks of ``save_day_log`` without saving: ValueError on a bad log. The API calls it
        before fetching weather, so a bad request does no weather fetch."""
        week = current_week(res)
        if is_paused(res):
            raise ValueError(PAUSED_NO_LOG)
        if week is None:
            raise ValueError("No week left to log.")
        validate_log(log, c3config)
        if not week.start_date <= log.date <= min(week.end_date, self.today_date):
            raise ValueError(f"Log date {log.date} is outside week {week.label} or after today")

    def save_day_log(self, res: UpdateResult, log: SessionLog) -> UpdateResult:
        """Save one run of the current week (replacing the same session's earlier log) and
        run Component 3. The clock does not move. Raises ValueError on an invalid log."""
        self.check_day_log(res, log)
        old = list(self.logs)
        ref = log.planned_session_ref
        self.logs = [d for d in self.logs if ref is None or d.get("planned_session_ref") != ref]
        self.logs += logs_to_list([log])
        try:
            return self.update()
        except ValueError:
            self.logs = old
            raise

    def next_day(self, res: UpdateResult) -> UpdateResult:
        """Move the demo clock one day, never past the end of the current week."""
        w = current_week(res)
        new = self.today_date + timedelta(days=1)
        if w is not None and new > w.end_date:
            raise ValueError(CLOSE_WEEK_FIRST.format(label=w.label))
        old = self.today
        self.today = new.isoformat()
        try:
            return self.update()
        except ValueError:
            self.today = old
            raise

    def next_day_would_replan(self, res: UpdateResult) -> bool:
        """Dry run of ``next_day`` on a copy that is never saved: True if Component 3 would then start a
        new plan version (an R2 training break). The R2 condition itself stays in Component 3."""
        trial = copy.deepcopy(self)
        try:
            new = trial.next_day(res)
        except ValueError:
            return False
        return new.state.plan_version != res.state.plan_version

    def resume_now(self) -> UpdateResult:
        """R1 pause -> resume today (Component 3 re-plans, R2)."""
        if self.today not in self.resumed_on:
            self.resumed_on.append(self.today_date.isoformat())
        return self.update()


@lru_cache(maxsize=16)
def _plan_from_inputs(inputs_json: str) -> PlanResult:
    return generate_plan(inputs_from_dict(json.loads(inputs_json)))


def slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return s or "runner"


def list_runners(data_dir: Optional[Path] = None) -> list[Path]:
    data_dir = data_dir or config.DATA_DIR
    return sorted(data_dir.glob("*.json")) if data_dir.exists() else []


def current_week(res: UpdateResult) -> Optional[Week]:
    """The next week Component 3 has not processed (None after race week)."""
    return _next_unprocessed(res.plan, res.state)


def is_paused(res: UpdateResult) -> bool:
    return res.state.status == PAUSED


def preset_logs(week: Week, preset: str) -> list[SessionLog]:
    """Quick-fill a week (demo helper). RPE = the zone's load RPE rounded alternately down and
    up, as Component 3's simulation does (B-15)."""
    if preset not in PRESETS:
        raise ValueError(f"preset must be one of {PRESETS}")
    runs = sorted(week.runs, key=lambda s: s.date)
    skip_ref = None
    if preset == "skip_one":
        first = next((s for s in runs if s.slot != LONG), runs[0] if runs else None)
        skip_ref = session_ref(week, first) if first else None
    counter, out = RpeCounter(), []
    for s in runs:
        ref = session_ref(week, s)
        if preset == "skip_all" or ref == skip_ref:
            out.append(SessionLog(s.date, ref, SKIPPED))
            continue
        frac = SEVENTY if preset == "seventy_percent" else 1.0
        out.append(SessionLog(s.date, ref, DONE, minutes=round(s.minutes * frac, 1),
                              rpe=counter.next(s.main_zone, c3config), km=round(s.km * frac, 2)))
    return out
