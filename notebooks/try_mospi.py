from src.structure import Claim
from src.mospi import check_against_mospi


def make(metric, change, period, kind=None):
    return Claim(claim_id=0, sentence="", metric=metric, value="", change=change,
                 base_value=None, period=period, unit=None, definition=None,
                 cited_source=None, causal_claim=None, percent_change_only=False,
                 money_nominal_or_real=kind)


tests = [
    make("Real GDP", "7.9%", "Q2 of FY 2026-27", "real"),     # should match
    make("GDP growth", "8.2%", "Q2 FY27"),                    # should differ (official 7.9)
    make("Nominal GDP", "12.5%", "Q2 2026-27", "nominal"),    # should match the nominal figure
    make("Real GVA", "8.0%", "Q2 of FY 2026-27", "real"),     # GVA: we'll see
    make("GDP", "7%", "Q3 of FY 2026-27"),                    # Q3 not released yet
    make("Manufacturing GVA", "9.3%", "Q2 of FY 2026-27", "real"),  # sector row
]
for t in tests:
    r = check_against_mospi(t)
    print(f"\n{t.metric} | {t.change} | {t.period}")
    if r is None:
        print("   not a quarterly GDP/GVA claim")
    else:
        print(f"   {r['status'].upper()}: {r['note']}")
        if "context" in r:
            print(f"   {r['context']}")