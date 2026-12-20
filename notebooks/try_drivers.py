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