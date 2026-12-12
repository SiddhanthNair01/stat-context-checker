import time
import pandas as pd
from pydantic import BaseModel
from google.genai import errors
from src.extract import text_from_url, split_sentences
from src.llm import client, MODEL_ID

JUNK = (r"^(?:also read|read more|click here|disclaimer|join our|please click here)"
        r"|follow us|preferred and trusted news source|subscribe to|download the app"
        r"|for informational purposes only|written exclusively for educational purposes")
RULES = """Label each sentence 1 if it makes a checkable quantitative claim
(a number, percentage, rank, or a trend with a size), else 0.
Dates alone, numbers inside names, vague quantities ("millions"), survey
definitions and references are 0."""


class Label(BaseModel):
    index: int
    is_stat_claim: int


# 1. Download and split
rows = []
urls = [u.strip() for u in open("data/raw/gold_urls.txt", encoding="utf-8") if u.strip()]
for url in urls:
    for s in split_sentences(text_from_url(url)["text"]):
        rows.append({"url": url, "sentence": s})
    time.sleep(1)
df = pd.DataFrame(rows)
df["sentence"] = df["sentence"].str.replace(r"^Advertisement\s+", "", regex=True).str.strip()
df = df[~df["sentence"].str.contains(JUNK, case=False, regex=True)]
df = df[df["sentence"].str.len().between(30, 500)].drop_duplicates("sentence").reset_index(drop=True)
print(f"{len(df)} sentences from {df.url.nunique()} articles")

# 2. Gemini keeps only claims
labels = {}
for start in range(0, len(df), 20):
    batch = list(df.index[start:start + 20])
    numbered = "\n".join(f"{i}. {df.at[i, 'sentence']}" for i in batch)
    for attempt in range(4):
        try:
            r = client.models.generate_content(
                model=MODEL_ID, contents=f"{RULES}\n\nSentences:\n{numbered}",
                config={"response_mime_type": "application/json",
                        "response_schema": list[Label], "temperature": 0})
            for item in r.parsed or []:
                labels[item.index] = item.is_stat_claim
            break
        except errors.APIError as e:
            if e.code in (429, 500, 503) and attempt < 3:
                print(f"Gemini busy ({e.code}); waiting...")
                time.sleep(10 * 2 ** attempt)
            else:
                raise
    print(f"{min(start + 20, len(df))}/{len(df)} checked")
    time.sleep(6)

df["is_claim"] = df.index.map(labels)
claims = df[df["is_claim"] == 1][["url", "sentence"]].rename(columns={"sentence": "claim"})

# 3. Empty columns for you to fill in
for col in ["keep", "has_base_value", "has_period", "has_source", "red_flags", "expected_verdict"]:
    claims[col] = ""
claims.to_csv("data/raw/gold_candidates.csv", index=False, encoding="utf-8-sig")
print(f"\nSaved {len(claims)} candidate claims to data/raw/gold_candidates.csv")
print(claims["url"].str.split("/").str[2].value_counts())