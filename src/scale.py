"""'For scale': puts a big money figure next to the size of India's economy or trade (World Bank).
e.g. '$500 billion over five years' -> about $100 billion a year, compared with India's annual imports."""
import re

from src.official_data import wb_series
from src.red_flags import _amount

REFERENCES = {  # World Bank series, current US$
    "imports": ("NE.IMP.GNFS.CD", "India's total imports of goods and services"),
    "exports": ("NE.EXP.GNFS.CD", "India's total exports of goods and services"),
    "gdp": ("NY.GDP.MKTP.CD", "India's GDP"),
}
FX = "PA.NUS.FCRF"  # official exchange rate, rupees per US$ (annual average)
DOLLARS = re.compile(r"\$|\busd\b|dollar", re.I)
RUPEES = re.compile(r"₹|\brs\.?|\brupees?\b|\binr\b", re.I)
# figures that already ARE the economy's size: comparing them with GDP says nothing new
SKIP_METRICS = re.compile(r"\bgdp\b|\bgva\b|gross value|national income|output", re.I)
MIN_USD = 1e9  # only sizeable amounts (a billion dollars a year or more)


def usd(text: str, fx: float):
    """'$500 billion' -> 5e11; 'Rs 9.54 lakh crore' -> 9.54e12 / fx. None if not money."""
    amount = _amount(text)
    if amount is None:
        return None
    if DOLLARS.search(text):
        return amount
    if RUPEES.search(text):
        return amount / fx
    return None


def money(x: float) -> str:
    return f"${x / 1e12:.2f} trillion" if x >= 1e12 else f"${x / 1e9:.0f} billion"


def reference_for(claim) -> str:
    words = f"{claim.metric} {claim.sentence}"
    if re.search(r"import|purchas|\bbuy", words, re.I):
        return "imports"
    if re.search(r"export", words, re.I):
        return "exports"
    return "gdp"


def scale_note(claim) -> dict | None:
    """A neutral 'for scale' comparison, or None if the claim isn't a big money amount."""
    if claim.is_share or SKIP_METRICS.search(claim.metric or ""):
        return None
    if claim.economy and not re.search(r"india", claim.economy, re.I):
        return None  # e.g. Canada's import market: comparing it with India's economy means nothing
    if re.search(r"\bmarket\b", claim.metric or "", re.I):
        return None  # "a USD 21.67 billion market" is usually a foreign market's size, not India's money
    fx_series = wb_series(FX)
    if not fx_series:
        return None
    total_usd = usd(claim.value or "", fx_series[max(fx_series)])
    if total_usd is None:
        return None
    years = claim.spread_over_years if claim.spread_over_years and claim.spread_over_years > 1 else None
    per_year = total_usd / years if years else total_usd
    if per_year < MIN_USD:
        return None

    key = reference_for(claim)
    code, name = REFERENCES[key]
    series = wb_series(code)
    if not series:
        return None
    year = max(series)
    share = per_year / series[year] * 100
    start = f"{money(total_usd)} over {years:g} years is about {money(per_year)} a year: " if years else \
            f"{money(total_usd)} is "
    text = f"{start}about {share:.1f}% of {name} in {year} ({money(series[year])})."
    if RUPEES.search(claim.value or ""):
        text += f" Converted at {fx_series[max(fx_series)]:.1f} rupees per dollar."
    return {"text": text, "source": "World Bank"}
