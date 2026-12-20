"""Driver checks: numbers calculated from official data that explain what's behind a headline.
They don't judge the claim; they put related figures next to it."""
from src.mospi import BASE_YEAR, parse_quarter, quarterly_growth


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
        d["source"] = f"MoSPI National Accounts, base year {BASE_YEAR}"
    return out