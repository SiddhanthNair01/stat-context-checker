import pandas as pd

df = pd.read_csv("data/raw/india_labelled.csv")
chk = pd.read_csv("data/raw/check_sample.csv", encoding="utf-8-sig").dropna(subset=["my_label"])
chk["my_label"] = chk["my_label"].astype(int)

df["my_label"] = pd.NA
df.loc[chk["row_id"], "my_label"] = chk["my_label"].values
checked = df.dropna(subset=["my_label"])
agree = (checked["label"] == checked["my_label"].astype(int)).mean()
print(f"Checked {len(checked)} rows; Gemini agrees with you {agree:.1%}\n")

disagree = checked[checked["label"] != checked["my_label"].astype(int)]
print(disagree[["sentence", "label", "my_label"]].to_string(max_colwidth=100))
df.to_csv("data/raw/india_labelled.csv", index=False)