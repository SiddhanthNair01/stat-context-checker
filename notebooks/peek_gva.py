from src.mospi import quarterly_growth

for r in quarterly_growth("21", "2026-27"):
    if r.get("quarter") == "Q2":
        print(r)