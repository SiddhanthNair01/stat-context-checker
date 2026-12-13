import re
from dataclasses import dataclass

from src.structure import Claim, value_is_grounded

VAGUE = re.compile(r"\b(record|historic|massive|surge|unprecedented|significant|sharp|dramatic)\b", re.I)
DEFINED_METRICS = re.compile(r"poverty|unemploy|inflation|middle class|literacy|GDP|GVA", re.I)
MONEY = re.compile(r"₹|\$|\b(rs\.?|rupees?|crore|lakh|usd|billion|million)\b", re.I)


@dataclass
class Flag:
    code: str       # short id, e.g. "no_base_value"
    message: str    # what's missing, in plain English
    question: str   # what a reader should ask


def check(c: Claim) -> list[Flag]:
    flags = []

    # 1. A change with no starting point ("rose 40%" - from what?)
    if c.percent_change_only or (c.change and not c.base_value):
        flags.append(Flag("no_base_value",
                          "A change is given without the starting number.",
                          "What was the starting value? A big % of a small number can be tiny."))

    # 2. No time period
    if not c.period:
        flags.append(Flag("no_period", "No time period is stated.", "Compared with when?"))

    # 3. No named source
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

    # 6. Credit given to someone or something
    if c.causal_claim:
        flags.append(Flag("causal_credit", f"Credit is given to: {c.causal_claim}.",
                          "What else changed in the same period?"))

    # 7. Emotive words
    if VAGUE.search(c.sentence):
        flags.append(Flag("vague_language", "Emotive wording frames the number.",
                          "Would the plain number sound as dramatic?"))

    # 8. Gemini's number isn't in the sentence
    if not value_is_grounded(c):
        flags.append(Flag("ungrounded_value", "The extracted number isn't in the sentence.",
                          "Check the extraction manually."))

    return flags