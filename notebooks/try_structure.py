from src.extract import text_from_url
from src.claims import find_claims
from src.structure import sentences, is_date_only, drop_date_only, structure_claims, value_is_grounded

# Part A: date filter (no Gemini)
print("=== Date filter test ===")
tests = [
    "The survey ran from 2022 to 2023.",
    "Unemployment rose to 17.2% in 2025.",
    "The scheme was launched in 2014 by the Centre.",
    "Nearly two-thirds of farmers reported lower incomes.",
]
for t in tests:
    print(is_date_only(t), "|", t)

# Part B: full pipeline on a real article (first link in gold_urls.txt)
print("\n=== Full pipeline ===")
url = open("data/raw/gold_urls.txt", encoding="utf-8").readline().strip()
print("Article:", url)
article = text_from_url(url)

found = [c["sentence"] for c in find_claims(sentences(article["text"]))]
kept = drop_date_only(found)
print(f"Model found {len(found)} claims; {len(found) - len(kept)} dropped as date-only")

for c in structure_claims(kept, article["text"]):
    print("\n", c.model_dump())
    if not value_is_grounded(c):
        print("  !! value not found in the sentence (Gemini may have made it up)")