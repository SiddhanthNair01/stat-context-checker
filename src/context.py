"""Background context for a claim: standard caveats and questions for its type of metric."""
import json
import re
from functools import lru_cache

CARDS_PATH = "assets/context_cards.json"


@lru_cache
def cards() -> tuple:
    with open(CARDS_PATH, encoding="utf-8") as f:
        return tuple(json.load(f))


def find_card(metric: str):
    """The first card whose pattern matches the metric (cards are ordered specific -> general)."""
    for card in cards():
        if re.search(card["match"], metric or "", re.I):
            return card
    return None


def background(claim):
    """Caveats and questions for a structured claim, or None if no card fits."""
    card = find_card(f"{claim.metric} {claim.sentence}")
    if card is None:
        return None
    return {"card": card["name"], "caveats": card["caveats"], "questions": card["questions"]}