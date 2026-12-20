"""Driver checks: numbers calculated from official data that explain what's behind a headline.
They don't judge the claim; they put related figures next to it."""
import re

from src.mospi import (BASE_YEAR, MONTHS, cpi_inflation, parse_quarter, plfs_value,
                       quarter_months, quarterly_growth)


def _prev_year(fy: str) -> str:
    """'2026-27' -> '2025-26'"""
    start = int(fy[:4]) - 1
    return f"{start}-{str(start + 1)[2:]}"


def _row(rows, year, quarter, industry_total=False):
    for r in rows:
        if r.get("year") != year or r.get("quarter") != quarter:
            continue
        ind = r.get("industry")
        if not industry_total or (ind and "total" in ind.lower()):
            return r
    return None


def gdp_drivers(period: str) -> list[dict]:
    """Driver checks for a quarterly GDP/GVA claim, e.g. period 'Q2 of FY 2026-27'."""
    parsed = parse_quarter(period)
    if not parsed:
        return []
    year, q = parsed
    years = f"{_prev_year(year)},{year}"
    try:
        gdp = quarterly_growth("22", years)
        gva = quarterly_growth("21", years)
    except Exception:
        return []  # official data unavailable: show no drivers rather than crash

    out = []
    now, last = _row(gdp, year, q), _row(gdp, _prev_year(year), q)
    if not now:
        return []
    real, nominal = float(now["constant_price"]), float(now["current_price"])

    # 1. gap: nominal minus real = implied GDP deflator (price rise across the whole economy)
    out.append({
        "label": "Real vs nominal growth",
        "value": f"real {real}%, nominal {nominal}% (gap {nominal - real:.1f} pts)",
        "note": "The gap is the implied price rise across the economy (the GDP deflator). "
                "A small gap makes real growth look stronger relative to rupee incomes; a large gap does the reverse.",
    })

    # 1b. compare the deflator with consumer inflation (CPI) for the same months
    try:
        cal_year, months = quarter_months(year, q)
        cpi = cpi_inflation(cal_year, months)
    except Exception:
        cpi = None
    if cpi is not None:
        deflator = nominal - real
        span = f"{MONTHS[months[0] - 1][:3]}-{MONTHS[months[-1] - 1][:3]} {cal_year}"
        out.append({
            "label": "Economy-wide prices vs consumer prices",
            "value": f"GDP deflator {deflator:.1f}% vs CPI inflation {cpi}% ({span} average)",
            "note": "The deflator covers everything produced (including investment and exports); CPI tracks what households buy. "
                    + ("When the deflator is well below CPI, real GDP growth can look stronger than households' experience of prices."
                       if deflator < cpi - 1 else
                       "When the deflator is well above CPI, real GDP growth can look weaker than households' experience of prices."
                       if deflator > cpi + 1 else
                       "Here the two are close, so this doesn't distort the real growth figure much."),
            "source": "MoSPI CPI, base year 2024",
        })

    # 2. base effect: same quarter one year earlier
    if last:
        prev = float(last["constant_price"])
        if prev < real - 1:
            verdict = "Last year's quarter was weaker, so part of this year's growth may be a base effect."
        elif prev > real:
            verdict = "Last year's quarter was stronger, so this growth is not flattered by a weak base."
        else:
            verdict = "Similar growth a year ago, so the base effect is small."
        out.append({
            "label": "Same quarter last year (base effect)",
            "value": f"{prev}% real growth in {q} {_prev_year(year)}",
            "note": verdict,
        })

    # 3. gap: GDP growth minus GVA growth = effect of net taxes
    gva_total = _row(gva, year, q, industry_total=True)
    if gva_total:
        g = float(gva_total["constant_price"])
        out.append({
            "label": "GDP growth vs GVA growth",
            "value": f"GDP {real}% vs GVA {g}% (gap {real - g:+.1f} pts)",
            "note": "GVA measures production; GDP adds net taxes on products. "
                    "A positive gap means taxes, not only production, lifted the headline.",
        })

    # 4. sectors: fastest and slowest growing (growth, not contribution)
    sectors = [r for r in gva if r.get("year") == year and r.get("quarter") == q
               and r.get("industry") and "total" not in r["industry"].lower()]
    if sectors:
        ranked = sorted(sectors, key=lambda r: float(r["constant_price"]), reverse=True)
        top = ", ".join(f"{r['industry']} {r['constant_price']}%" for r in ranked[:2])
        bottom = ", ".join(f"{r['industry']} {r['constant_price']}%" for r in ranked[-2:])
        out.append({
            "label": "Fastest and slowest sectors (real GVA growth)",
            "value": f"fastest: {top} | slowest: {bottom}",
            "note": "Growth rates, not contributions: a large sector growing slowly can add more to GDP than a small one growing fast.",
        })

    for d in out:
        d.setdefault("source", f"MoSPI National Accounts, base year {BASE_YEAR}")
    return out


def parse_month(period: str):
    """'September 2026' / 'Sep 2026' / 'Sept. 2026' -> (2026, 9)."""
    if not period:
        return None
    m = re.search(r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s*(20\d\d)", period, re.I)
    if not m:
        return None
    month = [x[:3].lower() for x in MONTHS].index(m.group(1).lower()) + 1
    return int(m.group(2)), month


def inflation_drivers(period: str) -> list[dict]:
    """Driver checks for a monthly CPI inflation claim, e.g. period 'September 2026'."""
    parsed = parse_month(period)
    if not parsed:
        return []
    year, month = parsed
    try:
        general = cpi_inflation(year, [month])
        food = cpi_inflation(year, [month], division="Food and beverages")
        rural = cpi_inflation(year, [month], sector="Rural")
        urban = cpi_inflation(year, [month], sector="Urban")
        last = cpi_inflation(year - 1, [month])
    except Exception:
        return []
    if general is None:
        return []
    name = f"{MONTHS[month - 1]} {year}"
    out = []
    if food is not None:
        out.append({"label": "Food vs overall inflation",
                    "value": f"food {food}% vs overall {general}% ({name})",
                    "note": "Food prices weigh most on poorer households; a big gap means the headline hides what they face."})
    if rural is not None and urban is not None:
        out.append({"label": "Rural vs urban inflation",
                    "value": f"rural {rural}% vs urban {urban}% ({name})",
                    "note": "The all-India figure averages the two; one group can face noticeably higher price rises."})
    if last is not None:
        verdict = ("Inflation was lower a year ago, so a low base may be pushing today's figure up."
                   if last < general - 1 else
                   "Inflation was higher a year ago, so a high base may be pulling today's figure down."
                   if last > general + 1 else
                   "Similar inflation a year ago, so the base effect is small.")
        out.append({"label": "Same month last year (base effect)",
                    "value": f"{last}% in {MONTHS[month - 1]} {year - 1}", "note": verdict})
    for d in out:
        d["source"] = "MoSPI CPI, base year 2024"
    return out


def _prev_month(year: int, month: int):
    return (year - 1, 12) if month == 1 else (year, month - 1)


def unemployment_drivers(period: str) -> list[dict]:
    """Driver checks for a monthly unemployment claim, e.g. period 'November 2026'."""
    parsed = parse_month(period)
    if not parsed:
        return []
    year, month = parsed
    py, pm = _prev_month(year, month)
    try:
        ur = plfs_value("ur", year, month)
        youth = plfs_value("ur", year, month, age="15-29 years")
        urban = plfs_value("ur", year, month, sector="urban")
        rural = plfs_value("ur", year, month, sector="rural")
        ur_prev = plfs_value("ur", py, pm)
        lfpr, lfpr_prev = plfs_value("lfpr", year, month), plfs_value("lfpr", py, pm)
        wpr, wpr_prev = plfs_value("wpr", year, month), plfs_value("wpr", py, pm)
    except Exception:
        return []
    if ur is None:
        return []
    name, prev_name = f"{MONTHS[month - 1]} {year}", f"{MONTHS[pm - 1]} {py}"
    out = []
    if youth is not None:
        out.append({"label": "Youth (15-29) vs overall unemployment",
                    "value": f"youth {youth}% vs overall {ur}% ({name})",
                    "note": "Youth unemployment is usually far higher than the overall rate; a headline about one says little about the other."})
    if urban is not None and rural is not None:
        out.append({"label": "Urban vs rural unemployment",
                    "value": f"urban {urban}% vs rural {rural}% ({name})",
                    "note": "The all-India rate averages the two; rural work includes much farm and self-employment."})
    if None not in (ur_prev, lfpr, lfpr_prev, wpr, wpr_prev):
        if ur < ur_prev:
            verdict = ("Unemployment fell and a larger share of people are working: a genuine improvement."
                       if wpr > wpr_prev else
                       "Unemployment fell partly because fewer people were in the labour force (working or looking)."
                       if lfpr < lfpr_prev else
                       "Unemployment fell, but the share of people working didn't rise.")
        elif ur > ur_prev:
            verdict = ("Unemployment rose partly because more people started looking for work."
                       if lfpr > lfpr_prev else
                       "Unemployment rose without more people joining the labour force.")
        else:
            verdict = "Little change in unemployment from the previous month."
        out.append({"label": "Participation alongside unemployment",
                    "value": (f"unemployment {ur_prev}% -> {ur}%, participation (LFPR) {lfpr_prev}% -> {lfpr}%, "
                              f"share working (WPR) {wpr_prev}% -> {wpr}% ({prev_name} -> {name})"),
                    "note": verdict})
    for d in out:
        d["source"] = "MoSPI PLFS monthly bulletin (current weekly status, age 15+)"
    return out


def _cpi_for_period(period: str):
    """Average CPI inflation for a month, a fiscal quarter, or a fiscal year. (None, None) if unknown."""
    if not period:
        return None, None
    pm = parse_month(period)
    if pm:
        y, m = pm
        return cpi_inflation(y, [m]), f"{MONTHS[m - 1]} {y}"
    pq = parse_quarter(period)
    if pq:
        fy, q = pq
        y, months = quarter_months(fy, q)
        return cpi_inflation(y, months), f"{q} {fy}"
    fy = re.search(r"(20\d\d)\s*[-–/]\s*(\d\d)", period)
    if fy:
        start = int(fy.group(1))
        a = cpi_inflation(start, list(range(4, 13)))      # April-December
        b = cpi_inflation(start + 1, [1, 2, 3])          # January-March
        if a is not None and b is not None:
            return round((a * 9 + b * 3) / 12, 2), f"FY {start}-{fy.group(2)}"
    return None, None


def real_growth_driver(claim) -> list[dict]:
    """For a rupee figure that grew by X%: the growth after removing consumer inflation."""
    from src.mospi import _first_percent
    from src.red_flags import MONEY

    if claim.money_nominal_or_real == "real":
        return []  # already inflation-adjusted
    change = _first_percent(claim.change)
    if change is None or not MONEY.search(claim.sentence or ""):
        return []
    try:
        cpi, span = _cpi_for_period(claim.period)
    except Exception:
        return []
    if cpi is None:
        return []
    real = ((1 + change / 100) / (1 + cpi / 100) - 1) * 100
    return [{
        "label": "Growth after inflation",
        "value": f"{change}% in rupees is about {real:.1f}% after consumer inflation ({cpi}% CPI, {span})",
        "note": "Rupee figures rise partly because prices rise; the after-inflation figure shows the change in real terms.",
        "source": "MoSPI CPI, base year 2024",
    }]


def drivers_for(claim) -> list[dict]:
    """Run the driver checks that fit this claim's metric."""
    from src.context import find_card

    card = find_card(f"{claim.metric} {claim.sentence}")
    card_id = card["id"] if card else None
    if card_id == "gdp_growth":
        return gdp_drivers(claim.period)
    if card_id == "inflation":
        return inflation_drivers(claim.period)
    if card_id == "unemployment":
        return unemployment_drivers(claim.period)
    if card_id == "poverty":
        return []
    # any other rupee figure that grew by X% (GST, budgets, wages, scheme payouts...)
    return real_growth_driver(claim)