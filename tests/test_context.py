import re

from src.context import cards, find_card


def test_cards_load_and_have_fields():
    assert len(cards()) >= 10
    for c in cards():
        assert {"id", "name", "match", "caveats", "questions"} <= set(c)
        re.compile(c["match"])  # every pattern is valid


def test_matches():
    assert find_card("real GDP growth")["id"] == "gdp_growth"
    assert find_card("Manufacturing GVA")["id"] == "gdp_growth"
    assert find_card("CPI inflation")["id"] == "inflation"
    assert find_card("urban unemployment rate")["id"] == "unemployment"
    assert find_card("extreme poverty rate")["id"] == "poverty"
    assert find_card("GST collections")["id"] == "gst"
    assert find_card("PM-KISAN beneficiaries")["id"] == "scheme_coverage"
    assert find_card("merchandise exports")["id"] == "trade"


def test_no_match():
    assert find_card("cricket score") is None