"""Every Heat Engine number, tagged (brief Section 2).

Tags: LIT (only Section 11 sources), OWN DESIGN (E-n, listed in ASSUMPTIONS.md),
DEFINITION, FROM COMPONENT 2 / FROM COMPONENT 3 (imported, never duplicated).

VERIFICATION STATUS (Romaniszyn rule, CLAUDE.md): none of the Section 11 papers is in the
corpus yet, so every literature number is tagged "LIT (UNVERIFIED: ...)". It must be checked
against the paper (page / table) before it is cited in the thesis.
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
USUAL_RUN_TIME_DEFAULT = "06:30"  # brief 3.1 default. UI DEFAULT

# --- WBGT (W3) ----------------------------------------------------------------------------
# Liljegren method via pywbgt (Wodzicki, GPL-3.0); LIT (UNVERIFIED: Kong & Huber, 2022) for
# preferring Liljegren over simplified WBGT; Liljegren et al. (2008) only "as cited in Kong &
# Huber, 2022". The library's own wind height conversion, stability class and minimum wind
# speed defaults are used (brief W3: "use the library's own ... handling").
WIND_HEIGHT_M = 10.0  # DEFINITION: Open-Meteo wind_speed_10m is measured at 10 m
RADIATION_AVG_MIN = 60.0  # DEFINITION: Open-Meteo radiation = mean of the preceding hour (pywbgt "avg")

# --- heat levels (W4) ---------------------------------------------------------------------
# Lower bound inclusive: L1 < 21; L2 21-<25; L3 25-<28; L4 28-<31; L5 >= 31.
# LIT (UNVERIFIED: Japan Sports Association, 2019, via the Japan Ministry of the Environment
# heat-illness site) for the four cut-offs and the labels; LIT (UNVERIFIED: Racinais et al.,
# 2023) for the colour-coded 1-5 format only.
LEVEL_BOUNDS = (21.0, 25.0, 28.0, 31.0)
LEVEL_LABELS = {1: "Almost safe", 2: "Caution", 3: "Warning", 4: "Severe warning", 5: "Danger"}
LEVEL_COLOURS = {1: "#2b83ba", 2: "#a6d96a", 3: "#fdd835", 4: "#fb8c00", 5: "#d7191c"}  # DEFINITION (UI)

# --- personal baseline (W6) -----------------------------------------------------------------
BASELINE_DAYS = 30  # median WBGT at the usual run time over the past 30 days. OWN DESIGN (E-4)

# --- advice (W7-W10) ------------------------------------------------------------------------
# W7: pace_adj = pace x (1 + HEAT_PACE_COEF x max(0, WBGT_mean - baseline)).
# Placeholder inside the recreational range 0.006 (LIT (UNVERIFIED: Inoue et al., 2026), Naji's
# own per-degree calculation) to 0.019 (LIT (UNVERIFIED: Tan et al., 2022), Naji's own
# calculation). Applying a Twb- or sWBGT-based slope to WBGT is own design. OWN DESIGN (E-6)
HEAT_PACE_COEF = 0.010
EV5_COEFS = (0.003, 0.006, 0.010, 0.019)  # EV5 sensitivity set; 0.003 = LIT (UNVERIFIED: Mantzios et al., 2022), elite floor
PACE_ADJUST_MAX_LEVEL = 3  # W7 applies when the window level <= L3. DEFINITION (brief W7)
EFFORT_MODE_MIN_LEVEL = 4  # W8 effort mode from L4 (WBGT >= 28). OWN DESIGN (E-7);
#   support: NCAA/ACSM (1975) rule, LIT (UNVERIFIED: as cited in Ely et al., 2007)
SAFETY_SWAP_MIN_LEVEL = 4  # W10 fires at a planned-time level >= L4. DEFINITION (brief W10)
SWAP_MOVE_MAX_LEVEL = 3  # W10 option 1 only if the W9 window is <= L3. DEFINITION (brief W10)
DANGER_LEVEL = 5  # W10: no outdoor run at that time; HEAT_DANGER. DEFINITION (brief W10)
ALLOWED_RUN_HOURS = (5, 21)  # W9: start times on the hour from 05:00 to 21:00 inclusive. OWN DESIGN (E-8)
BEST_TIME_MIN_GAIN = 1.0  # W9: show a better time only if its WBGT mean is >= 1.0 C lower. OWN DESIGN (E-8)
#   W9 start time is the strongest lever on heat exposure: LIT (UNVERIFIED: Vandelanotte et al., 2026)

# --- W13 (Component 3 messages) ---------------------------------------------------------------
HEAT_MSG_MIN_LEVEL = 3  # W13: a flagged run counts as hot at level >= L3. DEFINITION (brief W13)

# --- imported, never duplicated ----------------------------------------------------------------
ZONE_RPE_RANGE = c2.ZONE_RPE_RANGE  # W8 effort targets. FROM COMPONENT 2
