from types import SimpleNamespace

import src.sceptic as sceptic
from src.sceptic import Questions, _clean

SENTENCE = "Canada will eliminate duties on 97.77 per cent of its tariff lines."


def test_clean_keeps_good_question():
    assert _clean("How many of these goods were already duty-free?", SENTENCE)


def test_clean_drops_new_numbers_statements_and_long_text():
    assert _clean("Weren't 69% already duty-free?", SENTENCE) is None   # adds a number
    assert _clean("Most goods were already duty-free.", SENTENCE) is None  # not a question
    assert _clean("Why " + "very " * 30 + "?", SENTENCE) is None          # too long


def test_questions_matched_to_claims():
    results = [{"sentence": SENTENCE, "verdict": "Missing context", "figures": []},
               {"sentence": "GDP grew 7.9%.", "verdict": "Verified", "figures": []}]
    fake = [Questions(claim_id=0, questions=["Share of lines or of trade value?"]),
            Questions(claim_id=1, questions=["Is this real or nominal growth?"]),
            Questions(claim_id=7, questions=["No such claim?"])]  # unknown id: ignored
    sceptic.client = SimpleNamespace(models=SimpleNamespace(
        generate_content=lambda **kw: SimpleNamespace(parsed=fake)))
    assert sceptic.sceptic_questions(results) == {0: ["Share of lines or of trade value?"],
                                                  1: ["Is this real or nominal growth?"]}
