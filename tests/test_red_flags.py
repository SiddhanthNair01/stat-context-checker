from src.structure import Claim
from src.red_flags import check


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
        definition="GDP at constant prices",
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
    assert "no_period" in codes(make_claim(period=None))


def test_no_source():
    assert "no_source" in codes(make_claim(cited_source=None))


def test_no_definition():
    assert "no_definition" in codes(make_claim(definition=None))


def test_definition_not_needed_for_other_metrics():
    assert "no_definition" not in codes(make_claim(metric="Car sales", definition=None))


def test_unclear_real_or_nominal_money():
    assert "nominal_money" in codes(make_claim(money_nominal_or_real=None))


def test_rupee_symbol_counts_as_money():
    c = make_claim(sentence="Exports hit ₹19,74,649 crore, up 15.3%, MoSPI said.",
                   value="₹19,74,649 crore", change="15.3%", money_nominal_or_real=None)
    assert "nominal_money" in codes(c)


def test_causal_credit():
    assert "causal_credit" in codes(make_claim(causal_claim="the new scheme"))


def test_vague_language():
    c = make_claim(sentence="Real GDP saw a massive 7.8% jump to Rs 74.03 lakh crore from Rs 68.67 lakh crore, MoSPI said.")
    assert "vague_language" in codes(c)


def test_ungrounded_value():
    assert "ungrounded_value" in codes(make_claim(value="Rs 99.99 lakh crore"))