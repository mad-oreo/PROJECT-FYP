"""Every Heat Engine number, tagged (brief Section 2).

Tags: LIT (only Section 11 sources), OWN DESIGN (E-n, listed in ASSUMPTIONS.md),
DEFINITION, FROM COMPONENT 2 / FROM COMPONENT 3 (imported, never duplicated).

VERIFICATION STATUS (Romaniszyn rule, CLAUDE.md): all Section 11 sources were read on
21 Nov 2026 from the PDFs in "new articles/" (page / table given in each tag; details in
docs/04-citations-and-sources.md). The W4 WBGT cut-offs were traced to the Japan Sports
Association (2019) guidebook published via Japan Ministry of the Environment (wbgt.env.go.jp).
One caveat stays flagged: the 0.019 upper bound of E-6 (not reproducible from Tan et al.'s
text and confounded with time of day; kept in EV5 sensitivity only).
"""
from __future__ import annotations

from pathlib import Path

from components.component2 import config as c2

ROOT = Path(__file__).resolve().parents[2]

# --- weather modes and data source --------------------------------------------------------
# DEFINITION (brief Section 8): "live" = Open-Meteo for real dates; "replay" = live inside the
# live window, otherwise the same month and day from the most recent past year (Historical
# API), labelled as replayed; "fixture" = recorded JSON only (tests, evaluation).
WEATHER_MODES = ("live", "replay", "fixture")
WEATHER_MODE = "replay"  # DEFINITION: the app default, so demo-clock dates always get weather

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"  # LIT: Open-Meteo documentation (technical)
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"  # LIT: Open-Meteo documentation (technical)
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"  # LIT: Open-Meteo documentation (technical)
ATTRIBUTION = "Weather data by Open-Meteo.com"  # LIT: Open-Meteo documentation (CC BY 4.0 attribution)
FORECAST_DAYS = 7  # W2: advice horizon (brief 4.1). DEFINITION
PAST_DAYS_MAX = 92  # W2: forecast API past_days limit. LIT: Open-Meteo documentation (technical)
ARCHIVE_LAG_DAYS = 7  # replay maps only to days at least this old (archive data delay). OWN DESIGN (E-11)
HTTP_TIMEOUT_S = 20  # DEFINITION
CACHE_DIR = ROOT / "app_data" / "weather_cache"  # DEFINITION: git-ignored (brief Section 2)
FIXTURE_DIR = ROOT / "tests" / "fixtures" / "weather"  # DEFINITION

# Hourly variables requested (brief 3.3, trimmed to what the Liljegren library needs, plus
# RH for display and wet-bulb for reference). Direct/diffuse radiation are not requested:
# pywbgt splits global radiation into direct and diffuse itself. DEFINITION
HOURLY_VARIABLES = ("temperature_2m", "relative_humidity_2m", "dew_point_2m", "wind_speed_10m",
                    "shortwave_radiation", "surface_pressure", "wet_bulb_temperature_2m")
WIND_UNIT = "ms"  # DEFINITION: Open-Meteo wind_speed_unit=ms (m/s)

# --- time and place ------------------------------------------------------------------------
TIMEZONE = "Asia/Kuala_Lumpur"  # DEFINITION (brief Section 2)
UTC_OFFSET_H = 8.0  # DEFINITION: Malaysia, UTC+8, no daylight saving (pywbgt "gmt" argument)
COORD_DECIMALS = 1  # W1: coordinates rounded to 1 decimal (~11 km) before storage and API calls. OWN DESIGN (E-1)
USUAL_RUN_TIME_DEFAULT = "06:30"  # DEFINITION (brief 3.1 default usual run time)

# --- WBGT (W3) ----------------------------------------------------------------------------
# Liljegren method via pywbgt (Wodzicki, GPL-3.0). LIT: Kong & Huber (2022), Abstract:
# sWBGT "greatly overestimates heat stress in hot-humid areas"; "Liljegren's approach should be
# preferred". Liljegren et al. (2008) only "as cited in Kong & Huber, 2022" (Introduction: RMS
# difference < 1 C). The library's own wind height conversion, stability class and minimum wind
# speed defaults are used (brief W3: "use the library's own ... handling").
WIND_HEIGHT_M = 10.0  # DEFINITION: Open-Meteo wind_speed_10m is measured at 10 m
RADIATION_AVG_MIN = 60.0  # DEFINITION: Open-Meteo radiation = mean of the preceding hour (pywbgt "avg")

# --- heat levels (W4) ---------------------------------------------------------------------
# Lower bound inclusive: L1 < 21; L2 21-<25; L3 25-<28; L4 28-<31; L5 >= 31.
# LIT: Japan Sports Association (2019), A Guidebook for the Prevention of Heat Disorder During
# Sports Activities, as published by the Ministry of the Environment, Japan (Heat Illness
# Prevention Information, https://www.wbgt.env.go.jp/en/wbgt.php; corpus copy:
# "new articles/Screenshot 2026-11-21 150320.png"): < 21 Almost safe, 21-25 Caution, 25-28
# Warning, 28-31 Severe Warning, >= 31 Danger.
# LIT: Racinais et al. (2023), Abstract p. 8 and Fig. 3F p. 10, for the colour-coded 1-5 format
# only (the consensus gives no threshold table).
LEVEL_BOUNDS = (21.0, 25.0, 28.0, 31.0)
LEVEL_LABELS = {1: "Almost safe", 2: "Caution", 3: "Warning", 4: "Severe warning", 5: "Danger"}
LEVEL_COLOURS = {1: "#2b83ba", 2: "#9fd3f7", 3: "#fdd835", 4: "#fb8c00", 5: "#d7191c"}  # DEFINITION (UI), hues as in the W4 table

# --- personal baseline (W6) -----------------------------------------------------------------
BASELINE_DAYS = 30  # median WBGT at the usual run time over the past 30 days. OWN DESIGN (E-4)

# --- advice (W7-W10) ------------------------------------------------------------------------
# W7: pace_adj = pace x (1 + HEAT_PACE_COEF x max(0, WBGT_mean - baseline)).
# Placeholder inside the recreational range 0.006 to 0.019. OWN DESIGN (E-6)
# Lower bound, LIT: Inoue et al. (2026), Table 3 (p. 7), Model 2: Event T22 +15.74 min vs T23
#   for sWBGT 22.2 vs 11.2 C (Methods p. 4) -> 15.74 / 11.0 / 223.3 min (T23 mean, Table 1 p. 5)
#   = 0.0064 per C. Cool range only; T22 -> H23 (22.2 -> 31.5 C) gives (41.42 - 15.74) / 9.3 /
#   233.8 = 0.0118 per C.
# Upper bound, LIT: Tan et al. (2022), Abstract p. 373 and Table 2 p. 381: +559 s per +1.5 C Twb.
#   FLAG: the per-degree % needs a mean finish time the text does not give, and the 559 s compares
#   the 0400 races (2017-18) with the 1800 race (2019), so it includes a time-of-day effect.
# Applying a Twb- or sWBGT-based slope to WBGT is own design.
HEAT_PACE_COEF = 0.010
EV5_COEFS = (0.003, 0.006, 0.010, 0.019)  # EV5 sensitivity set (brief Section 9)
#   0.003 elite floor, LIT: Mantzios et al. (2022), Results p. 157: elite races, 0.4% +/- 0.4% per
#   1 C WBGT increase across events, marathon 0.2%.
PACE_ADJUST_MAX_LEVEL = 3  # W7 applies when the window level <= L3. DEFINITION (brief W7)
# W7 message: "Slow down to ..." only if the adjusted pace is more than this slower; paces are
# shown to whole seconds, so a smaller change would display as no change. DEFINITION
PACE_CHANGE_DISPLAY_MIN_S = 0.5
EFFORT_MODE_MIN_LEVEL = 4  # W8 effort mode from L4 (WBGT >= 28). OWN DESIGN (E-7);
#   support: W4 table ("above 28 ... endurance races should be avoided"); American College of
#   Sports Medicine (1975) / NCAA rule, no races > 16 km above WBGT 28 C, LIT: as cited in Ely et
#   al. (2007), Discussion p. 491 (secondary).
SAFETY_SWAP_MIN_LEVEL = 4  # W10 fires at a planned-time level >= L4. DEFINITION (brief W10)
SWAP_MOVE_MAX_LEVEL = 3  # W10 option 1 only if the W9 window is <= L3. DEFINITION (brief W10)
DANGER_LEVEL = 5  # W10: no outdoor run at that time; HEAT_DANGER. DEFINITION (brief W10)
ALLOWED_RUN_HOURS = (5, 21)  # W9: start times on the hour from 05:00 to 21:00 inclusive. OWN DESIGN (E-8)
BEST_TIME_MIN_GAIN = 1.0  # W9: show a better time only if its WBGT mean is >= 1.0 C lower. OWN DESIGN (E-8)
#   W9 support, LIT: Vandelanotte et al. (2026), Results p. 12: a better start time cut cumulative
#   heat exposure by 26-35%, more than the route change (16.5%); 100-km hiking event, Belgium.

# --- W13 (Component 3 messages) ---------------------------------------------------------------
HEAT_MSG_MIN_LEVEL = 3  # W13: a flagged run counts as hot at level >= L3. DEFINITION (brief W13)

# --- imported, never duplicated ----------------------------------------------------------------
ZONE_RPE_RANGE = c2.ZONE_RPE_RANGE  # W8 effort targets. FROM COMPONENT 2
