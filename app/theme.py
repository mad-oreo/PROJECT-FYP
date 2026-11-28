"""Gresini retro look for the PACU prototype (design note of 25 Nov 2026).

Presentation only: every function here takes values the app already computed and returns
HTML. Colours for Streamlit's own widgets are in ``.streamlit/config.toml``; this module adds
the retro pieces Streamlit has no widget for (race-bib card, week card, zone badges, heat chips).

Light and dark mode: Streamlit does not tell custom HTML which theme is showing, so these
pieces either use fixed colours that read on both backgrounds (bib, stripe, zone fills) or
take the page's own text colour through ``currentColor`` (outlines, offset shadows, ink).
"""
from __future__ import annotations

from html import escape

NAVY = "#0E1E45"
RED = "#D7222B"         # action only: main button, selected state, current phase
DARK_RED = "#B81C25"    # small red text on white
PERIWINKLE = "#7FA5DE"
PALE_BLUE = "#DCE7F8"
WHITE = "#FFFFFF"

# Zone fills and the text colour that passes AA on each (design note section 4).
ZONE_STYLE = {
    "Z1": ("#8FA9AD", NAVY),
    "Z2": ("#277A4B", WHITE),
    "Z3": ("#E0B126", "#2A1F00"),
    "Z4": ("#E0702F", "#2A1300"),
    "Z5": ("#8E1126", WHITE),
}

CSS = f"""
<style>
/* Inter's tabular figures keep times and paces from jumping as digits change. */
.stApp {{ font-feature-settings: "tnum" 1, "cv11" 1; }}

/* Main button: red fill, thick outline and a solid offset shadow in the page ink.
   The shadow sits on the wrapper (which inherits the page text colour) so it is navy in
   light mode and cloud in dark mode. */
.stButton:has([data-testid="stBaseButton-primary"]),
[data-testid="stFormSubmitButton"]:has([data-testid="stBaseButton-primaryFormSubmit"]) {{
  filter: drop-shadow(3px 3px 0 currentColor);
  width: fit-content;
}}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{
  border: 1.5px solid currentColor;
  font-weight: 700;
  min-height: 44px;
}}
[data-testid^="stBaseButton-secondary"] {{
  border-width: 1.5px;
  min-height: 44px;
}}
[data-testid^="stBaseButton-"]:active {{ transform: translate(1px, 1px); }}
[data-testid^="stBaseButton-"]:disabled {{ cursor: not-allowed; }}
@media (prefers-reduced-motion: reduce) {{
  [data-testid^="stBaseButton-"]:active {{ transform: none; }}
}}

/* Slider numbers in the page ink: red text on navy is only 3.6:1. The thumb stays red. */
[data-testid="stSliderThumbValue"] {{ color: inherit !important; font-weight: 700; }}

.pacu-stripe {{ display: flex; flex-direction: column; gap: 0; }}
.pacu-stripe span {{ display: block; height: 4px; }}

/* Prediction card: navy card, white race bib with four pin holes. */
.pacu-hero {{
  background: {NAVY};
  border: 1.5px solid currentColor;
  border-radius: 10px;
  box-shadow: 4px 4px 0 {RED};
  padding: 0 0 20px;
  margin: 8px 4px 20px 0;
  overflow: hidden;
  max-width: 760px;
}}
.pacu-hero .pacu-stripe {{ margin-bottom: 20px; }}
.pacu-bib {{
  position: relative;
  background: {WHITE};
  color: {NAVY};
  border: 1.5px solid {NAVY};
  border-radius: 8px;
  margin: 0 20px;
  padding: 22px 28px 20px;
}}
.pacu-bib .pin {{
  position: absolute; width: 9px; height: 9px; border-radius: 50%;
  background: {NAVY}; opacity: .85;
}}
.pacu-bib .pin.tl {{ top: 9px; left: 9px; }}
.pacu-bib .pin.tr {{ top: 9px; right: 9px; }}
.pacu-bib .pin.bl {{ bottom: 9px; left: 9px; }}
.pacu-bib .pin.br {{ bottom: 9px; right: 9px; }}
.pacu-bib .who {{ font-size: 13px; font-weight: 600; color: #55617E; }}
.pacu-bib .label {{
  font-size: 12px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
  color: {DARK_RED}; margin-top: 10px;
}}
.pacu-bib .main {{ display: flex; align-items: baseline; gap: 16px; flex-wrap: wrap; }}
.pacu-bib .time {{ font-size: clamp(44px, 9vw, 72px); font-weight: 900; line-height: 1.05; }}
.pacu-bib .dist {{ font-size: 18px; font-weight: 700; }}
.pacu-bib .pace {{ font-size: 15px; font-weight: 500; color: #55617E; }}
.pacu-others {{
  display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px;
  margin: 16px 20px 0; color: #F3F6FB;
}}
.pacu-others > div {{ border-top: 1.5px solid {PERIWINKLE}; padding-top: 8px; }}
.pacu-others .d {{ font-size: 13px; font-weight: 600; color: {PALE_BLUE}; }}
.pacu-others .t {{ font-size: 24px; font-weight: 800; }}
.pacu-others .p {{ font-size: 13px; color: #A7B3D1; }}
@media (max-width: 560px) {{
  .pacu-bib {{ margin: 0 12px; padding: 20px 18px 18px; }}
  .pacu-others {{ grid-template-columns: 1fr; margin: 12px 12px 0; }}
}}

/* Week card: outline and offset shadow in the page ink, no fill of its own. */
.pacu-week {{
  border: 1.5px solid currentColor;
  border-radius: 10px;
  box-shadow: 4px 4px 0 currentColor;
  margin: 8px 4px 20px 0;
  overflow: hidden;
}}
.pacu-week .body {{ padding: 14px 18px 16px; }}
.pacu-week .title {{ font-size: 26px; font-weight: 900; line-height: 1.15; }}
.pacu-week .dates {{ font-size: 15px; font-weight: 500; opacity: .8; margin-top: 2px; }}
.pacu-week .facts {{ display: flex; flex-wrap: wrap; gap: 8px 20px; margin-top: 12px; align-items: center; }}
.pacu-week .fact b {{ font-size: 20px; font-weight: 800; }}
.pacu-week .fact span {{ font-size: 13px; opacity: .8; margin-left: 4px; }}
.pacu-phase {{
  display: inline-block; background: {RED}; color: {WHITE}; font-weight: 700; font-size: 13px;
  padding: 3px 10px; border-radius: 6px; border: 1.5px solid currentColor;
}}
.pacu-phase.plain {{ background: transparent; color: inherit; }}

/* Plan facts: wraps instead of truncating on narrow screens. */
.pacu-facts {{ display: flex; flex-wrap: wrap; gap: 14px 36px; margin: 4px 0 18px; }}
.pacu-facts .k {{ font-size: 14px; font-weight: 600; }}
.pacu-facts .v {{ font-size: 28px; font-weight: 800; line-height: 1.2; }}
.pacu-facts .c {{ font-size: 13px; opacity: .8; max-width: 22ch; }}

/* Zone badge (filled patch) and heat chip (outlined pill) never look alike. */
.pacu-zone {{
  display: inline-block; min-width: 2.6em; text-align: center; font-weight: 800; font-size: 12px;
  padding: 2px 7px; border-radius: 6px; border: 1.5px solid currentColor;
}}
.pacu-heat {{
  display: inline-flex; align-items: center; gap: 6px; white-space: nowrap;
  font-weight: 600; font-size: 13px; padding: 2px 10px; border-radius: 999px;
  border: 1.5px solid currentColor;
}}
.pacu-heat i {{
  width: 10px; height: 10px; border-radius: 50%; display: inline-block;
  box-shadow: 0 0 0 1px currentColor;
}}

.pacu-heatrow {{ padding: 8px 0 10px; border-bottom: 1px solid rgba(127, 140, 170, .35); }}
.pacu-heatrow .top {{ display: flex; flex-wrap: wrap; gap: 4px 10px; align-items: baseline; }}
.pacu-heatrow .day {{ font-weight: 700; font-size: 12px; letter-spacing: .08em; text-transform: uppercase; }}
.pacu-heatrow .ttl {{ font-weight: 600; }}
.pacu-heatrow .mid {{ display: flex; flex-wrap: wrap; gap: 6px 12px; align-items: center; margin-top: 6px; }}
.pacu-heatrow .wb {{ font-size: 14px; font-weight: 600; }}
.pacu-heatrow .msg {{ font-size: 14px; opacity: .85; margin-top: 4px; }}

/* Session table for one week. Scrolls inside its own box on a phone. */
.pacu-table-wrap {{ overflow-x: auto; margin: 4px 0 12px; }}
.pacu-table {{ border-collapse: collapse; width: 100%; font-size: 14px; }}
.pacu-table th {{
  text-align: left; font-size: 12px; font-weight: 700; padding: 6px 10px;
  border-bottom: 1.5px solid currentColor; white-space: nowrap;
}}
.pacu-table td {{ padding: 8px 10px; vertical-align: top; border-bottom: 1px solid rgba(127, 140, 170, .35); }}
.pacu-table td.num {{ text-align: right; font-weight: 600; white-space: nowrap; }}
.pacu-table th.num {{ text-align: right; }}
.pacu-table .day {{ font-weight: 700; font-size: 12px; letter-spacing: .08em; text-transform: uppercase; white-space: nowrap; }}
.pacu-table .date {{ font-size: 13px; opacity: .8; white-space: nowrap; }}
.pacu-table .rules {{ font-size: 12px; opacity: .8; }}
</style>
"""


def css() -> str:
    return CSS


def stripe() -> str:
    """Triple stripe (red, pale blue, periwinkle): the identity motif, on 1-2 elements per screen."""
    return (f'<div class="pacu-stripe" aria-hidden="true"><span style="background:{RED}"></span>'
            f'<span style="background:{PALE_BLUE}"></span><span style="background:{PERIWINKLE}"></span></div>')


def bib_card(runner_name: str, main: tuple[str, str, str], others: list[tuple[str, str, str]]) -> str:
    """Prediction hero. ``main`` and each of ``others`` is (distance name, time, pace)."""
    d, t, p = (escape(x) for x in main)
    rest = "".join(f'<div><div class="d">{escape(a)}</div><div class="t">{escape(b)}</div>'
                   f'<div class="p">{escape(c)}</div></div>' for a, b, c in others)
    return (f'<section class="pacu-hero" aria-label="Predicted race times">{stripe()}'
            f'<div class="pacu-bib"><span class="pin tl"></span><span class="pin tr"></span>'
            f'<span class="pin bl"></span><span class="pin br"></span>'
            f'<div class="who">PACU · {escape(runner_name)}</div>'
            f'<div class="label">Predicted finish</div>'
            f'<div class="main"><span class="time">{t}</span><span class="dist">{d}</span>'
            f'<span class="pace">{p}</span></div></div>'
            f'<div class="pacu-others">{rest}</div></section>')


def week_card(title: str, dates: str, phase: str, week_type: str, facts: list[tuple[str, str]]) -> str:
    """The week being logged. The current phase is the red element (design note rule 1)."""
    fact_html = "".join(f'<div class="fact"><b>{escape(v)}</b><span>{escape(k)}</span></div>' for k, v in facts)
    return (f'<section class="pacu-week" aria-label="{escape(title)}">{stripe()}<div class="body">'
            f'<div class="title">{escape(title)}</div><div class="dates">{escape(dates)}</div>'
            f'<div class="facts"><span class="pacu-phase">{escape(phase.capitalize())} phase</span>'
            f'<span class="pacu-phase plain">{escape(week_type.capitalize())} week</span>{fact_html}</div>'
            f'</div></section>')


def fact_strip(facts: list[tuple[str, str, str]]) -> str:
    """Row of (label, value, caption) that wraps on narrow screens instead of cutting values off."""
    items = "".join(f'<div><div class="k">{escape(k)}</div><div class="v">{escape(v)}</div>'
                    f'<div class="c">{escape(c)}</div></div>' for k, v, c in facts)
    return f'<div class="pacu-facts">{items}</div>'


def zone_badge(zone: str | None) -> str:
    if not zone:
        return ""
    fill, ink = ZONE_STYLE.get(zone, ("transparent", "inherit"))
    return f'<span class="pacu-zone" style="background:{fill};color:{ink}">{escape(zone)}</span>'


def heat_chip(level: int | None, label: str, hue: str) -> str:
    """Outlined pill in the page ink; the dot carries the W4 table hue, the text carries the meaning."""
    if not level:
        return '<span class="pacu-heat">No weather</span>'
    return (f'<span class="pacu-heat"><i style="background:{hue}" aria-hidden="true"></i>'
            f'Heat L{level} · {escape(label)}</span>')


def heat_row(day: str, title: str, chip_html: str, reading: str, message: str) -> str:
    """One run's heat advice. ``chip_html`` comes from heat_chip(); everything else is escaped."""
    return (f'<div class="pacu-heatrow"><div class="top"><span class="day">{escape(day)}</span>'
            f'<span class="ttl">{escape(title)}</span></div>'
            f'<div class="mid">{chip_html}<span class="wb">{escape(reading)}</span></div>'
            f'<div class="msg">{escape(message)}</div></div>')


def session_table(rows: list[dict]) -> str:
    """One week's sessions. Each row: day, date, title, zone, km, min, rpe, hr, rules."""
    head = ('<tr><th>Day</th><th>Session</th><th>Zone</th><th class="num">km</th><th class="num">min</th>'
            '<th class="num">Target RPE</th><th>HR</th><th>Why (rules)</th></tr>')
    body = "".join(
        f'<tr><td><div class="day">{escape(r["day"])}</div><div class="date">{escape(r["date"])}</div></td>'
        f'<td>{escape(r["title"])}</td><td>{zone_badge(r["zone"])}</td>'
        f'<td class="num">{escape(r["km"])}</td><td class="num">{escape(r["min"])}</td>'
        f'<td class="num">{escape(r["rpe"])}</td><td>{escape(r["hr"])}</td>'
        # Non-breaking hyphens keep rule IDs like A-14 on one line.
        f'<td class="rules">{escape(r["rules"]).replace("-", "&#8209;")}</td></tr>' for r in rows)
    return f'<div class="pacu-table-wrap"><table class="pacu-table">{head}{body}</table></div>'
