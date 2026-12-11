import json
import os
import time
import pandas as pd
from pydantic import BaseModel
from google.genai import errors
from src.llm import client, MODEL_ID

LABEL_MODEL = os.getenv("GEMINI_LABEL_MODEL") or MODEL_ID
IN_FILE = "data/raw/india_sentences.csv"
OUT_FILE = "data/raw/india_labelled.csv"
PROGRESS = "data/raw/label_progress.json"


class Label(BaseModel):
    index: int
    is_stat_claim: int  # 1 or 0


RULES = """Label each sentence 1 if it makes a checkable quantitative claim
(a number, percentage, rank, or a trend with a size), else 0.
Dates alone and numbers inside names (e.g. G20) are 0."""

df = pd.read_csv(IN_FILE)
labels = {}
if os.path.exists(PROGRESS):
    labels = {int(k): v for k, v in json.load(open(PROGRESS)).items()}
todo = [i for i in df.index if i not in labels]
print(f"{len(labels)} already labelled, {len(todo)} to go (model: {LABEL_MODEL})")

for start in range(0, len(todo), 20):
    batch = todo[start:start + 20]
    numbered = "\n".join(f"{i}. {df.at[i, 'sentence']}" for i in batch)
    for attempt in range(4):
        try:
            response = client.models.generate_content(
                model=LABEL_MODEL,
                contents=f"{RULES}\n\nSentences:\n{numbered}",
                config={"response_mime_type": "application/json",
                        "response_schema": list[Label],
                        "temperature": 0},
            )
            for item in response.parsed or []:
                if item.index in batch:
                    labels[item.index] = item.is_stat_claim
            break
        except errors.APIError as e:
            if e.code in (429, 500, 503) and attempt < 3:
                wait = 10 * 2 ** attempt
                print(f"Gemini busy ({e.code}); waiting {wait}s...")
                time.sleep(wait)
            else:
                json.dump(labels, open(PROGRESS, "w"))
                raise SystemExit(f"Stopped: {e}. Progress saved; rerun later to resume.")
    json.dump(labels, open(PROGRESS, "w"))
    print(f"{len(labels)}/{len(df)} labelled")
    time.sleep(6)  # stay under the per-minute limit

df["label"] = df.index.map(labels)
df.to_csv(OUT_FILE, index=False)
print(df["label"].value_counts(dropna=False))