"""Official Indian statistics from MoSPI's MCP server (eSankhyiki).
Used to check quarterly GDP / GVA growth claims against the government's own figures."""
import asyncio
import json
import re
from functools import lru_cache

from mcp import ClientSession

try:
    from mcp.client.streamable_http import streamablehttp_client as http_client
except ImportError:  # newer mcp versions renamed it
    from mcp.client.streamable_http import streamable_http_client as http_client

URL = "https://mcp.mospi.gov.in"
QUERY = "stat-context-checker: verify growth figures quoted in news"
BASE_YEAR = "2022-23"   # India's new GDP series (released Feb 2026)
TOLERANCE = 0.15        # MoSPI publishes 1 decimal; allow rounding differences

GROWTH_INDICATORS = {"gdp": ("22", "GDP growth"), "gva": ("21", "GVA growth")}

# sector words in a claim -> the start of MoSPI's industry name
SECTORS = [
    (r"agricultur|farm|livestock|fish", "Agriculture"),
    (r"mining|quarr", "Mining"),
    (r"manufactur", "Manufacturing"),
    (r"electricit|utilit|gas|water supply", "Electricity"),
    (r"construction", "Construction"),
    (r"trade|hotel|transport|communication", "Trade"),
    (r"financ|real estate|professional", "Financial"),
    (r"public admin|defence|defense", "Public Administration"),
]


# groups of sectors that MoSPI doesn't publish as a single row
AGGREGATES = r"primary|secondary|tertiary|industr|services sector|sector"


def pick_row(rows, year, quarter, metric):
    """The sector's row if the claim names a sector, the total if it's about all of GVA,
    and None if it's about a group of sectors MoSPI doesn't publish (e.g. 'secondary sector')."""
    rows = [r for r in rows if r.get("year") == year and r.get("quarter") == quarter]
    sector = next((name for pattern, name in SECTORS if re.search(pattern, metric, re.I)), None)
    if sector is None and re.search(AGGREGATES, metric, re.I):
        return None
    for r in rows:
        industry = r.get("industry")
        if sector:
            if industry and industry.startswith(sector):
                return r
        elif not industry or "total" in industry.lower():
            return r
    return None

async def _call_async(tool: str, args: dict) -> dict:
    async with http_client(URL) as (read, write, *_):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.call_tool(tool, {**args, "user_query": QUERY})
            return json.loads("".join(getattr(p, "text", "") for p in res.content))


def _call(tool: str, args: dict) -> dict:
    return asyncio.run(_call_async(tool, args))


@lru_cache
def quarterly_growth(indicator_code: str, years: str) -> tuple:
    """Rows like {'year': '2026-27', 'quarter': 'Q2', 'constant_price': '7.9', 'current_price': '12.5'}.
    Cached, so one article with many claims makes one request."""
    data = _call("get_data", {"dataset": "NAS", "filters": {
        "base_year": BASE_YEAR, "series": "Current", "frequency_code": "Quarterly",
        "indicator_code": indicator_code, "year": years, "Format": "JSON", "limit": "100"}})
    return tuple(data.get("data", []))


def parse_quarter(period: str):
    """'Q2 of FY 2026-27' -> ('2026-27', 'Q2');  'Q2 FY27' -> ('2026-27', 'Q2')."""
    if not period:
        return None
    q = re.search(r"\bQ([1-4])\b", period, re.I)
    if not q:
        return None
    fy = re.search(r"(20\d\d)\s*[-–/]\s*(\d\d)", period)
    if fy:
        year = f"{fy.group(1)}-{fy.group(2)}"
    else:
        short = re.search(r"\bFY\s?'?(\d\d)\b", period, re.I)
        if not short:
            return None
        end = int(short.group(1))
        year = f"20{end - 1:02d}-{end:02d}"
    return year, f"Q{q.group(1)}"


def _first_percent(text: str):
    m = re.search(r"-?\d+(?:\.\d+)?(?=\s*(%|per\s?cent|percent))", text or "", re.I)
    return float(m.group()) if m else None


def check_against_mospi(claim) -> dict | None:
    """Check a quarterly GDP/GVA growth claim against MoSPI. None if it isn't one."""
    metric = (claim.metric or "").lower()
    key = "gva" if "gva" in metric or "value added" in metric else "gdp" if "gdp" in metric else None
    if not key:
        return None
    parsed = parse_quarter(claim.period)
    number = _first_percent(claim.change) if claim.change else _first_percent(claim.value)
    if not parsed or number is None:
        return None

    year, quarter = parsed
    code, name = GROWTH_INDICATORS[key]
    try:
        rows = quarterly_growth(code, year)
    except Exception as e:  # network or server problem: skip the check, don't crash the app
        return {"status": "unavailable", "note": f"MoSPI data couldn't be fetched ({e.__class__.__name__})."}

    row = pick_row(rows, year, quarter, metric)
    if row is None:
        return {"status": "unavailable", "note": f"MoSPI has no {name} figure for {quarter} {year} yet."}
    if row.get("industry") and "total" not in row["industry"].lower():
        name = f"{row['industry']} GVA growth"  # name the sector in the note

    real, nominal = float(row["constant_price"]), float(row["current_price"])
    use_nominal = claim.money_nominal_or_real == "nominal"
    official = nominal if use_nominal else real
    kind = "nominal (current prices)" if use_nominal else "real (constant prices)"
    status = "matches" if abs(number - official) <= TOLERANCE else "differs"
    return {
        "status": status,
        "official": official,
        "claimed": number,
        "note": (f"Claim says {number}%; MoSPI's {kind} {name} for {quarter} {year} is {official}% "
                 f"(base year {BASE_YEAR})."),
        "context": f"Real growth {real}% vs nominal {nominal}%: the gap ({nominal - real:.1f} pts) is roughly inflation.",
    }


# ---------------- CPI (consumer inflation), base year 2024 ----------------

CPI_BASE_YEAR = "2024"
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
# fiscal quarter -> (calendar months, years to add to the FY's start year)
QUARTER_MONTHS = {"Q1": ([4, 5, 6], 0), "Q2": ([7, 8, 9], 0),
                  "Q3": ([10, 11, 12], 0), "Q4": ([1, 2, 3], 1)}


def quarter_months(fy: str, quarter: str):
    """('2026-27', 'Q2') -> (2026, [7, 8, 9]);  ('2026-27', 'Q4') -> (2027, [1, 2, 3])."""
    months, offset = QUARTER_MONTHS[quarter]
    return int(fy[:4]) + offset, months


@lru_cache
def cpi_rows(year: int, months: str) -> tuple:
    """All-India CPI rows (rural, urban, combined; general and food) for the given months.
    Only top-level rows are kept (no sub-groups or items). Cached."""
    rows, page = [], 1
    while True:
        data = _call("get_data", {"dataset": "CPI", "filters": {
            "base_year": CPI_BASE_YEAR, "series": "Current", "year": str(year),
            "month_code": months, "state_code": "1", "sector_code": "1,2,3",
            "division_code": "0,1", "Format": "JSON", "limit": "100", "page": str(page)}})
        rows += [r for r in data.get("data", []) if r.get("group") is None]
        pages = (data.get("meta_data") or {}).get("totalPages", 1)
        if page >= pages:
            return tuple(rows)
        page += 1


def cpi_inflation(year: int, months: list[int], sector: str = "Combined",
                  division: str = "CPI (General)") -> float | None:
    """Average year-on-year CPI inflation over the months (None if any month is missing)."""
    rows = cpi_rows(year, ",".join(map(str, months)))
    values = []
    for m in months:
        name = MONTHS[m - 1]
        match = [r for r in rows if r.get("month") == name and r.get("sector") == sector
                 and r.get("division") == division and r.get("inflation") not in (None, "")]
        if not match:
            return None
        values.append(float(match[0]["inflation"]))
    return round(sum(values) / len(values), 2)



# ---------------- PLFS (jobs survey), monthly, All India ----------------

PLFS_INDICATORS = {"lfpr": 1, "wpr": 2, "ur": 3}  # participation, worker ratio, unemployment


@lru_cache
def plfs_rows(indicator: int, year: int, month: int) -> tuple:
    """Monthly PLFS rows for one indicator and month (15+ and 15-29; rural, urban, both). Cached."""
    data = _call("get_data", {"dataset": "PLFS", "filters": {
        "indicator_code": str(indicator), "frequency_code": "3", "year": str(year),
        "month_code": str(month), "state_code": "99", "gender_code": "3",
        "age_code": "1,2", "sector_code": "1,2,3", "limit": "50"}})
    return tuple(data.get("data", []))


def plfs_value(indicator: str, year: int, month: int, age: str = "15 years and above",
               sector: str = "rural + urban") -> float | None:
    """One monthly PLFS figure, e.g. plfs_value('ur', 2026, 11, age='15-29 years', sector='urban')."""
    for r in plfs_rows(PLFS_INDICATORS[indicator], year, month):
        if (r.get("month") == MONTHS[month - 1] and r.get("AgeGroup") == age
                and r.get("sector") == sector and r.get("value") not in (None, "")):
            return float(r["value"])
    return None