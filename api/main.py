"""PACU API (Mobile phase 1): routes parse the request, call ``pacu``, save and return.

No rule, threshold or calculation lives here. The runner file is saved only after the engine call
succeeds, so a failed request leaves it byte-identical. Run it with::

    python -m uvicorn api.main:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import base64
import hmac
import json
import os
import threading
from contextlib import contextmanager
from datetime import date, time
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from components.component2 import generate_plan
from components.component2.serialize import parse_duration
from components.heat.models import WeatherUnavailable
from pacu import config, heat
from pacu.entries import log_from_day_entry, logs_from_entries
from pacu.handoff import (RunnerProfile, build_plan_inputs, load_model, pb_minutes_from_hms,
                          predict_marathon_min, predicted_times_s, resolve_bmi)
from pacu.runner import Runner, current_week, is_paused, list_runners
from pacu.runner import slug as to_slug
from components.component3.serialize import logs_from_list
from pacu.views import (adjustments_view, heat_view, meta_view, plan_view, prediction_view, record_view,
                        runner_view, setup_view, today_view, week_view)

from .schemas import CheckInIn, DayIn, HeatIn, PlanIn, ProfileIn, RunnerIn, WeekIn

NO_PREDICTION = "Do 1 · Prediction first."
NO_PLAN = "Do 2 · Plan setup first."
NOT_PAUSED = "The plan is not paused."

# Only the Expo web build on this PC needs CORS (8081: npx expo start --web; 8082: the "pacu-web" entry in
# .claude/launch.json); the phone app does not use it.
DEV_WEB_ORIGINS = [f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (8081, 8082)]


@lru_cache(maxsize=1)
def get_model() -> Any:
    """Component 1 model, loaded once (the first prediction)."""
    return load_model()


def _msgs(items: list[Any]) -> list[dict[str, str]]:
    return [{"code": m.code, "message": m.message} for m in items]


@contextmanager
def engine_errors() -> Iterator[None]:
    """A ValueError raised by pacu or a component is bad input: 400. Used only around engine calls, so a
    ValueError from anywhere else (a bug, a corrupt file) is not reported as the client's mistake."""
    try:
        yield
    except (ValueError, OverflowError) as e:
        raise HTTPException(400, str(e)) from None


UNREADABLE = (ValueError, KeyError, TypeError, AttributeError, OSError)  # a runner file that is not a saved runner


class Store:
    """The runner files of one data directory. One lock: the server has one user, and a double tap must
    be seen as two requests in order, never as two at once."""

    def __init__(self, data_dir: Optional[Path]) -> None:
        env_dir = os.environ.get("PACU_DATA_DIR", "").strip()
        self.dir = Path(data_dir) if data_dir is not None else (Path(env_dir) if env_dir else config.DATA_DIR)
        self.lock = threading.RLock()
        self._provider: Any = None

    def path(self, slug: str) -> Path:
        return self.dir / f"{slug}.json"

    def load(self, slug: str) -> Runner:
        if to_slug(slug) != slug or not self.path(slug).is_file():  # only a normalised slug names a file
            raise HTTPException(404, f"No runner '{slug}'.")
        try:
            return Runner.load(self.path(slug))
        except UNREADABLE:  # server fault, not bad input: name the file, never rewrite it
            raise HTTPException(500, f"Runner file '{slug}.json' is unreadable (corrupt data file).") from None

    def heat_provider(self) -> Any:
        if self._provider is None:
            self._provider = heat.provider()
        return self._provider


def _update(r: Runner) -> Any:
    """Component 3 replay of the saved runner; 409 while there is no usable plan."""
    if not r.plan_inputs:
        raise HTTPException(409, NO_PLAN)
    try:
        return r.update()
    except ValueError as e:
        raise HTTPException(409, str(e)) from None
    except (KeyError, TypeError):
        raise HTTPException(500, f"The saved plan of '{to_slug(r.name)}' is unreadable (corrupt data file).") from None


def _closed(r: Runner, res: Any, week: Any, new: Any) -> dict[str, Any]:
    """Reply of POST /week and POST /close-week: the closed week's record(s) and the next week."""
    key = (res.state.plan_version, week.label)
    return {"submitted": [record_view(x) for x in new.records if (x.plan_version, x.week_label) == key],
            "week": week_view(r, new)}


def create_app(
    data_dir: Optional[Path] = None,
    web_dir: Optional[Path] = None,
    web_password: Optional[str] = None,
) -> FastAPI:
    app = FastAPI(title="PACU API", version="1")
    app.add_middleware(CORSMiddleware, allow_origins=DEV_WEB_ORIGINS, allow_methods=["GET", "POST", "PUT"],
                       allow_headers=["Content-Type"])
    store = Store(data_dir)

    password = web_password if web_password is not None else os.environ.get("PACU_WEB_PASSWORD", "")
    if password:
        @app.middleware("http")
        async def require_password(request: Request, call_next: Any) -> Any:
            if request.method == "OPTIONS" or request.url.path == "/health":
                return await call_next(request)
            auth = request.headers.get("authorization", "")
            scheme, _, token = auth.partition(" ")
            ok = False
            if scheme.lower() == "basic" and token:
                try:
                    decoded = base64.b64decode(token.strip()).decode("utf-8")
                    _, sep, supplied = decoded.partition(":")
                    ok = bool(sep) and hmac.compare_digest(supplied, password)
                except Exception:
                    ok = False
            if not ok:
                return JSONResponse(
                    {"detail": "Authentication required."},
                    status_code=401,
                    headers={"WWW-Authenticate": 'Basic realm="PACU"'},
                )
            return await call_next(request)

    @app.exception_handler(RequestValidationError)
    async def bad_request(_: Request, e: RequestValidationError) -> JSONResponse:
        detail = "; ".join(f"{'.'.join(str(p) for p in x['loc'] if p != 'body')}: {x['msg']}" for x in e.errors())
        return JSONResponse({"detail": detail}, status_code=400)

    @app.exception_handler(WeatherUnavailable)
    async def weather_down(_: Request, e: WeatherUnavailable) -> JSONResponse:
        return JSONResponse({"detail": f"Weather service unavailable: {e}"}, status_code=503)

    # --- service ------------------------------------------------------------------------------

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "name": "PACU"}

    @app.get("/meta")
    def meta() -> dict[str, Any]:
        return meta_view()

    # --- runners ------------------------------------------------------------------------------

    @app.get("/runners")
    def runners() -> list[dict[str, str]]:
        with store.lock:
            out = []
            for p in list_runners(store.dir):
                try:
                    out.append({"name": Runner.load(p).name, "slug": p.stem})
                except UNREADABLE:
                    continue  # one unreadable file must not hide the other runners
            return out

    @app.post("/runners")
    def create_runner(body: RunnerIn) -> dict[str, Any]:
        name = body.name.strip()
        if not name:
            raise HTTPException(400, "Name must not be blank.")
        with store.lock:
            if store.path(to_slug(name)).exists():
                raise HTTPException(409, f"A runner called '{to_slug(name)}' already exists.")
            r = Runner(name)
            r.save(store.dir)
            return runner_view(r)

    @app.get("/runners/{slug}")
    def get_runner(slug: str) -> dict[str, Any]:
        with store.lock:
            return runner_view(store.load(slug))

    # --- 1 prediction and 2 plan setup ----------------------------------------------------------

    @app.get("/runners/{slug}/prediction")
    def get_prediction(slug: str) -> dict[str, Any]:
        with store.lock:
            return prediction_view(store.load(slug))

    @app.post("/runners/{slug}/prediction")
    def post_prediction(slug: str, body: ProfileIn) -> dict[str, Any]:
        with store.lock:
            r = store.load(slug)
            with engine_errors():
                bmi = resolve_bmi(body.bmi, body.weight_kg, body.height_cm)
                pb = None if body.pb_distance is None else pb_minutes_from_hms(body.pb_h, body.pb_m, body.pb_s)
                profile = RunnerProfile(
                    age=body.age, bmi=bmi, gender=body.gender, weekly_km=body.weekly_km,
                    runs_per_week=body.runs_per_week, long_run_km=body.long_run_km, resting_hr=body.resting_hr,
                    experience_months=body.experience_months, course=body.course,
                    injury_history=body.injury_history, pb_minutes=pb,
                    pb_distance="M" if body.pb_distance is None else body.pb_distance,
                    weight_kg=body.weight_kg, height_cm=body.height_cm)
                try:
                    marathon_min = predict_marathon_min(get_model(), profile)
                except IndexError as e:  # as the Streamlit page catches it
                    raise ValueError(str(e)) from None
            r.profile, r.marathon_min = profile.to_dict(), marathon_min
            r.save(store.dir)
            return prediction_view(r)

    @app.get("/runners/{slug}/setup")
    def get_setup(slug: str) -> dict[str, Any]:
        with store.lock:
            r = store.load(slug)
            if r.marathon_min is None or r.runner_profile is None:
                raise HTTPException(409, NO_PREDICTION)
            with engine_errors():
                return setup_view(r, date.today())

    # --- 3 plan -------------------------------------------------------------------------------

    @app.post("/runners/{slug}/plan")
    def post_plan(slug: str, body: PlanIn) -> dict[str, Any]:
        with store.lock:
            r = store.load(slug)
            profile = r.runner_profile
            if r.marathon_min is None or profile is None:
                raise HTTPException(409, NO_PREDICTION)
            if r.logs and not body.replace_existing:
                raise HTTPException(409, "You already have a plan with logged weeks. "
                                         "Send replace_existing to start again from week 1.")
            with engine_errors():
                inputs = build_plan_inputs(
                    has_pb=profile.marathon_finisher, times_s=predicted_times_s(r.marathon_min),
                    target_distance=body.target_distance, easy_pace_s_per_km=parse_duration(body.easy_pace),
                    current_weekly_km=body.current_weekly_km, recovery_answers=tuple(body.recovery_answers),
                    injury_flag=body.injured, race_date=body.race_date, start_date=body.start_date,
                    long_run_weekday=body.long_run_weekday, max_hr=body.max_hr or None)
                plan = generate_plan(inputs)
            built = plan.status == "OK"
            if built:
                r.set_plan(plan)
                r.save(store.dir)
            return {"built": built, "status": plan.status, "weeks": plan.N + plan.hold_weeks,
                    "capacity": plan.capacity, "c_rule": plan.c_rule, "warnings": _msgs(plan.warnings),
                    "advisories": _msgs(plan.advisories), "suggestions": _msgs(plan.suggestions)}

    @app.get("/runners/{slug}/plan")
    def get_plan(slug: str) -> dict[str, Any]:
        with store.lock:
            r = store.load(slug)
            return plan_view(r, _update(r))

    # --- 4 this week --------------------------------------------------------------------------

    @app.get("/runners/{slug}/week")
    def get_week(slug: str) -> dict[str, Any]:
        with store.lock:
            r = store.load(slug)
            return week_view(r, _update(r))

    @app.post("/runners/{slug}/week")
    def post_week(slug: str, body: WeekIn) -> dict[str, Any]:
        with store.lock:
            r = store.load(slug)
            res = _update(r)
            week = current_week(res)
            if week is None:
                raise HTTPException(409, "No week left to submit.")
            with engine_errors():
                logs = logs_from_entries(week, [e.model_dump() for e in body.entries],
                                         body.extra_run.model_dump() if body.extra_run else None, is_paused(res))
                logs = r.with_saved_details(week, logs)  # start time and treadmill saved by day, before W12
                if r.heat_on:
                    logs = heat.attach(r, logs, store.heat_provider())
                new = r.submit_week(res, week, logs, tuple(body.recovery_answers), body.pain)
            r.save(store.dir)  # only now: any ValueError above left the file untouched
            return _closed(r, res, week, new)

    @app.post("/runners/{slug}/close-week")
    def post_close_week(slug: str, body: CheckInIn) -> dict[str, Any]:
        """Close the week logged day by day: the check-in only; the saved runs stay as they are."""
        with store.lock:
            r = store.load(slug)
            res = _update(r)
            week = current_week(res)
            if week is None:
                raise HTTPException(409, "No week left to submit.")
            if body.week_start is not None and body.week_start != week.start_date:
                raise HTTPException(409, f"The week of {body.week_start:%d %b} is already closed.")
            with engine_errors():
                new = r.close_week(res, tuple(body.recovery_answers), body.pain)
            r.save(store.dir)  # only now: a ValueError above left the file untouched
            return _closed(r, res, week, new)

    @app.post("/runners/{slug}/resume")
    def post_resume(slug: str) -> dict[str, Any]:
        with store.lock:
            r = store.load(slug)
            if not is_paused(_update(r)):
                raise HTTPException(409, NOT_PAUSED)
            with engine_errors():
                new = r.resume_now()
            r.save(store.dir)
            return week_view(r, new)

    # --- today, day log, heat --------------------------------------------------------------------

    @app.get("/runners/{slug}/today")
    def get_today(slug: str) -> dict[str, Any]:
        with store.lock:
            r = store.load(slug)
            return today_view(r, _update(r))

    @app.post("/runners/{slug}/day")
    def post_day(slug: str, body: DayIn) -> dict[str, Any]:
        with store.lock:
            r = store.load(slug)
            res = _update(r)
            week = current_week(res)
            if week is None:
                raise HTTPException(409, "No week left to log.")
            with engine_errors():
                log = log_from_day_entry(week, body.model_dump())
                r.check_day_log(res, log)  # a bad request fetches no weather
                if r.heat_on:
                    log = heat.attach(r, [log], store.heat_provider())[0]
                new = r.save_day_log(res, log)
            r.save(store.dir)  # only now: any ValueError above left the file untouched
            return today_view(r, new)

    @app.post("/runners/{slug}/next-day")
    def post_next_day(slug: str) -> dict[str, Any]:
        with store.lock:
            r = store.load(slug)
            res = _update(r)
            try:
                new = r.next_day(res)
            except ValueError as e:  # a state conflict: the week must be closed first
                raise HTTPException(409, str(e)) from None
            r.save(store.dir)
            return today_view(r, new)

    @app.get("/runners/{slug}/heat")
    def get_heat(slug: str, indoor: str = "") -> dict[str, Any]:
        with store.lock:
            r = store.load(slug)
            res = _update(r)
            before = r.heat_baseline
            refs = frozenset(x.strip() for x in indoor.split(",") if x.strip())
            out = heat_view(r, res, store.heat_provider(), refs)
            if r.heat_baseline != before:
                r.save(store.dir)
            return out

    @app.put("/runners/{slug}/heat")
    def put_heat(slug: str, body: HeatIn) -> dict[str, Any]:
        with store.lock:
            r = store.load(slug)
            if body.city is None or not body.city.strip():
                heat.clear_home(r)
            else:
                heat.set_home(r, body.city.strip(), time.fromisoformat(body.usual_run_time))
            r.save(store.dir)  # a WeatherUnavailable from set_home left the file untouched
            return runner_view(r)

    # --- 5 adjustments ------------------------------------------------------------------------

    @app.get("/runners/{slug}/adjustments")
    def get_adjustments(slug: str) -> dict[str, Any]:
        with store.lock:
            r = store.load(slug)
            return adjustments_view(_update(r), logs_from_list(r.logs))

    env_web = os.environ.get("PACU_WEB_DIR", "").strip()
    resolved_web = web_dir if web_dir is not None else (Path(env_web) if env_web else None)
    if resolved_web is not None and (resolved_web / "index.html").is_file():
        web_root = resolved_web.resolve()
        index_file = web_root / "index.html"

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_web(full_path: str) -> FileResponse:
            if full_path:
                candidate = (web_root / full_path).resolve()
                if candidate.is_relative_to(web_root) and candidate.is_file():
                    return FileResponse(candidate)
                if full_path.startswith(("runners/", "assets/", "_expo/")):
                    raise HTTPException(404, "Not found.")
            return FileResponse(index_file, headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
