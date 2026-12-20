from src.drivers import gdp_drivers, inflation_drivers

print("===== GDP claim: Q2 of FY 2026-27 =====")
for d in gdp_drivers("Q2 of FY 2026-27"):
    print(f"\n{d['label']}\n   {d['value']}\n   ({d['note']})")

print("\n\n===== Inflation claim: September 2026 =====")
for d in inflation_drivers("September 2026"):
    print(f"\n{d['label']}\n   {d['value']}\n   ({d['note']})")


print("\n\n===== Unemployment claim: November 2026 =====")
from src.drivers import unemployment_drivers
for d in unemployment_drivers("November 2026"):
    print(f"\n{d['label']}\n   {d['value']}\n   ({d['note']})")


print("\n\n===== GST claim: November 2026 =====")
from src.drivers import drivers_for
from src.structure import Claim

gst = Claim(claim_id=0, sentence="GST collections jumped 27.2% to Rs 2.16 lakh crore in November.",
            metric="Gross GST collections", value="Rs 2.16 lakh crore", change="27.2%",
            base_value=None, period="November 2026", unit="lakh crore", definition=None,
            cited_source=None, causal_claim=None, percent_change_only=False,
            money_nominal_or_real=None)
for d in drivers_for(gst):
    print(f"\n{d['label']}\n   {d['value']}\n   ({d['note']})")