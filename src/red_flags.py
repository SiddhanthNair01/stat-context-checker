import re
from dataclasses import dataclass

from src.structure import Claim, value_is_grounded

VAGUE = re.compile(r"\b(record|historic|massive|surge|unprecedented|significant|sharp|dramatic)\b", re.I)
# metrics whose meaning depends on a definition or threshold (GDP/GVA have standard official definitions)
DEFINED_METRICS = re.compile(r"poverty|unemploy|inflation|middle class|literacy", re.I)
# money only (crore/lakh/million are also used for counts of people, so they don't count)
MONEY = re.compile(r"₹|\$|\b(rs\.?|rupees?|inr|usd)\b", re.I)
# time words in the sentence count as a stated period even if the extraction missed them
PERIOD_WORDS = re.compile(
    r"\b(19|20)\d\d\b|\bq[1-4]\b|\bh[12]\b|\bfy\s?'?\d\d|quarter|first half|second half|"
    r"\b(jan(uary)?|feb(ruary)?|march|april|may|june|july|aug(ust)?|sept?(ember)?|oct(ober)?|nov(ember)?|dec(ember)?)\b|"
    r"year-on-year|y-o-y|\byoy\b|year ago|last year|previous year|this year|the month|annual|monthly|"
    r"fiscal|financial year", re.I)
# shares measured by count (how many items) vs by value (how much money)
SHARE_BY_COUNT = re.compile(r"line|item|product|good|categor|number|count", re.I)
SHARE_BY_VALUE = re.compile(r"value|worth|\$|₹|rs\.?|rupee|dollar", re.I)
UNITS = {"lakh crore": 1e12, "crore": 1e7, "lakh": 1e5, "billion": 1e9, "million": 1e6, "trillion": 1e12}


@dataclass
class Flag:
    code: str       # short id, e.g. "no_base_value"
    message: str    # what's missing, in plain English
    question: str   # what a reader should ask


def _amount(text):
    """'Rs 1,51,850 crore' -> 1.5185e12;  '894.22 lakh hectares' -> 8.9422e7. None if not an amount."""
    if not text or "%" in text or re.search(r"per ?cent|bps|basis point", text, re.I):
        return None  # rates and percentages: not an amount
    m = re.search(r"(-?\d[\d,]*(?:\.\d+)?)\s*(lakh crore|crore|lakh|billion|million|trillion)?", text, re.I)
    if not m:
        return None
    return float(m.group(1).replace(",", "")) * UNITS.get((m.group(2) or "").lower(), 1)


def calculation_error(c: Claim) -> bool:
    """True if value, base and % change are all given and the arithmetic doesn't add up."""
    stated = re.search(r"-?\d+(?:\.\d+)?(?=\s*(%|per ?cent))", c.change or "", re.I)
    new, old = _amount(c.value), _amount(c.base_value)
    if not stated or new is None or not old:
        return False
    computed = (new - old) / old * 100
    stated = abs(float(stated.group()))
    return abs(abs(computed) - stated) > max(1.0, 0.1 * stated)


def check(c: Claim) -> list[Flag]:
    flags = []

    # 1. A change with no starting point ("rose 40%" - from what?)
    if c.percent_change_only or (c.change and not c.base_value):
        flags.append(Flag("no_base_value",
                          "A change is given without the starting number.",
                          "What was the starting value? A big % of a small number can be tiny."))

    # 2. No time period (in the sentence itself)
    if not c.period and not PERIOD_WORDS.search(c.sentence or ""):
        flags.append(Flag("no_period", "No time period is stated.", "Compared with when?"))

    # 3. No named source (in the sentence or the article)
    if not c.cited_source:
        flags.append(Flag("no_source", "The number has no named source.",
                          "Who measured this, and how?"))

    # 4. A metric that depends on a definition, with none given
    if DEFINED_METRICS.search(c.metric) and not c.definition:
        flags.append(Flag("no_definition",
                          "This metric depends on a definition or threshold, and none is stated.",
                          "What definition or threshold was used, and who set it?"))

    # 5. Money, but unclear whether adjusted for inflation
    if MONEY.search(c.sentence) and c.money_nominal_or_real is None:
        flags.append(Flag("nominal_money",
                          "It's unclear whether these money values are adjusted for inflation.",
                          "Is this in real (inflation-adjusted) terms?"))

    # 6. Credit given to a policy, person or organisation
    if c.causal_claim:
        flags.append(Flag("causal_credit", f"Credit is given to: {c.causal_claim}.",
                          "What else changed in the same period?"))

    # 7. Emotive words
    if VAGUE.search(c.sentence):
        flags.append(Flag("vague_language", "Emotive wording frames the number.",
                          "Would the plain number sound as dramatic?"))

    # 8. An estimate or forecast presented alongside measured figures
    if c.is_estimate:
        flags.append(Flag("is_estimate", "This is an estimate, forecast or stated plan, not a measured figure.",
                          "Who made it, and what happened to similar estimates or plans before?"))

    # 9. The arithmetic doesn't add up
    if calculation_error(c):
        flags.append(Flag("calculation_error",
                          f"The stated change ({c.change}) doesn't match going from {c.base_value} to {c.value}.",
                          "Which number is right?"))

    # 10. A share that doesn't say what it is a share of ("97.77%" of lines, or of trade value?)
    if c.is_share and not c.share_of:
        flags.append(Flag("unclear_share", "The percentage doesn't say what it is a share of.",
                          "Share of what: the number of items, or their value?"))

    # 11. Gemini's number isn't in the sentence
    if not value_is_grounded(c):
        flags.append(Flag("ungrounded_value", "The extracted number isn't in the sentence.",
                          "Check the extraction manually."))

    return flags


def share_basis(share_of):
    """'tariff lines' -> 'count';  'trade value' -> 'value';  anything else -> None."""
    if not share_of:
        return None
    if SHARE_BY_VALUE.search(share_of):
        return "value"  # checked first: "value of goods" is by value
    if SHARE_BY_COUNT.search(share_of):
        return "count"
    return None


def mixed_shares(claims) -> bool:
    """True if the article gives some shares by count and others by value (easy to read as the same thing)."""
    bases = {share_basis(c.share_of) for c in claims if c.is_share}
    return {"count", "value"} <= bases
