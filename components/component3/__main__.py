"""Component 3 CLI.

python -m components.component3 --plan plan.json --logs logs.json --checkins checkins.json
       --as-of 2027-01-10 [--state state.json] [--resume] [--out result.json] [--pretty]

--plan     a Component 2 plan JSON (``python -m components.component2 ... --out plan.json``);
           the plan is regenerated from its "inputs" and checked against the file.
--state    a previous result JSON from this CLI. The CLI replays every log from the
           original plan (deterministic, so this equals updating week by week); the
           state file supplies the dates resume() was called on, and is checked against
           the replay.
--resume   call resume() on --as-of (only for a PAUSED plan).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from typing import Optional

from components.component2 import generate_plan
from components.component2.serialize import inputs_from_dict, plan_to_dict

from . import config
from .engine import resume, run_weekly_update
from .models import PAUSED
from .serialize import checkins_from_list, logs_from_list, pretty_lines, result_to_json


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m components.component3", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--logs", required=True)
    ap.add_argument("--checkins", required=True)
    ap.add_argument("--as-of", required=True)
    ap.add_argument("--state")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--mode", choices=config.CONTROLLER_MODES, default=config.CONTROLLER_MODE)
    ap.add_argument("--out")
    ap.add_argument("--pretty", action="store_true")
    args = ap.parse_args(argv)

    plan_data = json.loads(open(args.plan, encoding="utf-8").read())
    plan = generate_plan(inputs_from_dict(plan_data["inputs"]))
    if plan.status != "OK":
        print(f"Component 2 plan status is {plan.status}; nothing to adjust.", file=sys.stderr)
        return 2
    if plan_to_dict(plan)["weeks"] != plan_data.get("weeks", plan_to_dict(plan)["weeks"]):
        print("Warning: plan.json does not match the plan Component 2 regenerates from its inputs; "
              "using the regenerated plan.", file=sys.stderr)
    logs = logs_from_list(json.loads(open(args.logs, encoding="utf-8").read()))
    checkins = checkins_from_list(json.loads(open(args.checkins, encoding="utf-8").read()))
    as_of = date.fromisoformat(args.as_of)
    cfg = config.with_overrides(CONTROLLER_MODE=args.mode)

    resumed_on: list[date] = []
    if args.state:
        prev = json.loads(open(args.state, encoding="utf-8").read())
        resumed_on = [date.fromisoformat(d) for d in prev.get("resumed_on", [])]
    if args.resume:
        resumed_on.append(as_of)

    state, records, notes = None, [], []
    for d in sorted(set(resumed_on)):
        if d > as_of:
            continue
        res = run_weekly_update(plan, logs, checkins, d, state, cfg)
        plan, state = res.plan, res.state
        records += res.records
        notes += res.notes
        if state.status == PAUSED:
            res = resume(plan, logs, checkins, d, state, cfg)
            plan, state = res.plan, res.state
            records += res.records
            notes += res.notes
    res = run_weekly_update(plan, logs, checkins, as_of, state, cfg)
    res.records = records + res.records
    res.notes = notes + res.notes
    text = result_to_json(res, extra={"as_of": as_of.isoformat(), "mode": args.mode,
                                      "resumed_on": [d.isoformat() for d in sorted(set(resumed_on))]})
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    if args.pretty:
        print("\n".join(pretty_lines(res.records)))
        print(f"Status {res.state.status}, plan version {res.state.plan_version}")
        for m in res.notes:
            print(f"  {m.code}: {m.message}")
    elif not args.out:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
