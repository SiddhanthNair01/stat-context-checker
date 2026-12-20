"""Driver checks: numbers calculated from official data that explain what's behind a headline.
They don't judge the claim; they put related figures next to it."""
import re

from src.mospi import (BASE_YEAR, MONTHS, cpi_inflation, parse_quarter,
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


def drivers_for(claim) -> list[dict]:
    """Run the driver checks that fit this claim's metric (none if no checks exist yet)."""
    from src.context import find_card

    card = find_card(f"{claim.metric} {claim.sentence}")
    if card is None:
        return []
    if card["id"] == "gdp_growth":
        return gdp_drivers(claim.period)
    if card["id"] == "inflation":
        return inflation_drivers(claim.period)
    return []