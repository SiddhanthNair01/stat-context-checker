import pandas as pd

df = pd.read_csv("data/raw/claimbuster/crowdsourced.csv")

# Your label: check-worthy (Verdict 1) AND contains a digit -> 1, else 0
has_number = df["Text"].str.contains(r"\d", regex=True, na=False)
df["label"] = ((df["Verdict"] == 1) & has_number).astype(int)

out = df.rename(columns={"Text": "sentence"})[["sentence", "label"]].dropna()
out.to_csv("data/raw/claimbuster_converted.csv", index=False)

print(out["label"].value_counts())
print(out[out.label == 1].sample(5, random_state=1)["sentence"].tolist())