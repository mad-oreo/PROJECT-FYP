"""JSON input/output for Component 3 (Section 6): ISO dates, rounding only here."""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date, time
from typing import Any, Optional

from components.component2.models import Message
from components.component2.serialize import plan_to_dict

from . import config as c3config
from .models import AdjustmentRecord, ControllerState, SessionLog, UpdateResult, WeeklyCheckIn


def _d(x: Optional[date]) -> Optional[str]:
    return None if x is None else x.isoformat()


def _r(x: Optional[float], nd: int = 3) -> Optional[float]:
    return None if x is None else round(x, nd)


def _msgs(ms: list[Message]) -> list[dict[str, str]]:
    return [{"code": m.code, "message": m.message} for m in ms]


def logs_from_list(items: list[dict[str, Any]]) -> list[SessionLog]:
    return [SessionLog(date=date.fromisoformat(x["date"]), planned_session_ref=x.get("planned_session_ref"),
                       status=x["status"], minutes=x.get("minutes"), rpe=x.get("rpe"), km=x.get("km"),
                       start_time=time.fromisoformat(x["start_time"]) if x.get("start_time") else None,
                       indoor=bool(x.get("indoor", False)), lat=x.get("lat"), lon=x.get("lon"),
                       weather=x.get("weather"))
            for x in items]


def _log_to_dict(x: SessionLog) -> dict[str, Any]:
    d = {"date": x.date.isoformat(), "planned_session_ref": x.planned_session_ref, "status": x.status,
         "minutes": _r(x.minutes, 2), "rpe": x.rpe, "km": _r(x.km, 3)}
    # Heat Engine fields only when set, so logs without them serialize exactly as before (brief 7.1)
    if x.start_time is not None:
        d["start_time"] = x.start_time.isoformat(timespec="minutes")
    if x.indoor:
        d["indoor"] = True
    if x.lat is not None and x.lon is not None:
        # E-1: only rounded coordinates are ever saved, whatever the caller passed
        d["lat"], d["lon"] = round(x.lat, c3config.COORD_DECIMALS), round(x.lon, c3config.COORD_DECIMALS)
    if x.weather is not None:
        d["weather"] = x.weather
    return d


def logs_to_list(logs: list[SessionLog]) -> list[dict[str, Any]]:
    return [_log_to_dict(x) for x in logs]


def checkins_from_list(items: list[dict[str, Any]]) -> list[WeeklyCheckIn]:
    return [WeeklyCheckIn(week_label=str(x["week_label"]), recovery_answers=tuple(int(q) for q in x["recovery_answers"]),
                          pain=bool(x.get("pain", False)), plan_version=int(x.get("plan_version", 1)))
            for x in items]


def checkins_to_list(items: list[WeeklyCheckIn]) -> list[dict[str, Any]]:
    return [{"week_label": c.week_label, "recovery_answers": list(c.recovery_answers), "pain": c.pain,
             "plan_version": c.plan_version} for c in items]


def record_to_dict(r: AdjustmentRecord) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in asdict(r).items():
        if isinstance(v, date):
            out[k] = v.isoformat()
        elif isinstance(v, float):
            out[k] = round(v, 4 if k in ("compliance", "error", "factor", "actual_acwr", "governor_factor",
                                         "next_pre_governor_acwr", "next_planned_acwr") else 1)
        else:
            out[k] = v
    out["notes"] = _msgs(r.notes)
    out["advisories"] = _msgs(r.advisories)
    return out


def state_to_dict(s: ControllerState) -> dict[str, Any]:
    return {
        "streak": s.streak, "last_u1_index": s.last_u1_index, "consecutive_pain": s.consecutive_pain,
        "processed_weeks": list(s.processed_weeks), "status": s.status, "plan_version": s.plan_version,
        "plan_created_on": _d(s.plan_created_on), "plan_reason": s.plan_reason, "plan_start": _d(s.plan_start),
        "last_processed_end": _d(s.last_processed_end), "baseline_load": round(s.baseline_load, 1),
        "m8_reset": _d(s.m8_reset),
        "history": [{"plan_version": e.plan_version, "week_label": e.week_label, "start_date": _d(e.start_date),
                     "end_date": _d(e.end_date), "actual_load": round(e.actual_load, 1),
                     "actual_minutes": round(e.actual_minutes, 1), "actual_km": round(e.actual_km, 2),
                     "planned_load": round(e.planned_load, 1), "planned_minutes": round(e.planned_minutes, 1),
                     "partial": e.partial} for e in s.history],
    }


def _version_to_dict(v: dict[str, Any]) -> dict[str, Any]:
    return {"version": v["version"], "created_on": _d(v["created_on"]), "superseded_on": _d(v["superseded_on"]),
            "reason": v["reason"], "plan_json": v["plan_json"]}


def result_to_dict(res: UpdateResult, extra: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    out = {
        "plan": plan_to_dict(res.plan),
        "records": [record_to_dict(r) for r in res.records],
        "state": state_to_dict(res.state),
        "plan_versions": [_version_to_dict(v) for v in res.plan_versions],
        "notes": _msgs(res.notes),
    }
    if extra:
        out.update(extra)
    return out


def result_to_json(res: UpdateResult, extra: Optional[dict[str, Any]] = None, indent: int = 2) -> str:
    return json.dumps(result_to_dict(res, extra), indent=indent, ensure_ascii=False)


def pretty_lines(records: list[AdjustmentRecord]) -> list[str]:
    """--pretty: one line per processed week (Section 6)."""
    lines = [f"{'Week':<8} {'Planned':>8} {'Actual':>8} {'Compl.':>7}  {'Rules':<22} {'Action':<12} Next-week load"]
    for r in records:
        c = "" if r.compliance is None else f"{r.compliance:.2f}"
        nxt = ("" if r.next_load_after is None else
               f"{(r.next_load_before or 0):.0f} -> {r.next_load_after:.0f}")
        lines.append(f"v{r.plan_version}:{r.week_label:<5} {r.planned_load:>8.0f} {r.actual_load:>8.0f} {c:>7}  "
                     f"{','.join(r.rules_fired):<22} {r.action:<12} {nxt}")
    return lines
