import os
import time

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()
KEY = os.getenv("FACTCHECK_API_KEY")
URL = "https://factchecktools.googleapis.com/v1alpha1/claims:search"

QUERIES = ["GDP", "poverty", "unemployment", "inflation", "per cent", "percent",
           "crore", "lakh", "budget", "growth", "jobs", "income", "prices",
           "exports", "debt", "farmers", "economy", "billion", "million"]

rows = []
for q in QUERIES:
    token = None
    for page in range(5):  # up to 5 pages (500 results) per search word
        params = {"query": q, "languageCode": "en", "pageSize": 100, "key": KEY}
        if token:
            params["pageToken"] = token
        data = requests.get(URL, params=params, timeout=30).json()

        if "error" in data:  # e.g. wrong key, API not enabled
            print("API error:", data["error"].get("message"))
            raise SystemExit

        for c in data.get("claims", []):
            for r in c.get("claimReview", []):
                rows.append({
                    "claim": c.get("text"),
                    "rating": r.get("textualRating"),
                    "publisher": r.get("publisher", {}).get("name"),
                    "query": q,
                })
        token = data.get("nextPageToken")
        if not token:
            break
        time.sleep(1)
    print(f"{q}: {len(rows)} rows so far")

df = pd.DataFrame(rows).dropna(subset=["claim", "rating"]).drop_duplicates("claim")
df.to_csv("data/raw/factchecks.csv", index=False, encoding="utf-8-sig")
print(f"\nSaved {len(df)} unique fact-checked claims to data/raw/factchecks.csv")
print("\nTop 25 ratings:")
print(df["rating"].str.lower().str.strip().value_counts().head(25))