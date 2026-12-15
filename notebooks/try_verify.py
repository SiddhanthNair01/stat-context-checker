from src.verify import verify_claims

source = """Extreme poverty, measured at $3.00 a day in 2021 prices, fell from 27.1 percent in 2011-12
to 5.3 percent in 2022-23. Over the same period, 269 million people moved out of extreme poverty.
The household consumption survey changed its method in 2022-23, which affects comparisons over time.
Rural poverty fell faster than urban poverty. Using a higher poverty line of $4.20 a day, the decline
was also large, but a bigger share of the population remains below that line."""

claims = [
    "Extreme poverty in India fell from 27.1% in 2011-12 to 5.3% in 2022-23.",  # should be supported
    "Extreme poverty in India rose to 35% by 2022-23.",                          # should be contradicted
    "496 million people moved out of extreme poverty.",                          # wrong number
    "India's GDP grew 7.9% in the second quarter.",                              # not in the source
    "Extreme poverty fell from 27.1 percent in 2011-12 to 5.3 percent in 2022-23.",  # no "India"
]

for r in verify_claims(claims, source):
    print(f"\nCLAIM:   {r['claim']}")
    print(f"VERDICT: {r['verdict']}  (similarity {r['similarity']})")
    if "scores" in r:
        print(f"SCORES:  {r['scores']}")
        print(f"MISSING NUMBERS: {r['missing_numbers']}")