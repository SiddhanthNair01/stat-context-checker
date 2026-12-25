import re
from functools import lru_cache
from typing import Optional

import spacy
from pydantic import BaseModel

from src.llm import client, MODEL_ID


@lru_cache
def nlp():
    """Load spaCy's English model once and reuse it."""
    return spacy.load("en_core_web_sm")


def sentences(text: str) -> list[str]:
    """Split text into sentences. Splits at line breaks first, so headings
    don't get glued onto the next sentence, and cleans odd spaces like \\xa0."""
    out = []
    for para in text.split("\n"):
        para = re.sub(r"\s+", " ", para).strip()  # \xa0, tabs, double spaces -> one space
        if not para:
            continue
        out += [s.text.strip() for s in nlp()(para).sents if len(s.text.strip()) > 20]
    return out


def is_date_only(sentence: str) -> bool:
    """True if every number in the sentence is part of a date or time.
    e.g. 'The survey ran from 2022 to 2023' -> True (not a real stat claim)
         'Unemployment rose to 17.2% in 2025' -> False (17.2% isn't a date)"""
    if not re.search(r"\d", sentence):
        return False  # no digits at all (e.g. 'two-thirds'), so leave it alone
    leftover = sentence
    for ent in nlp()(sentence).ents:
        if ent.label_ in ("DATE", "TIME"):
            leftover = leftover.replace(ent.text, " ")
    return not re.search(r"\d", leftover)


def drop_date_only(claims: list[str]) -> list[str]:
    return [c for c in claims if not is_date_only(c)]


class Claim(BaseModel):
    claim_id: int                         # which numbered claim this record comes from
    sentence: str
    metric: str                           # what is measured, e.g. "extreme poverty rate"
    value: str                            # the headline number as written
    change: Optional[str]                 # the growth or change, if stated, e.g. "7.8%" or "-5.2%"
    base_value: Optional[str]             # starting value, if stated
    period: Optional[str]                 # e.g. "2011 to 2023"
    unit: Optional[str]                   # %, Rs crore, people...
    definition: Optional[str]             # threshold or definition, e.g. "$3/day 2021 PPP"
    cited_source: Optional[str]           # who produced the number
    causal_claim: Optional[str]           # who or what is credited, if anyone
    percent_change_only: bool             # a % change with no absolute numbers
    money_nominal_or_real: Optional[str]  # "nominal", "real", or null if unclear
    period_from_article: Optional[str] = None  # the period the article makes clear (used for official-data checks)
    is_estimate: bool = False                  # a forecast, projection or estimate, not a measured figure
    is_share: bool = False                     # the number is a share of a total ("97.77% of tariff lines")
    share_of: Optional[str] = None             # what it is a share of, e.g. "tariff lines", "trade value"
    spread_over_years: Optional[float] = None  # an amount spread over several years ("over five years" -> 5)
    economy: Optional[str] = None              # whose economy, market or budget the figure is about ("India", "Canada")


PROMPT = """You extract statistical claims from news. For each claim, fill the schema
using ONLY information stated in the claim or the article context. Use null when
something is not stated. Never guess or add outside knowledge.
- value: the level the number ends at (e.g. "Rs 74.03 lakh crore"); if only a rate is given, the rate.
- change: the growth or change stated (e.g. "7.8%", "-5.2%"), or null.
- base_value: the comparison point the sentence gives: an earlier value ("from Rs 68.67 lakh crore")
  OR an earlier rate it is compared with ("compared with 9.2% in the previous quarter"). Null if none.
- period: the time period as stated IN THE SENTENCE itself; null if the sentence doesn't say.
- period_from_article: the period the article makes clear for this figure, even if the sentence doesn't.
- cited_source: who produced the number. If the sentence doesn't say but the article clearly
  attributes its data (e.g. "according to MoSPI data released on Monday"), use that. Null for
  numbers whose origin isn't given anywhere: estimates, unnamed reports, anonymous sources.
- causal_claim: only when the text credits a policy, scheme, government, person or organisation
  for the change. Neutral explanations (weather, prices, demand) are not causal claims: use null.
  An agreement, law or budget stating its own terms ("under the CEPA, Canada will eliminate
  tariffs on 97% of lines") is not a causal claim either: use null.
- is_estimate: true if the figure is a forecast, projection, expectation, consensus, someone's
  estimate, or a target, pledge or stated plan ("intends to buy", "aims to", "will invest",
  "target of"), rather than a measured, published figure.
  The agreed terms of a deal, law or budget ("Canada will eliminate tariffs on 97.77% of lines")
  are NOT estimates; aims and targets ("aim to double trade to CAD 70 billion by 2030") are.
  Rounding words like "about", "around", "nearly" or "roughly" do NOT make a figure an estimate.
- is_share: true only if the number is a share or proportion of a total ("97.77% of tariff lines",
  "half of households", "45% of exports"). False for growth rates, changes, and standard rates
  like inflation, unemployment, interest or tax rates.
- share_of: for a share, what the total is, as the text states it (e.g. "tariff lines",
  "trade value", "exports by value", "households"). Null if the text doesn't say what it is
  a share of; don't fill it in from your own knowledge.
- spread_over_years: if the amount is a total over several years ("$500 billion over five years"),
  the number of years (5); null otherwise.
- economy: the country whose economy, market, budget or trade the figure describes, e.g. "India"
  for India's exports or purchases, "Canada" for "Canada's USD 15.89 billion import market".
  Null if unclear.
- claim_id: the [number] of the claim the record comes from. One claim can give several records."""


def structure_claims(claims: list[str], article_text: str) -> list[Claim]:
    """One Gemini call per article, with all its claims together (saves free-tier quota)."""
    if not claims:
        return []
    listed = "\n".join(f"[{i}] {c}" for i, c in enumerate(claims))
    response = client.models.generate_content(
        model=MODEL_ID,
        contents=f"{PROMPT}\n\nArticle context:\n{article_text[:6000]}\n\nClaims:\n{listed}",
        config={
            "response_mime_type": "application/json",
            "response_schema": list[Claim],
            "temperature": 0,
        },
    )
    records = response.parsed or []
    kept = []
    for r in records:
        if 0 <= r.claim_id < len(claims):
            r.sentence = claims[r.claim_id]  # put back the exact original sentence
            kept.append(r)
    return kept


def value_is_grounded(claim: Claim) -> bool:
    """Hallucination guard: every number in Gemini's value and change must appear in the sentence."""
    text = claim.value + " " + (claim.change or "")
    digits = re.findall(r"\d+(?:\.\d+)?", text)
    return all(d in claim.sentence for d in digits)
