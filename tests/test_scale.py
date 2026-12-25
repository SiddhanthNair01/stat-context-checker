import src.scale as scale
from src.structure import Claim

FAKE = {"PA.NUS.FCRF": {2025: 85.0}, "NE.IMP.GNFS.CD": {2025: 1.0e12},
        "NE.EXP.GNFS.CD": {2025: 0.9e12}, "NY.GDP.MKTP.CD": {2025: 4.0e12}}


def setup_function():
    scale.wb_series = lambda code: FAKE[code]  # no internet needed


def claim(**kw):
    base = dict(claim_id=0, metric="purchases of American goods", value="$500 billion",
                sentence="India intends to buy $500 billion of American goods over five years.",
                change=None, base_value=None, period=None, unit=None, definition=None,
                cited_source=None, causal_claim=None, percent_change_only=False,
                money_nominal_or_real=None, spread_over_years=5)
    base.update(kw)
    return Claim(**base)


def test_spread_over_years():
    note = scale.scale_note(claim())
    assert "about $100 billion a year" in note["text"] and "10.0% of India's total imports" in note["text"]


def test_rupees_converted():
    c = claim(metric="fiscal deficit", value="Rs 9.54 lakh crore", spread_over_years=None,
              sentence="The fiscal deficit was Rs 9.54 lakh crore.")
    assert "% of India's GDP" in scale.scale_note(c)["text"]


def test_small_or_not_money_or_gdp_skipped():
    assert scale.scale_note(claim(value="$5 million", spread_over_years=None)) is None
    assert scale.scale_note(claim(value="4.7%", spread_over_years=None)) is None
    assert scale.scale_note(claim(metric="nominal GDP", value="Rs 178.11 lakh crore")) is None


def test_other_countries_economy_skipped():
    c = claim(metric="Canada import market size", value="USD 15.89 billion", spread_over_years=None,
              economy="Canada", sentence="Access to Canada's USD 15.89 billion import market.")
    assert scale.scale_note(c) is None
    assert scale.scale_note(claim(metric="gems and jewellery market", value="USD 21.67 billion",
                                  spread_over_years=None, economy=None)) is None
    assert scale.scale_note(claim(economy="India")) is not None
