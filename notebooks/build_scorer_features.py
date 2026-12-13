"""Turn each fact-checked claim into features (which red flags fire, plus simple counts).
Resumable: if it stops (quota, internet), just run it again and it continues."""
import json
import os
import re
import time

import pandas as pd

from src.structure import structure_claims
from src.red_flags import check, VAGUE

IN_FILE = "data/raw/factchecks_labelled.csv"
OUT_FILE = "data/raw/scorer_features.csv"
PROGRESS = "data/raw/scorer_progress.json"
BATCH = 20
FLAG_CODES = ["no_base_value", "no_period", "no_source", "no_definition",
              "nominal_money", "causal_credit", "vague_language", "ungrounded_value"]

df = pd.read_csv(IN_FILE, encoding="utf-8-sig").reset_index(drop=True)

if os.path.exists(PROGRESS):
    state = json.load(open(PROGRESS, encoding="utf-8"))
else:
    state = {"next": 0, "rows": []}
print(f"{len(df)} claims; starting from {state['next']}")


def features(claim_text, records):
    flags = set()
    for r in records:
        flags.update(f.code for f in check(r))
    row = {f"flag_{c}": int(c in flags) for c in FLAG_CODES}
    row["n_numbers"] = len(re.findall(r"\d+(?:[.,]\d+)*", claim_text))
    row["has_percent"] = int("%" in claim_text or "per cent" in claim_text.lower())
    row["n_words"] = len(claim_text.split())
    row["n_vague_words"] = len(VAGUE.findall(claim_text))
    row["n_records"] = len(records)
    return row


while state["next"] < len(df):
    start = state["next"]
    batch = df.iloc[start:start + BATCH]
    claims = batch["claim"].astype(str).tolist()

    for attempt in range(5):
        try:
            records = structure_claims(claims, "(No article: each claim stands alone.)")
            break
        except Exception as e:
            wait = 30 * (attempt + 1)  # 30s, 60s, 90s, 120s, 150s
            print(f"  error ({e.__class__.__name__}), retrying in {wait}s...")
            time.sleep(wait)
    else:
        print("Stopped after 5 failed tries. Run the script again later to continue.")
        raise SystemExit    

    for i, (_, row) in enumerate(batch.iterrows()):
        recs = [r for r in records if r.claim_id == i]
        if not recs:
            continue  # Gemini returned nothing for this claim -> skip it
        feats = features(str(row["claim"]), recs)
        feats["label"] = int(row["label"])
        state["rows"].append(feats)

    state["next"] = start + BATCH
    json.dump(state, open(PROGRESS, "w", encoding="utf-8"))
    print(f"  done {min(state['next'], len(df))}/{len(df)}")
    time.sleep(6)  # stay under the free-tier per-minute limit

out = pd.DataFrame(state["rows"])
out.to_csv(OUT_FILE, index=False)
print(f"\nSaved {len(out)} rows to {OUT_FILE}")
print(out.drop(columns="label").mean().round(2).to_string())