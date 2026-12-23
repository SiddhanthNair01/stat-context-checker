"""Build the hold-out labelling sheet: up to 8 claims from each article in data/raw/holdout_urls.txt,
30 in total. Columns are left blank for you to label WITHOUT running the app first."""
import random

import pandas as pd

from src.claims import find_claims
from src.extract import text_from_url
from src.structure import drop_date_only, sentences

URLS = "data/raw/holdout_urls.txt"
OUT = "data/gold/holdout_claims.csv"
PER_ARTICLE, TOTAL = 8, 30

rows = []
for url in [u.strip() for u in open(URLS, encoding="utf-8") if u.strip()]:
    try:
        text = text_from_url(url)["text"]
    except ValueError as e:
        print(f"SKIPPED {url[:70]}... ({e})")
        continue
    claims = drop_date_only([c["sentence"] for c in find_claims(sentences(text))])
    step = max(1, len(claims) // PER_ARTICLE)  # spread picks across the whole article
    picked = claims[::step][:PER_ARTICLE]
    print(f"{len(picked)} of {len(claims)} claims from {url[:70]}...")
    rows += [{"url": url, "claim": c} for c in picked]

random.seed(42)
if len(rows) > TOTAL:
    keep = set(random.sample(range(len(rows)), TOTAL))
    rows = [r for i, r in enumerate(rows) if i in keep]

df = pd.DataFrame(rows)
for col in ["has_base_value", "has_period", "has_source", "red_flags", "expected_verdict"]:
    df[col] = ""
df.to_csv(OUT, index=False, encoding="utf-8-sig")
print(f"\nSaved {len(df)} claims to {OUT}. Label them in Excel, then save as CSV UTF-8.")
