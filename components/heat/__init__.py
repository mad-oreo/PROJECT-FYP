"""PACU Heat Engine (W1-W13): weather-aware training advice. Advice only, never edits the plan.

Brief: ..\\Claude outputs\\heat-engine-claude-code-prompt.md. Kept import-light: the WBGT
library (pywbgt) is imported only inside ``wbgt.py`` functions, so Component 3 can read
``components.heat.config`` without loading it.

Main entry points:
- provider.make_provider(mode, today) -> WeatherProvider (live / replay / fixture)
- baseline.baseline_wbgt(provider, home, usual_run_time, plan_start)       (W6)
- advice.advise(session, ref, series, baseline, location, planned_start)    (W5, W7-W10)
- attach.attach_weather(logs, home, provider, usual_run_time)               (W11-W12)
- Component 3 W13: components/component3/heat_notes.py (only when HEAT_ENABLED)
"""
