"""Official statistics to check news numbers against."""
import re
from functools import lru_cache

import wbgapi as wb

# World Bank indicator codes for India's most-quoted numbers
WB_INDICATORS = {
    "gdp_growth": ("NY.GDP.MKTP.KD.ZG", "GDP growth (annual %)"),
    "inflation": ("FP.CPI.TOTL.ZG", "Inflation, consumer prices (annual %)"),
    "unemployment": ("SL.UEM.TOTL.ZS", "Unemployment (% of labour force, ILO estimate)"),
    "poverty": ("SI.POV.DDAY", "Extreme poverty (% of population, international line)"),
    "gdp_per_capita": ("NY.GDP.PCAP.KD", "GDP per person (constant US$)"),
}

@lru_cache
def wb_series(code: str, country: str = "IND", start: int = 2000) -> dict[int, float]:
    """Year -> value for one World Bank indicator, oldest first."""
    out = {}
    for row in wb.data.fetch(code, economy=country, time="all"):
        year = int(row["time"][2:])  # "YR2023" -> 2023
        if row["value"] is not None and year >= start:
            out[year] = round(row["value"], 2)
    return dict(sorted(out.items()))


# ---- matching a claim to an official series ----

# which indicator a claim is about (checked in this order)
METRIC_KEYWORDS = [
    ("poverty", r"poverty"),
    ("unemployment", r"unemploy|jobless"),
    ("inflation", r"inflation|\bcpi\b|consumer price"),
    ("gdp_growth", r"\bgdp\b|economic growth"),
]
SUB_YEAR = re.compile(r"\bq[1-4]\b|quarter|\bh[12]\b|half|month|week|"
                      r"jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec", re.I)
TOLERANCE = 0.3  # percentage points


def which_indicator(metric: str):
    for key, pattern in METRIC_KEYWORDS:
        if re.search(pattern, metric or "", re.I):
            return key
    return None


def claim_year(period: str):
    """'2023' -> 2023; 'FY 2025-26' -> 2025; 'FY26' -> 2025 (FY26 starts in April 2025)."""
    if not period:
        return None
    m = re.search(r"(19|20)\d\d", period)
    if m:
        return int(m.group())
    m = re.search(r"\bFY\s?'?(\d\d)\b", period, re.I)
    if m:
        return 2000 + int(m.group(1)) - 1
    return None


def first_percent(text: str):
    m = re.search(r"-?\d+(?:\.\d+)?(?=\s*(%|per\s?cent|percent))", text or "", re.I)
    return float(m.group()) if m else None


def check_against_world_bank(claim, country: str = "IND") -> dict | None:
    """Compare a structured claim with World Bank data. None if no matching indicator."""
    key = which_indicator(claim.metric)
    if not key:
        return None
    code, name = WB_INDICATORS[key]
    series = wb_series(code, country)
    if not series:
        return None
    latest_year = max(series)
    result = {"indicator": name, "code": code,
              "latest": (latest_year, series[latest_year])}

    # for GDP, the growth rate is usually in `change`; otherwise use `value`
    number = first_percent(claim.change if key == "gdp_growth" and claim.change else claim.value)
    year = claim_year(claim.period)

    if claim.period and SUB_YEAR.search(claim.period):
        result["status"] = "context"
        result["note"] = "Official figure is annual; shown for context, not as a check."
    elif number is None or year is None or year not in series:
        result["status"] = "context"
        result["note"] = "No official figure for the same year; latest shown for context."
    else:
        official = series[year]
        result["official"] = (year, official)
        result["claimed"] = number
        result["status"] = "matches" if abs(number - official) <= TOLERANCE else "differs"
        result["note"] = (f"Claim says {number}%; World Bank says {official}% for {year} "
                          "(India's data is on a fiscal-year basis, so small gaps can be timing).")
    return result