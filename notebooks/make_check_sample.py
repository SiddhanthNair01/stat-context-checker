import pandas as pd

df = pd.read_csv("data/raw/india_labelled.csv")
sample = df.sample(300, random_state=42)[["sentence"]].copy()
sample.insert(0, "row_id", sample.index)
sample["my_label"] = ""
sample.to_csv("data/raw/check_sample.csv", index=False, encoding="utf-8-sig")
print("Saved 300 rows to data/raw/check_sample.csv")