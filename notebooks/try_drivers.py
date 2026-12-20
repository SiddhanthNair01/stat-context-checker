from src.drivers import gdp_drivers

for d in gdp_drivers("Q2 of FY 2026-27"):
    print(f"\n{d['label']}\n   {d['value']}\n   ({d['note']})")