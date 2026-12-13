import re
import pandas as pd

POS = {  # 1 = misleading / wrong / missing context
    "false", "misleading", "half true", "mostly false", "incorrect", "pants on fire",
    "missing context", "mixture", "understated/exaggerated", "fake", "distorts the facts",
    "needs context", "spins the facts", "not the whole story", "partly false",
    "lacks context", "partly true", "exaggerated", "cherry picks", "out of context",
}
NEG = {"true", "mostly true", "correct", "mostly correct", "accurate"}  # 0 = fine
DROP = {"unproven", "unverified", "no evidence", "correct attribution", "incorrect attribution"}  # not about accuracy

BAD_WORDS = ["not ", "mislead", "context", "exagger", "distort", "spin", "false", "fake",
             "incorrect", "inaccurate", "wrong", "partly", "partial", "half", "mixture", "caution"]
GOOD_WORDS = ["true", "correct", "accurate"]


def map_rating(r):
    r = str(r).lower().strip()
    if len(r.split()) > 4:  # sentence-long verdicts are too mixed to label by keywords
        return None
    if r in DROP:
        return None
    if r in POS:
        return 1
    if r in NEG:
        return 0
    # rarer ratings: decide by keywords (bad words checked first)
    if any(w in r for w in BAD_WORDS):
        return 1
    if any(w in r for w in GOOD_WORDS):
        return 0
    return None  # can't tell -> drop


df = pd.read_csv("data/raw/factchecks.csv", encoding="utf-8-sig")
df["label"] = df["rating"].apply(map_rating)
print(f"All claims: {len(df)}  |  dropped (unclear rating): {df['label'].isna().sum()}")

df = df.dropna(subset=["label"])
df = df[df["claim"].str.contains(r"\d", regex=True)]  # keep only claims with a number
df["label"] = df["label"].astype(int)

df.to_csv("data/raw/factchecks_labelled.csv", index=False, encoding="utf-8-sig")
print(f"Saved {len(df)} claims with numbers to data/raw/factchecks_labelled.csv")
print(df["label"].value_counts())

# Spot-check the rarer ratings decided by keywords
rare = df[~df["rating"].str.lower().str.strip().isin(POS | NEG)]
print("\nSample of keyword-mapped ratings (check these look right):")
print(rare[["rating", "label"]].drop_duplicates("rating").head(15).to_string(index=False))