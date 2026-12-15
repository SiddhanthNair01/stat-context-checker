from src.structure import Claim
from src.official_data import check_against_world_bank


def make(metric, value, period, change=None):
    return Claim(claim_id=0, sentence="", metric=metric, value=value, change=change,
                 base_value=None, period=period, unit=None, definition=None,
                 cited_source=None, causal_claim=None, percent_change_only=False,
                 money_nominal_or_real=None)


tests = [
    make("extreme poverty rate", "5.3%", "2022"),           # should match
    make("extreme poverty rate", "2.3%", "2023"),           # should differ (official 2.6)
    make("Real GDP", "Rs 162 lakh crore", "H1 of FY 2026-27", change="7.9%"),  # quarterly -> context
    make("GDP growth", "8.2%", "2025"),                     # should differ (official ~7.6)
    make("car sales", "10%", "2024"),                       # no indicator -> None
]
for t in tests:
    print(f"\n{t.metric} | {t.value or t.change} | {t.period}")
    r = check_against_world_bank(t)
    print("   ", "no official series for this metric" if r is None else f"{r['status'].upper()}: {r['note']}")