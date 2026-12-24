from src.structure import Claim
from src.red_flags import calculation_error, check, mixed_shares, share_basis


def make_claim(**changes):
    """A claim with full context (no flags). Each test breaks one thing."""
    base = dict(
        claim_id=0,
        sentence="Real GDP grew 7.8% to Rs 74.03 lakh crore from Rs 68.67 lakh crore in Q2 FY27, MoSPI said.",
        metric="Real GDP",
        value="Rs 74.03 lakh crore",
        change="7.8%",
        base_value="Rs 68.67 lakh crore",
        period="Q2 FY27",
        unit="lakh crore",
        definition=None,
        cited_source="MoSPI",
        causal_claim=None,
        percent_change_only=False,
        money_nominal_or_real="real",
    )
    base.update(changes)
    return Claim(**base)


def codes(claim):
    return [f.code for f in check(claim)]


def test_clean_claim_has_no_flags():
    assert codes(make_claim()) == []


def test_no_base_value():
    assert "no_base_value" in codes(make_claim(base_value=None))


def test_percent_change_only():
    assert "no_base_value" in codes(make_claim(percent_change_only=True))


def test_no_period():
    c = make_claim(period=None, sentence="Real GDP grew 7.8% to Rs 74.03 lakh crore from Rs 68.67 lakh crore, MoSPI said.")
    assert "no_period" in codes(c)


def test_period_words_in_sentence_count():
    # the extraction missed the period, but the sentence says "Q2 FY27"
    assert "no_period" not in codes(make_claim(period=None))


def test_no_source():
    assert "no_source" in codes(make_claim(cited_source=None))


def test_no_definition():
    assert "no_definition" in codes(make_claim(metric="extreme poverty rate", definition=None))


def test_gdp_needs_no_definition():
    assert "no_definition" not in codes(make_claim(metric="Real GDP", definition=None))


def test_unclear_real_or_nominal_money():
    assert "nominal_money" in codes(make_claim(money_nominal_or_real=None))


def test_rupee_symbol_counts_as_money():
    c = make_claim(sentence="Exports hit ₹19,74,649 crore, up 15.3%, MoSPI said.",
                   value="₹19,74,649 crore", change="15.3%", base_value=None, money_nominal_or_real=None)
    assert "nominal_money" in codes(c)


def test_crore_people_is_not_money():
    c = make_claim(sentence="9.34 crore farmers received the instalment.", money_nominal_or_real=None)
    assert "nominal_money" not in codes(c)


def test_causal_credit():
    assert "causal_credit" in codes(make_claim(causal_claim="the new scheme"))


def test_vague_language():
    c = make_claim(sentence="Real GDP saw a massive 7.8% jump to Rs 74.03 lakh crore from Rs 68.67 lakh crore, MoSPI said.")
    assert "vague_language" in codes(c)


def test_estimate():
    assert "is_estimate" in codes(make_claim(is_estimate=True))


def test_calculation_error():
    # 920.72 -> 894.22 is a 2.9% fall, not 26.5%
    c = make_claim(value="894.22 lakh hectares", base_value="920.72 lakh hectares", change="-26.50%")
    assert calculation_error(c)
    assert "calculation_error" in codes(c)


def test_correct_arithmetic_is_fine():
    c = make_claim(value="Rs 2.16 lakh crore", base_value="Rs 1.70 lakh crore", change="27.2%")
    assert not calculation_error(c)


def test_ungrounded_value():
    assert "ungrounded_value" in codes(make_claim(value="Rs 99.99 lakh crore"))


def test_unclear_share():
    assert "unclear_share" in codes(make_claim(is_share=True, share_of=None))
    assert "unclear_share" not in codes(make_claim(is_share=True, share_of="tariff lines"))


def test_share_basis():
    assert share_basis("tariff lines") == "count"
    assert share_basis("trade value") == "value"
    assert share_basis("households") is None


def test_mixed_shares():
    lines = make_claim(is_share=True, share_of="tariff lines")
    value = make_claim(is_share=True, share_of="trade value")
    assert mixed_shares([lines, value])
    assert not mixed_shares([lines, lines])
